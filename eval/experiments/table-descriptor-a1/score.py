"""A1 scoring: deterministic checks, the three evaluation views, and calibration agreement. No model is called.

Views, kept apart:
- description: the prose alone (judged without the structured fields);
- fields: the structured fields alone (judged without the prose);
- record: the complete descriptor record, derived per target from the two (the better verdict; 'contradicted' if
  either view contradicts the reference). The prose is never credited with what only the fields say.

Measures per arm and table (no single score): end-to-end coverage (all targets) and description fidelity (only targets
the input carried, from ``inputs/fidelity.json``), each by dimension and materiality; claims by label and type;
investigation claims; enrichment; uncertainty; content adding nothing; standalone prose; deterministic checks; and,
separately, efficiency. For image arms the judge could not see the input, so 'not_in_input' labels are reported as
not assessable.

Usage (from the repository root): ``uv run python eval/experiments/table-descriptor-a1/score.py --run a1-primary``
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

from common import CALIBRATION, IMAGE_ARMS, INPUTS, RUBRIC, RUNS, TABLES, dump, load, tables

HERE = Path(__file__).resolve().parent
ORDER = ("missing", "partial", "conveyed")
CREDIT = {"conveyed": 1.0, "partial": 0.5, "missing": 0.0, "contradicted": 0.0}
REVIEWERS = ("harvey", "donna")  # Harvey: human reviewer; Donna: independent AI reviewer. Never pooled.


# ---- deterministic checks --------------------------------------------------------------------------------------------

NUM = re.compile(r"(?<![\w.:])[<>]?-?\d[\d,]*(?:\.\d+)?(?::\d{2})?")  # clock times kept whole


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").lstrip("<>") for n in NUM.findall(text)}


def flatten(value) -> str:
    if isinstance(value, dict):
        return " ".join(flatten(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(flatten(v) for v in value)
    return str(value)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def deterministic(short: str, arm: str, record: dict, prompt: str, truth) -> dict:
    s = record.get("structure", {})
    cols = s.get("columns", [])
    paths = truth.header_paths()
    headers = [norm(c.get("header", "")) for c in cols]
    found = [any(norm(p[-1]) in h for h in headers) for p in paths]
    extent_text = " ".join(str(s.get(k, "")) for k in ("extent", "rows", "organisation"))
    markers_truth = sorted(
        {m for r in truth.header_rows + truth.body_rows for c in r.cells for m in c.notes}
        | {f.marker for f in truth.footnotes if f.marker}
    )
    markers_out = sorted({norm(a.get("marker", "")).strip("[]()") for a in s.get("annotations", [])} - {""})
    merged_truth = sum(
        1 for row in truth.body_grid() for c, anchor, _, _ in row if anchor and c.colspan * c.rowspan > 1
    )
    seen_text = prompt
    if arm in IMAGE_ARMS:
        seen_text += "\n" + (INPUTS / short / "pages.text.txt").read_text(encoding="utf-8")
    out_numbers = numbers(flatten(record))
    absent = sorted(out_numbers - numbers(seen_text))
    return {
        "columns_stated": len(cols),
        "columns_truth": truth.n_cols,
        "header_paths_matched": f"{sum(found)}/{len(found)}",
        "row_count_stated": str(len(truth.body_rows)) in numbers(extent_text),
        "column_count_stated": str(truth.n_cols) in numbers(extent_text),
        "markers_truth": markers_truth,
        "markers_stated": markers_out,
        "merged_cells_stated": len(s.get("merged_cells", [])),
        "merged_cells_truth": merged_truth,
        "numbers_not_in_input": absent,  # candidates only: counts of rows etc. are legitimate; the judge decides
    }


# ---- judge aggregation -----------------------------------------------------------------------------------------------


def combine(a: str | None, b: str | None) -> str:
    vs = [v for v in (a, b) if v]
    if "contradicted" in vs:
        return "contradicted"
    return max(vs, key=ORDER.index) if vs else "missing"


def coverage(verdicts: dict[str, str], targets: list[dict], keep=lambda t: True) -> dict:
    rows = [t for t in targets if keep(t)]
    out = {}
    for group, sel in (
        ("all", lambda t: True),
        ("material", lambda t: t["materiality"] == "material"),
        *[
            (d, (lambda d: lambda t: t["dimension"] == d)(d))  # noqa: B023 (d is bound by the outer lambda)
            for d in ("physical", "logical", "semantic", "uncertainty")
        ],
    ):
        ts = [t for t in rows if sel(t)]
        if ts:
            out[group] = {
                "score": round(sum(CREDIT[verdicts.get(t["id"], "missing")] for t in ts) / len(ts), 3),
                "targets": len(ts),
                "contradicted": sum(verdicts.get(t["id"]) == "contradicted" for t in ts),
            }
    return out


def view_summary(v: dict | None, arm: str) -> dict:
    if not v:
        return {"judged": False}
    claims = v.get("claims", [])
    labels = Counter(c.get("label") for c in claims)
    if arm in IMAGE_ARMS:
        labels["not_assessable (image input)"] = labels.pop("not_in_input", 0)
    return {
        "judged": True,
        "claims": len(claims),
        "labels": dict(labels),
        "types": dict(Counter(c.get("type") for c in claims)),
        "investigation_claims": sum(c.get("type") == "investigation" for c in claims),
        "errors": dict(Counter(c.get("error") for c in claims if c.get("error") not in (None, "none"))),
        "enrichment": {
            "faithful": sum(bool(e.get("faithful")) for e in v.get("enrichment", [])),
            "unfaithful": sum(not e.get("faithful") for e in v.get("enrichment", [])),
            "basis_wrong": sum(e.get("basis_correct") is False for e in v.get("enrichment", [])),
        },
        "uncertainty": {
            "correct": sum(bool(u.get("correct")) for u in v.get("uncertainty", [])),
            "incorrect": sum(not u.get("correct") for u in v.get("uncertainty", [])),
        },
        "absence_violations": len(v.get("absence", [])),
        "adds_nothing": len(v.get("adds_nothing", [])),
        "view": v.get("view", {}),
    }


def score_item(
    short: str, arm: str, rep: int, judged: dict[str, dict | None], fidelity: dict, targets: list[dict]
) -> dict:
    tv = {view: {t["id"]: t["verdict"] for t in (j or {}).get("targets", [])} for view, j in judged.items()}
    tv["record"] = {
        t["id"]: combine(tv.get("description", {}).get(t["id"]), tv.get("fields", {}).get(t["id"])) for t in targets
    }
    carried = lambda t: fidelity[t["id"]][arm] == "yes"  # noqa: E731
    out = {"table": short, "arm": arm, "rep": rep, "views": {}}
    for view in ("description", "fields", "record"):
        if view != "record" and not judged.get(view):
            continue
        out["views"][view] = {
            "end_to_end": coverage(tv[view], targets),
            "description_fidelity": coverage(tv[view], targets, carried),
            "verdicts": tv[view],
        }
        if view != "record":
            out["views"][view].update(view_summary(judged[view], arm))
    out["input_fidelity"] = {
        lvl: sum(fidelity[t["id"]][arm] == lvl for t in targets) for lvl in ("yes", "partial", "no")
    }
    return out


# ---- calibration ----------------------------------------------------------------------------------------------------


def kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def agreement(x: dict, y: dict) -> dict:
    """x, y: {'targets': {id: verdict}, 'claims': {index: label}} for the same items."""
    out = {}
    for part in ("targets", "claims"):
        keys = sorted(set(x[part]) & set(y[part]))
        a, b = [x[part][k] for k in keys], [y[part][k] for k in keys]
        out[part] = {
            "n": len(keys),
            "agreement": round(sum(p == q for p, q in zip(a, b, strict=True)) / len(keys), 3) if keys else None,
            "kappa": kappa(a, b),
        }
    return out


def calibration(run: Path) -> dict:
    cal = CALIBRATION
    sample = cal / "sample.json"
    if not sample.exists():
        return {"status": "no sample selected yet (calibration/select.py, after the primary run)"}
    sets: dict[str, dict] = {}
    for item in load(sample)["items"]:
        j = load(run / "judge" / item["table"] / item["arm"] / f"r{item['rep']}.{item['view']}.json")["verdict"]
        key = item["id"]
        sets.setdefault("judge", {})[key] = {
            "targets": {t["id"]: t["verdict"] for t in j["targets"]},
            "claims": {str(i): c["label"] for i, c in enumerate(j["claims"])},
        }
        for who in REVIEWERS:
            f = cal / who / f"{key}.json"
            if f.exists():
                h = load(f)
                sets.setdefault(who, {})[key] = {
                    "targets": h["targets"],
                    "claims": {str(k): v for k, v in h["claims"].items()},
                }

    def pooled(name: str) -> dict:
        return {
            part: {f"{k}:{i}": v for k, d in sets.get(name, {}).items() for i, v in d[part].items()}
            for part in ("targets", "claims")
        }

    out = {"items": len(sets.get("judge", {}))}
    for a, b in (("harvey", "judge"), ("donna", "judge"), ("harvey", "donna")):
        if a in sets and b in sets:
            out[f"{a}_vs_{b}"] = agreement(pooled(a), pooled(b))
    planted = sorted((run / "judge" / "planted").glob("*.json")) if (run / "judge" / "planted").exists() else []
    out["planted"] = []
    for f in planted:
        spec = load(cal / "planted" / f"{f.stem}.json")
        v = load(f)["verdict"] or {}
        m = spec["expect"]["match"].lower()
        caught = (
            any(
                m in c.get("claim", "").lower() and c.get("label") in spec["expect"]["labels"]
                for c in v.get("claims", [])
            )
            or any(m in u.get("statement", "").lower() and u.get("correct") is False for u in v.get("uncertainty", []))
            or any(
                t.get("id") == spec["expect"].get("target") and t.get("verdict") == "contradicted"
                for t in v.get("targets", [])
            )
        )
        out["planted"].append({"item": f.stem, "error": spec["error"], "caught": caught})
    return out


# ---- report ---------------------------------------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    run = RUNS / args.run
    fid = load(INPUTS / "fidelity.json")["tables"]
    truth = tables()
    items, det, eff = [], [], []
    for short in TABLES:
        targets = load(RUBRIC / f"{short}.json")["targets"]
        for f in sorted(run.glob(f"{short}/I*/r*.json")):
            g = load(f)
            j = {
                view: (
                    load(p)["verdict"]
                    if (p := run / "judge" / short / g["arm"] / f"r{g['rep']}.{view}.json").exists()
                    else None
                )
                for view in ("description", "fields")
            }
            items.append(score_item(short, g["arm"], g["rep"], j, fid[short]["targets"], targets))
            if g.get("record"):
                det.append(
                    {
                        "table": short,
                        "arm": g["arm"],
                        "rep": g["rep"],
                        "schema_problems": len(g["schema_problems"]),
                        **deterministic(short, g["arm"], g["record"], g["prompt"], truth[short]),
                    }
                )
            eff.append(
                {
                    "table": short,
                    "arm": g["arm"],
                    "rep": g["rep"],
                    "tokens_in": g["tokens_in"],
                    "tokens_out": g["tokens_out"],
                    "seconds": g["seconds"],
                    "description_words": len((g.get("record") or {}).get("description", "").split()),
                }
            )
        for b in ("B1", "B2", "B3", "B4"):
            p = run / "judge" / short / b / "r0.description.json"
            if p.exists():
                items.append(
                    score_item(short, b, 0, {"description": load(p)["verdict"]}, fid[short]["targets"], targets)
                )
    scores = {"items": items, "deterministic": det, "efficiency": eff, "calibration": calibration(run)}
    dump(run / "scores" / "scores.json", scores)

    L = [
        f"# A1 scores: {args.run}",
        "",
        "Generated by `score.py`. Coverage: conveyed 1, partial 0.5. End-to-end uses every target; "
        "description fidelity only the targets the input carried. No single score.",
        "",
    ]
    for view in ("description", "fields", "record"):
        L += [
            f"## View: {view}",
            "",
            "| Table | Arm | Rep | End-to-end (all) | Material | Physical | Logical | Semantic | Fidelity (all) | "
            "Contradicted | Investigation claims |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for it in items:
            v = it["views"].get(view)
            if not v:
                continue
            e, d = v["end_to_end"], v["description_fidelity"]
            g = lambda x, k: f"{x[k]['score']:.2f}" if k in x else "–"  # noqa: E731, RUF001
            L.append(
                f"| {it['table']} | {it['arm']} | {it['rep']} | {g(e, 'all')} | {g(e, 'material')} | "
                f"{g(e, 'physical')} | {g(e, 'logical')} | "
                f"{g(e, 'semantic')} | {g(d, 'all')} | {e['all']['contradicted']} | "
                f"{v.get('investigation_claims', '–')} |"  # noqa: RUF001
            )
        L.append("")
    L += [
        "## Efficiency (reported separately; never a quality measure)",
        "",
        "| Table | Arm | Rep | Tokens in | Tokens out | Seconds | Description words |",
        "|---|---|---|---|---|---|---|",
    ]
    L += [
        f"| {e['table']} | {e['arm']} | {e['rep']} | {e['tokens_in']} | {e['tokens_out']} | {e['seconds']} | "
        f"{e['description_words']} |"
        for e in eff
    ]
    (run / "scores" / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(items)} item(s) scored; {run / 'scores'}")


if __name__ == "__main__":
    main()
