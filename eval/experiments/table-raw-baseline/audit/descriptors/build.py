"""Qualitative audit of the eight BERT table descriptors: assembles ``REPORT.md`` from the preserved artefacts.

Inspection only: nothing is generated, embedded, searched or changed. Read, never written: validation 011's inputs,
``descriptor/`` (the three descriptors made for the Descriptor condition), run-001 (Raw), descriptor-001 (Descriptor
split) and descriptor-single-001 (Descriptor single), Experiment 02's reference transcriptions.

Written here: ``REPORT.md`` (analysis from ``analysis/*.md`` and ``labels.json``, followed by every artefact in full),
``images/`` (copies of the table images the descriptor model was given), ``data.json`` (the computed numbers).

Usage (from the repository root): python3 eval/experiments/table-raw-baseline/audit/descriptors/build.py
"""

import json
import re
import shutil
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parents[1]
EXPERIMENTS = BASELINE.parent
V11 = EXPERIMENTS / "table-descriptor-a1" / "runs" / "validation-011" / "inputs"
EXP02 = EXPERIMENTS / "table-retrieval" / "tables"
RUNS = BASELINE / "runs" / "bert"
PROMPT = EXPERIMENTS / "table-descriptor-a1" / "prompts" / "describe-v4.md"
SOURCES = {1: "BT1", 2: "BT2", 3: "BT3", 4: None, 5: None, 6: "BT6", 7: None, 8: "BT8"}
NAMES = {
    1: "GLUE test results",
    2: "SQuAD 1.1 results",
    3: "SQuAD 2.0 results",
    4: "SWAG Dev and Test accuracies",
    5: "Ablation over the pre-training tasks",
    6: "Ablation over BERT model size",
    7: "CoNLL-2003 Named Entity Recognition results",
    8: "Ablation over different masking strategies",
}
ORDER = "SDVCXPNM"
CATEGORY = {
    "S": "Subject and purpose",
    "D": "Dimensions, entities, measurements",
    "V": "Values from the table",
    "C": "Context needed to interpret",
    "X": "Context not identifying the table",
    "P": "Findings from the prose",
    "N": "Neighbouring table or section",
    "M": "Framing and headings",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def units(db: Path) -> dict[str, str]:
    connection = sqlite3.connect(db)
    rows = dict(connection.execute("SELECT id, text FROM units").fetchall())
    connection.close()
    return rows


def record(n: int) -> tuple[dict, Path]:
    folder = V11 / SOURCES[n] if SOURCES[n] else BASELINE / "descriptor" / f"T{n}"
    return load(folder / "record.json"), folder


def fence(text: str, lang: str = "text") -> str:
    ticks = "````" if "```" in text else "```"
    return f"{ticks}{lang}\n{text}\n{ticks}"


def main() -> None:
    labels = load(HERE / "labels.json")
    questions = load(BASELINE / "questions.json")["questions"]
    run001 = load(RUNS / "run-001" / "run.json")
    split = load(RUNS / "descriptor-001" / "run.json")
    single = load(RUNS / "descriptor-single-001" / "run.json")
    comparison = load(RUNS / "descriptor-single-001" / "comparison.json")
    descriptions = load(BASELINE / "descriptor" / "descriptions.json")
    raw_units = units(RUNS / "run-001" / "libraries" / "raw" / "yada.db")
    split_units = units(RUNS / "descriptor-001" / "libraries" / "descriptor" / "yada.db")

    data = {}
    for n in range(1, 9):
        t = f"T{n}"
        rec, folder = record(n)
        description = descriptions[t]["description"]
        assert rec["description"] == description, t  # the record is the descriptor that was embedded
        raw_record = run001["libraries"]["raw"]["tables"][n - 1]
        raw_unit = raw_record["units"][0]["unit_id"]
        split_record = split["library"]["tables"][n - 1]
        lines = description.split("\n")
        shares = dict.fromkeys(ORDER, 0)
        for i, code in labels["tables"][t]["labels"].items():
            shares[code] += len(lines[int(i)])
        unlabelled = [i for i, line in enumerate(lines) if line.strip() and str(i) not in labels["tables"][t]["labels"]]
        assert not unlabelled, (t, unlabelled)
        total = sum(shares.values())
        images = sorted(folder.glob("table-*.png"))
        for k, image in enumerate(images, 1):
            shutil.copyfile(image, HERE / "images" / f"T{n}-input-{k}.png")
        gold = [q for q in questions if t in q["gold"]]
        data[t] = {
            "name": NAMES[n],
            "source": descriptions[t]["source"],
            "raw_text": raw_units[raw_unit],
            "raw_tokens": run001["checks"]["table_unit_tokens"][raw_unit]["tokens_ollama"],
            "raw_chars": len(raw_units[raw_unit]),
            "raw_section": raw_record["section_ids"],
            "prompt": rec["prompt"],
            "prompt_chars": len(rec["prompt"]),
            "input_tokens": rec["tokens_in"],
            "output_tokens": rec["tokens_out"],
            "description": description,
            "description_chars": len(description),
            "description_embedding_tokens": single["validation"]["tables"][t]["tokens_ollama_embedding_input"],
            "split_units": [split_units[u["unit_id"]] for u in split_record["units"]],
            "split_tokens": [
                split["checks"]["table_unit_tokens"][u["unit_id"]]["tokens_ollama"] for u in split_record["units"]
            ],
            "images": [f"images/T{n}-input-{k}.png" for k in range(1, len(images) + 1)],
            "shares": {k: round(100 * v / total, 1) for k, v in shares.items()},
            "shares_chars": shares,
            "retrieval": [
                {
                    "id": q["id"],
                    "text": q["text"],
                    "need": q["need"],
                    **{
                        f"{c}_{m}": comparison[q["id"]][c][m]["gold_rank"]
                        for c in ("raw", "descriptor", "descriptor_single")
                        for m in ("semantic", "lexical_any")
                    },
                }
                for q in gold
            ],
        }
    (HERE / "data.json").write_text(
        json.dumps(
            {
                k: {x: y for x, y in v.items() if x not in ("prompt", "description", "raw_text", "split_units")}
                for k, v in data.items()
            },
            indent=1,
        )
        + "\n"
    )

    L = [(HERE / "analysis" / "overview.md").read_text().rstrip(), ""]

    L += ["## 2. Measurements across the eight descriptors", ""]
    L += [
        "### 2.1 Token counts",
        "",
        "Raw: the raw unit's embedding input (Ollama). Descriptor input: the describe-v4 prompt as sent, text and "
        "image, "
        "as the descriptor model counted it. Output: the descriptor model's generated tokens. Embedded: the whole "
        "descriptor's embedding input (Ollama); Split: its two units' embedding inputs.",
        "",
        "| Table | Raw (chars) | Raw tokens | Descriptor input (chars of text) | Input tokens | Output tokens | "
        "Descriptor (chars) | Embedded tokens | Split units' tokens |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for t, d in data.items():
        L.append(
            f"| {t} {d['name']} | {d['raw_chars']} | {d['raw_tokens']} | {d['prompt_chars']} | {d['input_tokens']} | "
            f"{d['output_tokens']} | {d['description_chars']} | {d['description_embedding_tokens']} | "
            f"{' + '.join(map(str, d['split_tokens']))} |"
        )
    L += [
        "",
        "### 2.2 What the descriptors contain (share of characters, by line label)",
        "",
        "Each non-empty line of each descriptor carries one label (`labels.json`, with the scheme and mixed lines). "
        "Shares are of the labelled characters.",
        "",
        "| Table | " + " | ".join(f"{CATEGORY[c]} ({c})" for c in ORDER) + " | About the table (S+D+V+C) |",
        "|---|" + "---|" * (len(ORDER) + 1),
    ]
    for t, d in data.items():
        s = d["shares"]
        L.append(
            f"| {t} | "
            + " | ".join(f"{s[c]:.0f}%" for c in ORDER)
            + f" | **{s['S'] + s['D'] + s['V'] + s['C']:.0f}%** |"
        )
    allc = {c: sum(d["shares_chars"][c] for d in data.values()) for c in ORDER}
    tot = sum(allc.values())
    L.append(
        "| All | "
        + " | ".join(f"{100 * allc[c] / tot:.0f}%" for c in ORDER)
        + f" | **{100 * (allc['S'] + allc['D'] + allc['V'] + allc['C']) / tot:.0f}%** |"
    )
    L += [
        "",
        "### 2.3 Errors, omissions, redundancy and unsupported statements",
        "",
        "| Table | Errors | Omissions | Redundancy | Unsupported |",
        "|---|---|---|---|---|",
    ]
    for t in data:
        f = labels["findings"][t]
        L.append(
            f"| {t} | "
            + " | ".join("<br>".join(f[k]) or "–" for k in ("errors", "omissions", "redundancy", "unsupported"))  # noqa: RUF001 (intended Unicode)
            + " |"
        )
    L += [
        "",
        "### 2.4 Retrieval of each table (gold-table rank)",
        "",
        "For questions with several gold tables (R12, R13) the rank is that of the best of them, so it repeats under "
        "each of its tables.",
        "",
        "| Table | Question | Need | Raw sem. | Split sem. | Single sem. | Raw lex. any | Split lex. any | Single "
        "lex. any |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for t, d in data.items():
        for r in d["retrieval"]:

            def f(x):
                return "–" if x is None else str(x)  # noqa: RUF001 (intended Unicode)

            L.append(
                f"| {t} | {r['id']}: {r['text']} | {r['need']} | {f(r['raw_semantic'])} | "
                f"{f(r['descriptor_semantic'])} | "
                f"{f(r['descriptor_single_semantic'])} | {f(r['raw_lexical_any'])} | {f(r['descriptor_lexical_any'])} "
                "| "
                f"{f(r['descriptor_single_lexical_any'])} |"
            )
    L += ["", (HERE / "analysis" / "tables6and7.md").read_text().rstrip(), ""]
    L += [(HERE / "analysis" / "prompt.md").read_text().rstrip(), ""]
    L += [
        "### 4.1 The approved prompt, verbatim (`table-descriptor-a1/prompts/describe-v4.md`)",
        "",
        fence(PROMPT.read_text().rstrip()),
        "",
    ]
    L += [(HERE / "analysis" / "conclusions.md").read_text().rstrip(), ""]

    L += [
        "## 6. Artefacts, in full, per table",
        "",
        "For each table: the original table, the raw representation, the complete descriptor input, the complete "
        "descriptor, its line labels, and its two split units. Nothing is abridged.",
        "",
    ]
    notes = (HERE / "analysis" / "per-table.md").read_text()
    for n, (t, d) in enumerate(data.items(), 1):
        L += [f"### 6.{n} {t}: {d['name']}", ""]
        m = re.search(rf"^## {t}\n(.*?)(?=^## T|\Z)", notes, flags=re.S | re.M)
        if m:
            L += ["**Analysis.**", "", m.group(1).strip(), ""]
        L += [
            "**Retrieval (gold-table rank).**",
            "",
            "| Question | Raw sem. | Split sem. | Single sem. | Raw lex. | Split lex. | Single lex. |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in d["retrieval"]:
            L.append(
                f"| {r['id']}: {r['text']} | {r['raw_semantic']} | {r['descriptor_semantic']} | "
                f"{r['descriptor_single_semantic']} | "
                f"{r['raw_lexical_any']} | {r['descriptor_lexical_any']} | {r['descriptor_single_lexical_any']} |"
            )
        L += [
            "",
            f"**Tokens.** Raw {d['raw_tokens']}; descriptor input {d['input_tokens']} (text and image); descriptor "
            f"output {d['output_tokens']}; descriptor embedded whole {d['description_embedding_tokens']}, split "
            f"{' + '.join(map(str, d['split_tokens']))}.",
            "",
        ]
        L += ["#### Original table", ""]
        if SOURCES[n]:
            md = re.sub(r"<!--.*?-->\s*", "", (EXP02 / f"{SOURCES[n]}.md").read_text(), flags=re.S).strip()
            L += [
                f"Experiment 02's reference transcription (`table-retrieval/tables/{SOURCES[n]}.md`; numbers verified "
                "against the PDF text layer):",
                "",
                md,
                "",
            ]
        else:
            L += [
                "No reference transcription exists for this table (Experiment 02 did not use it). The original is the "
                "page region below, which is also the image the descriptor model was given.",
                "",
            ]
        for image in d["images"]:
            L += [f"![{t} as rendered from the PDF page (150 dpi), the descriptor model's input image]({image})", ""]
        L += ["#### Raw representation (the Raw condition's unit, byte for byte)", "", fence(d["raw_text"]), ""]
        L += [
            f"#### Descriptor input (complete prompt text; the image above replaces `[img]`; source `{d['source']}`)",
            "",
            fence(d["prompt"]),
            "",
        ]
        L += ["#### Descriptor (complete, as generated and embedded)", "", fence(d["description"], "markdown"), ""]
        lab = labels["tables"][t]
        lines = d["description"].split("\n")
        L += ["#### Line labels", "", "| Line | Label | Start of line |", "|---|---|---|"]
        for i, code in sorted(lab["labels"].items(), key=lambda x: int(x[0])):
            start = lines[int(i)].strip().replace("|", "\\|")[:90]
            note = f" ({lab['mixed'][i]})" if i in lab.get("mixed", {}) else ""
            L.append(f"| {i} | {code}{note} | {start} |")
        L += ["", "#### The two units of the Descriptor split condition", ""]
        for k, (text, tok) in enumerate(zip(d["split_units"], d["split_tokens"], strict=True), 1):
            L += [f"Unit {k} ({len(text)} characters, {tok} tokens):", "", fence(text, "markdown"), ""]
    (HERE / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {HERE / 'REPORT.md'}")


if __name__ == "__main__":
    main()
