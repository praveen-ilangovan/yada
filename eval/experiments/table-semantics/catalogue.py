"""The twelve logical tables of Experiment 01, built deterministically from a seed.

Every table is synthetic: invented places, codes and figures, no real or personal data. Each builder generates the
data, builds the ``Table`` and adds the table-specific ground-truth facts, computed from the very values it renders
(generic structural facts are added by ``inventory.py``). Changing a builder changes the renderings and the inventory
together, so they cannot drift.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import Counter, defaultdict
from collections.abc import Callable

from model import Cell, Column, Fact, Footnote, Row, Table, cat, empty, fmt, lab, num, txt

MASTER_SEED = 20261210


def F(slug: str, category: str, statement: str, requires: list[str], **kw) -> Fact:
    return Fact(slug, category, statement, requires, **kw)


def numbers(*values: float, tol: float = 0.0) -> dict:
    return {"type": "numbers", "values": list(values), "rel_tol": tol}


def terms(*groups: list[str] | str) -> dict:
    return {"type": "terms", "all_of": [[g] if isinstance(g, str) else list(g) for g in groups]}


def both(*checks: dict) -> dict:
    return {"type": "all", "checks": list(checks)}


def h(text: str, colspan: int = 1, rowspan: int = 1, notes: list[str] | None = None) -> Cell:
    return Cell(text, "label", colspan=colspan, rowspan=rowspan, notes=notes or [])


# ---------------------------------------------------------------------------------------------------------------------
# T01 tiny, simple header, total row


def t01(rng: random.Random) -> Table:
    groups = ["Cereals", "Legumes", "Brassicas", "Root crops"]
    acc = [rng.randint(800, 4200) for _ in groups]
    while len(set(acc)) < len(acc):
        acc = [rng.randint(800, 4200) for _ in groups]
    total = sum(acc)
    share = [round(100 * a / total, 1) for a in acc]
    years = rng.sample(range(2013, 2025), len(groups))
    body = [
        Row([cat(g), num(a), num(s, 1), num(y, thousands=False)])
        for g, a, s, y in zip(groups, acc, share, years, strict=True)
    ]
    body.append(Row([lab("Total"), num(total), num(100.0, 1), empty()], role="total"))
    t = Table(
        id="t01_seed_bank_tiny",
        title="Seed bank accessions (tiny, simple)",
        subject="How many seed accessions a seed bank holds in each crop group, each group's share, and when each "
        "group was last regenerated.",
        heading="Collection holdings",
        entities="crop groups held by the Halden Ridge Seed Bank",
        header_rows=[
            Row([h("Crop group"), h("Accessions"), h("Share of total (%)"), h("Last regeneration")], "header")
        ],
        body_rows=body,
        columns=[
            Column("Crop group", "category", role="stub"),
            Column("Accessions", "number", "accessions (count)"),
            Column("Share of total (%)", "number", "%"),
            Column("Last regeneration", "number", "year", role="attribute"),
        ],
        caption_label="Table 1",
        caption_text="Seed accessions held at the Halden Ridge Seed Bank, by crop group, 31 March 2026",
        context_before=[
            "The Halden Ridge Seed Bank conserves seed of the crops grown in its region. An accession is a distinct "
            "seed sample, kept under its own number.",
            "Regeneration means growing an accession out and harvesting fresh seed when its viability falls.",
        ],
        context_after=[
            "Root crops are also held as clonal material in two field genebanks; that material is not counted in "
            "Table 1."
        ],
        stresses=["tiny", "simple_header", "total_row", "empty_cell_not_applicable", "numeric_and_categorical"],
    )
    i_max, i_min, i_old = acc.index(max(acc)), acc.index(min(acc)), years.index(min(years))
    t.facts += [
        F(
            "largest_group",
            "extreme",
            f"{groups[i_max]} is the largest crop group, with {fmt(acc[i_max])} accessions "
            f"({share[i_max]:.1f}% of the total).",
            ["cells", "column_headers"],
            check=both(terms(groups[i_max]), numbers(acc[i_max])),
        ),
        F(
            "smallest_group",
            "extreme",
            f"{groups[i_min]} is the smallest group, with {fmt(acc[i_min])} accessions.",
            ["cells", "column_headers"],
            importance="detail",
            check=both(terms(groups[i_min]), numbers(acc[i_min])),
        ),
        F(
            "total",
            "total",
            f"The bank holds {fmt(total)} accessions in total; the Total row is the sum of the four "
            "groups and their shares add up to 100%.",
            ["cells", "row_structure"],
            check=numbers(total),
        ),
        F(
            "oldest_regeneration",
            "extreme",
            f"{groups[i_old]} were regenerated longest ago, in {years[i_old]}.",
            ["cells", "column_headers"],
            importance="detail",
            check=both(terms(groups[i_old]), numbers(years[i_old])),
        ),
        F(
            "total_year_blank",
            "empty_cells",
            "The Total row has no regeneration year: the column does not apply to a total.",
            ["cells", "row_structure"],
            importance="detail",
        ),
        F(
            "accession_meaning",
            "definition",
            "An accession is a distinct seed sample kept under its own number.",
            ["context"],
            source="context",
            importance="detail",
            check=terms(["sample"]),
        ),
        F(
            "clonal_excluded",
            "scope",
            "Clonal root-crop material held in field genebanks is not counted in the table.",
            ["context"],
            source="context",
            check=terms(["clonal", "field genebank"]),
        ),
        F(
            "no_species",
            "absent",
            "The table gives no counts of species or varieties, and nothing about seed viability rates.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T02 medium, units in headers, footnotes on cells, empty cells, caption below, source line


def t02(rng: random.Random) -> Table:
    catchments = ["Ash Brook", "Calder Fen", "Morrow Water"]
    stations = [f"WQ-{i:02d}" for i in range(1, 15)]
    assign = [catchments[i * 3 // 14] for i in range(14)]
    rows: list[Row] = []
    data: dict[str, dict[str, float | None]] = {}
    for s, c in zip(stations, assign, strict=True):
        base_n = {"Ash Brook": 2.0, "Calder Fen": 5.5, "Morrow Water": 3.0}[c]
        d = {
            "pH": round(rng.uniform(6.6, 8.2), 1),
            "DO": round(rng.uniform(5.2, 11.0), 1),
            "Turb": rng.randint(2, 60),
            "NO3": round(base_n + rng.uniform(-1.2, 3.0), 1),
            "Temp": round(rng.uniform(7.5, 13.5), 1),
        }
        data[s] = d
    data["WQ-07"] = {k: None for k in data["WQ-07"]}
    data["WQ-11"]["Turb"] = None  # over range
    data["WQ-03"]["DO"] = 5.4  # make sure some stations fall below the concern level
    data["WQ-12"]["DO"] = 5.8
    for s, c in zip(stations, assign, strict=True):
        d = data[s]
        if s == "WQ-07":
            rows.append(Row([cat(s, notes=["a"]), cat(c)] + [empty() for _ in range(5)]))
            continue
        turb = Cell(">400", "text", notes=["b"]) if s == "WQ-11" else num(d["Turb"])
        rows.append(Row([cat(s), cat(c), num(d["pH"], 1), num(d["DO"], 1), turb, num(d["NO3"], 1), num(d["Temp"], 1)]))
    t = Table(
        id="t02_water_quality_units_notes",
        title="River water quality (units, footnotes, empty cells, caption below)",
        subject="Spring water-quality readings (pH, dissolved oxygen, turbidity, nitrate, temperature) at fourteen "
        "river monitoring stations in three catchments.",
        heading="Spring sampling round",
        entities="river monitoring stations",
        header_rows=[
            Row(
                [
                    h("Station"),
                    h("Catchment"),
                    h("pH"),
                    h("Dissolved oxygen (mg/L)"),
                    h("Turbidity (NTU)"),
                    h("Nitrate (mg/L as N)"),
                    h("Water temperature (°C)"),
                ],
                "header",
            )
        ],
        body_rows=rows,
        columns=[
            Column("Station", "category", role="stub"),
            Column("Catchment", "category", role="dimension"),
            Column("pH", "number", "pH units"),
            Column("Dissolved oxygen (mg/L)", "number", "mg/L"),
            Column("Turbidity (NTU)", "number", "NTU"),
            Column("Nitrate (mg/L as N)", "number", "mg/L as N"),
            Column("Water temperature (°C)", "number", "°C"),
        ],
        caption_label="Table 2",
        caption_text="Spring water-quality readings at river monitoring stations, by catchment, April 2026",
        caption_position="below",
        footnotes=[
            Footnote("a", "Station closed for bank repairs during the sampling window; not sampled."),
            Footnote("b", "Reading exceeded the turbidity probe's range (400 NTU); the true value is higher."),
            Footnote("", "Source: Riverwatch spring sampling round (synthetic data for this experiment)."),
        ],
        context_before=[
            "Each spring the Riverwatch programme samples every monitoring station once, within a two-week window.",
            "The programme treats dissolved oxygen below 6.0 mg/L as a concern for fish.",
        ],
        context_after=["Results from the summer round will be published in September."],
        stresses=[
            "medium",
            "units_in_headers",
            "footnote_markers_on_cells",
            "empty_cells_explained_by_note",
            "caption_below",
            "source_line",
            "censored_value",
        ],
    )
    valid = {s: d for s, d in data.items() if d["NO3"] is not None}
    s_no3 = max(valid, key=lambda s: valid[s]["NO3"])  # type: ignore[arg-type,return-value]
    s_do = min(valid, key=lambda s: valid[s]["DO"])  # type: ignore[arg-type,return-value]
    by_c: dict[str, list[float]] = defaultdict(list)
    for s, c in zip(stations, assign, strict=True):
        if data[s]["NO3"] is not None:
            by_c[c].append(data[s]["NO3"])  # type: ignore[arg-type]
    means = {c: sum(v) / len(v) for c, v in by_c.items()}
    c_hi = max(means, key=means.get)  # type: ignore[arg-type]
    low_do = sorted(s for s, d in valid.items() if d["DO"] < 6.0)  # type: ignore[operator]
    t.facts += [
        F(
            "max_nitrate",
            "extreme",
            f"{s_no3} has the highest nitrate, {valid[s_no3]['NO3']:.1f} mg/L as N.",
            ["cells", "column_headers"],
            check=both(terms(s_no3), numbers(valid[s_no3]["NO3"])),
        ),  # type: ignore[arg-type]
        F(
            "min_do",
            "extreme",
            f"{s_do} has the lowest dissolved oxygen, {valid[s_do]['DO']:.1f} mg/L.",
            ["cells", "column_headers"],
            check=both(terms(s_do), numbers(valid[s_do]["DO"])),
        ),  # type: ignore[arg-type]
        F(
            "catchment_nitrate",
            "comparison",
            f"{c_hi} has the highest mean nitrate of the three catchments "
            f"({means[c_hi]:.1f} mg/L as N across its sampled stations).",
            ["cells", "column_headers", "all_rows"],
            check=terms(c_hi),
        ),
        F(
            "wq07_not_sampled",
            "footnote",
            "WQ-07 has no readings because the station was closed for bank repairs and not sampled (note a).",
            ["cells", "footnotes"],
            source="footnotes",
            check=both(terms("WQ-07"), terms(["repair", "closed"])),
        ),
        F(
            "wq11_capped",
            "footnote",
            "WQ-11's turbidity is shown as >400 because the reading exceeded the probe's "
            "400 NTU range; the true value is higher (note b).",
            ["cells", "footnotes"],
            source="footnotes",
            check=both(terms("WQ-11"), numbers(400)),
        ),
        F(
            "low_do_concern",
            "context_join",
            f"{len(low_do)} stations ({', '.join(low_do)}) are below the programme's "
            "6.0 mg/L dissolved-oxygen concern level.",
            ["cells", "column_headers", "context", "all_rows"],
            source="context",
            check=terms(*low_do),
        ),
        F(
            "synthetic_source",
            "footnote",
            "The source line says the data come from the Riverwatch spring sampling round.",
            ["footnotes"],
            source="footnotes",
            importance="detail",
            check=terms("Riverwatch"),
        ),
        F(
            "no_limits",
            "absent",
            "The table states no regulatory limits for nitrate, turbidity or pH, and has no "
            "readings from other seasons.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T03 hierarchical header (year > quarter), units only in caption, provisional marker on a header cell


def t03(rng: random.Random) -> Table:
    regions = ["North Coast", "Upland", "Central Plain", "River Delta", "Southern Hills", "Capital District"]
    season = [0.8, 0.9, 1.0, 1.3]
    growth = [1.32, 1.08, 1.21, 0.88, 1.15, 1.44]
    rng.shuffle(growth)
    vals: dict[str, list[int]] = {}
    for reg, g in zip(regions, growth, strict=True):
        base = rng.randint(180, 820)
        y25 = [round(base * s * rng.uniform(0.96, 1.04)) for s in season]
        y26 = [round(base * g * s * rng.uniform(0.96, 1.04)) for s in season]
        vals[reg] = y25 + y26
    body = []
    change = {}
    for reg in regions:
        v = vals[reg]
        ch = round(100 * (sum(v[4:]) / sum(v[:4]) - 1), 1)
        change[reg] = ch
        body.append(Row([cat(reg)] + [num(x) for x in v] + [num(ch, 1)]))
    hdr = [
        Row(
            [
                h("Region", rowspan=2),
                h("2025", colspan=4),
                h("2026", colspan=4),
                h("Change, 2025 to 2026 (%)", rowspan=2),
            ],
            "header",
        ),
        Row([h("Q1"), h("Q2"), h("Q3"), h("Q4"), h("Q1"), h("Q2"), h("Q3"), h("Q4", notes=["p"])], "header"),
    ]
    cols = [Column("Region", "category", role="stub")]
    cols += [
        Column(f"{y} {q}", "number", "heat pumps installed (count)")
        for y in ("2025", "2026")
        for q in ("Q1", "Q2", "Q3", "Q4")
    ]
    cols.append(Column("Change, 2025 to 2026 (%)", "number", "%"))
    t = Table(
        id="t03_hierarchical_quarters",
        title="Heat pump installations (two-level column header)",
        subject="Quarterly heat pump installations in six regions for 2025 and 2026, and each region's change between "
        "the two years.",
        heading="Installations by region",
        entities="regions",
        header_rows=hdr,
        body_rows=body,
        columns=cols,
        caption_label="Table 3",
        caption_text="Heat pumps installed by region and quarter, 2025 and 2026 (number of installations)",
        footnotes=[Footnote("p", "Provisional: Q4 2026 figures will be revised when late returns arrive.")],
        context_before=[
            "Installers report every heat pump they commission to the regional energy agency each quarter."
        ],
        context_after=["The grant scheme that supported domestic installations closed at the end of June 2026."],
        stresses=[
            "hierarchical_header",
            "column_spans_in_header",
            "row_span_in_header",
            "units_only_in_caption",
            "footnote_marker_on_header_cell",
            "derived_column",
        ],
        markdown_losses=[
            "The year headers spanning four quarter columns are flattened into '2025 Q1' ... '2026 Q4' "
            "leaf headers; the row-spanning 'Region' and 'Change' headers become single header cells."
        ],
    )
    tot = {reg: sum(vals[reg][4:]) for reg in regions}
    r_top = max(tot, key=tot.get)  # type: ignore[arg-type]
    r_grow = max(change, key=change.get)  # type: ignore[arg-type]
    r_fall = [r for r in regions if change[r] < 0]
    all25 = sum(sum(v[:4]) for v in vals.values())
    all26 = sum(sum(v[4:]) for v in vals.values())
    t.facts += [
        F(
            "units_from_caption",
            "unit",
            "The figures are numbers of heat pumps installed (counts); this unit is stated only in the caption.",
            ["caption"],
            source="caption",
            check=terms(["heat pump"]),
        ),
        F(
            "q4_peak",
            "trend",
            "Installations rise through the year: Q4 is the highest quarter in every region in both "
            "years and Q1 the lowest.",
            ["cells", "header_hierarchy", "all_rows"],
            check=terms("Q4"),
        ),
        F(
            "top_region_2026",
            "extreme",
            f"{r_top} installed the most heat pumps in 2026 ({fmt(tot[r_top])}).",
            ["cells", "header_hierarchy", "all_rows"],
            check=both(terms(r_top), numbers(tot[r_top])),
        ),
        F(
            "fastest_growth",
            "extreme",
            f"{r_grow} grew fastest, by {change[r_grow]:.1f}% from 2025 to 2026.",
            ["cells", "column_headers"],
            check=both(terms(r_grow), numbers(change[r_grow])),
        ),
        F(
            "declines",
            "comparison",
            f"{' and '.join(r_fall)} is the only region whose installations fell ({change[r_fall[0]]:.1f}%).",
            ["cells", "column_headers"],
            check=both(terms(*r_fall), numbers(abs(change[r_fall[0]]))),
        ),
        F(
            "no_total_row",
            "derived_total",
            f"The table has no total row; summed across regions, installations went "
            f"from {fmt(all25)} in 2025 to {fmt(all26)} in 2026.",
            ["cells", "header_hierarchy", "all_rows"],
            importance="detail",
            check=numbers(all25, all26, tol=0.02),
        ),
        F(
            "q4_provisional",
            "footnote",
            "Q4 2026 figures are provisional and will be revised (note p).",
            ["header_hierarchy", "footnotes"],
            source="footnotes",
            check=terms("provisional"),
        ),
        F(
            "grant_closed",
            "context",
            "The domestic installation grant scheme closed at the end of June 2026.",
            ["context"],
            source="context",
            importance="detail",
            check=terms("grant"),
        ),
        F(
            "no_types",
            "absent",
            "The table does not break installations down by heat pump type, building type or "
            "cost, and gives no figures before 2025.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T04 row-group header rows, subtotals, grand total, units in headers and caption


def t04(rng: random.Random) -> Table:
    depts = {
        "Parks and Open Spaces": ["Grounds maintenance", "Play areas", "Tree management"],
        "Libraries": ["Branch libraries", "Mobile library", "Digital services", "Archives"],
        "Waste Services": ["Household collection", "Recycling centres", "Street cleansing"],
        "Housing Support": [
            "Homelessness prevention",
            "Temporary accommodation",
            "Adaptation grants",
            "Tenancy advice",
        ],
    }
    body: list[Row] = []
    progs: list[tuple[str, str, int, int]] = []
    subs: dict[str, tuple[int, int]] = {}
    for d, ps in depts.items():
        body.append(Row([lab(d, colspan=5)], role="group"))
        s1 = s2 = 0
        for p in ps:
            a = rng.randint(15, 450) * 10
            factor = rng.uniform(0.88, 1.12)
            if p == "Mobile library":
                factor = 0.5
            if p == "Temporary accommodation":
                factor = 1.27
            b = round(a * factor / 10) * 10
            progs.append((d, p, a, b))
            s1, s2 = s1 + a, s2 + b
            body.append(
                Row(
                    [
                        cat(p, notes=["a"] if p == "Mobile library" else []),
                        num(a),
                        num(b),
                        num(b - a),
                        num(100 * (b - a) / a, 1),
                    ]
                )
            )
        subs[d] = (s1, s2)
        body.append(
            Row([lab(f"Subtotal, {d}"), num(s1), num(s2), num(s2 - s1), num(100 * (s2 - s1) / s1, 1)], role="subtotal")
        )
    t1, t2 = sum(v[0] for v in subs.values()), sum(v[1] for v in subs.values())
    body.append(
        Row([lab("Total, all departments"), num(t1), num(t2), num(t2 - t1), num(100 * (t2 - t1) / t1, 1)], role="total")
    )
    t = Table(
        id="t04_budget_groups_subtotals",
        title="Council budget (row groups, subtotals, grand total)",
        subject="A council's net revenue budget for 2025/26 and 2026/27, by department and programme, with the change "
        "between the years.",
        heading="Revenue budget",
        entities="council programmes, grouped by department",
        header_rows=[
            Row(
                [
                    h("Department and programme"),
                    h("2025/26 (£ thousand)"),
                    h("2026/27 (£ thousand)"),
                    h("Change (£ thousand)"),
                    h("Change (%)"),
                ],
                "header",
            )
        ],
        body_rows=body,
        columns=[
            Column("Department and programme", "category", role="stub"),
            Column("2025/26 (£ thousand)", "number", "£ thousand"),
            Column("2026/27 (£ thousand)", "number", "£ thousand"),
            Column("Change (£ thousand)", "number", "£ thousand"),
            Column("Change (%)", "number", "%"),
        ],
        caption_label="Table 4",
        caption_text="Net revenue budget by department and programme, 2025/26 and 2026/27 (£ thousand)",
        footnotes=[
            Footnote(
                "a", "The mobile library service is suspended from October 2026; the 2026/27 figure covers six months."
            )
        ],
        context_before=[
            "Budgets are shown net of income from fees and charges. The council sets its budget each "
            "February for the financial year beginning in April."
        ],
        context_after=["Capital spending, such as new buildings, is planned separately in the capital programme."],
        stresses=[
            "row_group_headers",
            "subtotals",
            "grand_total",
            "units_in_headers_and_caption",
            "negative_values",
            "footnote_marker_on_row_label",
        ],
        markdown_losses=[
            "Department group rows that span the whole table become a row with the label in the first "
            "cell and empty cells after it."
        ],
    )
    d_top = max(subs, key=lambda d: subs[d][1])
    cut = min(progs, key=lambda p: (p[3] - p[2]) / p[2])
    rise = max(progs, key=lambda p: (p[3] - p[2]) / p[2])
    t.facts += [
        F(
            "grouping",
            "structure",
            "Programmes are grouped under four departments (Parks and Open Spaces, Libraries, "
            "Waste Services, Housing Support), each followed by a subtotal row.",
            ["cells", "row_structure"],
            check=terms("Parks", "Libraries", "Waste", "Housing"),
        ),
        F(
            "totals_consistent",
            "total",
            "Each subtotal is the sum of its department's programmes, and the final row "
            "is the total of all departments.",
            ["cells", "row_structure", "all_rows"],
            check=terms(["subtotal"]),
        ),
        F(
            "grand_total",
            "total",
            f"The total budget goes from £{fmt(t1)} thousand in 2025/26 to £{fmt(t2)} thousand "
            f"in 2026/27, a change of {100 * (t2 - t1) / t1:+.1f}%.",
            ["cells", "row_structure", "column_headers"],
            check=numbers(t1, t2),
        ),
        F(
            "largest_department",
            "extreme",
            f"{d_top} has the largest 2026/27 budget (£{fmt(subs[d_top][1])} thousand).",
            ["cells", "row_structure", "column_headers"],
            check=both(terms(d_top.split()[0]), numbers(subs[d_top][1])),
        ),
        F(
            "largest_cut",
            "extreme",
            f"{cut[1]} has the largest percentage cut ({100 * (cut[3] - cut[2]) / cut[2]:.1f}%).",
            ["cells", "column_headers"],
            check=terms(cut[1]),
        ),
        F(
            "largest_rise",
            "extreme",
            f"{rise[1]} has the largest percentage increase ({100 * (rise[3] - rise[2]) / rise[2]:+.1f}%).",
            ["cells", "column_headers"],
            check=terms(rise[1]),
        ),
        F(
            "mobile_note",
            "footnote",
            "The mobile library service is suspended from October 2026, so its 2026/27 "
            "figure covers six months (note a).",
            ["footnotes"],
            source="footnotes",
            check=terms(["suspend"]),
        ),
        F(
            "net_of_income",
            "context",
            "Budgets are net of income from fees and charges.",
            ["context"],
            source="context",
            check=terms(["net"]),
        ),
        F(
            "units",
            "unit",
            "All money figures are in thousands of pounds (£ thousand).",
            ["column_headers"],
            check=terms(["thousand", "£000", "£k"]),
        ),
        F(
            "no_capital",
            "absent",
            "The table covers revenue budgets only: no capital spending, actual outturn or staffing figures.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T05 timetable: merged body cells (row and column spans), no caption, columns are journeys


def t05(rng: random.Random) -> Table:
    stops = ["Harbour Gate", "Market Square", "Infirmary", "College Road", "Westfield Park", "Airport Terminal"]
    runs = [0] + [rng.randint(3, 9) for _ in stops[1:]]
    cum = [sum(runs[: i + 1]) for i in range(len(stops))]
    weekday = ["06:40", "07:40", "12:10", "17:25"]
    saturday = ["08:15", "14:15"]

    def add(t0: str, m: int) -> str:
        base = dt.datetime(2026, 1, 1, int(t0[:2]), int(t0[3:]))
        return (base + dt.timedelta(minutes=m)).strftime("%H:%M")

    body = []
    for i, s in enumerate(stops):
        cells: list[Cell] = [cat(s)]
        cells += [Cell(add(d, cum[i]), "date") for d in weekday]
        if s == "College Road":
            cells.append(txt("Does not call (road closure)", colspan=2))
        else:
            cells += [Cell(add(d, cum[i]), "date") for d in saturday]
        if i == 0:
            cells.append(txt("Replacement bus every 30 minutes, 09:00 to 18:00", rowspan=len(stops)))
        body.append(Row(cells))
    hdr = [
        Row([h("Stop", rowspan=2), h("Monday to Friday", colspan=4), h("Saturday", colspan=2), h("Sunday")], "header"),
        Row([h(x) for x in weekday] + [h(x) for x in saturday] + [h("All day")], "header"),
    ]
    cols = [Column("Stop", "category", role="stub")]
    cols += [Column(f"Monday to Friday {x}", "date", "time (24-hour)") for x in weekday]
    cols += [Column(f"Saturday {x}", "date", "time (24-hour)") for x in saturday]
    cols.append(Column("Sunday All day", "text", role="attribute"))
    t = Table(
        id="t05_timetable_merged_nocaption",
        title="Shuttle timetable (merged body cells, no caption)",
        subject="Departure times of the Line 4 shuttle at each of its six stops, for four weekday and two Saturday "
        "journeys, and the Sunday replacement service.",
        heading="Line 4 shuttle: winter timetable",
        entities="stops on Line 4 (rows) and journeys (columns)",
        header_rows=hdr,
        body_rows=body,
        columns=cols,
        caption_position="none",
        context_before=[
            "The timetable below shows when the Line 4 shuttle leaves each stop, from Harbour Gate to the "
            "Airport Terminal. Times use the 24-hour clock.",
            "It applies from 5 January to 29 March 2026.",
        ],
        context_after=["On public holidays the Sunday service runs."],
        stresses=[
            "no_caption",
            "body_column_span",
            "body_row_span_full_height",
            "hierarchical_header",
            "columns_are_entities",
            "time_values",
        ],
        markdown_losses=[
            "The Sunday cell spanning all six stops appears only in the first row (the other rows' Sunday "
            "cells are empty).",
            "College Road's Saturday cell spanning both Saturday journeys appears only under the first "
            "Saturday column.",
            "Day-type headers spanning several journeys are flattened into 'Monday to Friday 06:40' etc.",
        ],
    )
    t.facts += [
        F(
            "orientation",
            "structure",
            "Rows are stops in route order and each column is one journey: reading down a "
            "column follows one shuttle from Harbour Gate to Airport Terminal.",
            ["cells", "header_hierarchy"],
            check=terms(["journey", "trip", "departure"]),
        ),
        F(
            "journey_time",
            "derived",
            f"The whole route takes {cum[-1]} minutes from Harbour Gate to Airport Terminal.",
            ["cells"],
            check=numbers(cum[-1]),
        ),
        F(
            "first_last",
            "extreme",
            f"The first weekday departure is 06:40 from Harbour Gate and the last weekday "
            f"departure reaches Airport Terminal at {add('17:25', cum[-1])}.",
            ["cells", "header_hierarchy"],
            importance="detail",
            check=terms("06:40"),
        ),
        F(
            "day_types",
            "header_hierarchy",
            "Journeys are grouped by day type: four on Monday to Friday, two on Saturday, and none on Sunday.",
            ["header_hierarchy"],
            check=terms("Saturday", "Sunday"),
        ),
        F(
            "sunday_bus",
            "merge",
            "On Sundays a replacement bus runs every 30 minutes from 09:00 to 18:00, for every "
            "stop (one cell spanning the whole Sunday column).",
            ["spans"],
            check=both(terms(["replacement bus"]), numbers(30)),
        ),
        F(
            "college_saturday",
            "merge",
            "On Saturdays the shuttle does not call at College Road because of a road "
            "closure (one cell spanning both Saturday journeys).",
            ["spans", "header_hierarchy"],
            check=both(terms("College Road"), terms(["road closure", "does not call"])),
        ),
        F(
            "validity",
            "context",
            "The timetable applies from 5 January to 29 March 2026.",
            ["context"],
            source="context",
            check=terms(["5 January", "January"]),
        ),
        F(
            "holidays",
            "context",
            "On public holidays the Sunday service runs.",
            ["context"],
            source="context",
            importance="detail",
            check=terms(["holiday"]),
        ),
        F(
            "no_fares",
            "absent",
            "The table gives no fares, journey frequencies outside these departures, or accessibility information.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T06 free-text cells, non-"Table N" label, scale defined in a note


RISKS = [
    (
        "Contractor insolvency delays the fit-out of the new depot.",
        "Hold a performance bond and pre-qualify a reserve contractor.",
        "Commercial manager",
    ),
    (
        "Planning conditions on night-time noise restrict early vehicle movements.",
        "Agree a noise management plan with the planning authority before occupation.",
        "Planning lead",
    ),
    (
        "Electricity supply upgrade for vehicle charging is not ready by go-live.",
        "Book the network connection now and hire temporary generators as a fallback.",
        "Fleet engineer",
    ),
    (
        "Staff turnover rises because of the longer commute to the new site.",
        "Offer a shuttle from the old depot for twelve months and consult staff on shift patterns.",
        "HR business partner",
    ),
    (
        "Ground contamination is found during excavation.",
        "Commission a site investigation and hold a remediation contingency.",
        "Project manager",
    ),
    (
        "Cost inflation exceeds the budget contingency.",
        "Fix prices for the main packages and review the contingency monthly.",
        "Finance business partner",
    ),
    (
        "IT systems are not migrated before the move weekend.",
        "Run a full rehearsal of the migration two weeks before the move.",
        "IT service owner",
    ),
    (
        "Neighbours object to increased traffic on the access road.",
        "Hold drop-in sessions and fund a traffic calming scheme.",
        "Communications officer",
    ),
    (
        "Severe weather delays external works.",
        "Schedule external works for late spring and allow float in the programme.",
        "Project manager",
    ),
]


def t06(rng: random.Random) -> Table:
    while True:
        chosen = rng.sample(range(len(RISKS)), 7)
        li = [(rng.randint(1, 5), rng.randint(1, 5)) for _ in chosen]
        ratings = [a * b for a, b in li]
        if ratings.count(max(ratings)) == 1 and sum(r >= 15 for r in ratings) >= 2:
            break

    def band(r: int) -> str:
        return "High" if r >= 15 else "Medium" if r >= 8 else "Low"

    body = []
    for k, (idx, (lk, im), r) in enumerate(zip(chosen, li, ratings, strict=True), start=1):
        risk, mit, owner = RISKS[idx]
        body.append(
            Row(
                [
                    cat(f"R{k}"),
                    txt(risk),
                    num(lk),
                    num(im),
                    Cell(f"{r} ({band(r)})", "category", r),
                    txt(mit),
                    cat(owner),
                ]
            )
        )
    t = Table(
        id="t06_risk_register_freetext",
        title="Project risk register (free-text cells, non-'Table N' label)",
        subject="The risks to a depot relocation project, each with its likelihood, impact, rating, mitigation and "
        "owning role.",
        heading="Risk management",
        entities="project risks",
        header_rows=[
            Row([h("ID"), h("Risk"), h("Likelihood"), h("Impact"), h("Rating"), h("Mitigation"), h("Owner")], "header")
        ],
        body_rows=body,
        columns=[
            Column("ID", "category", role="stub"),
            Column("Risk", "text", role="attribute"),
            Column("Likelihood", "number", "score 1-5"),
            Column("Impact", "number", "score 1-5"),
            Column("Rating", "category", "score 1-25 with band"),
            Column("Mitigation", "text", role="attribute"),
            Column("Owner", "category", role="attribute"),
        ],
        caption_label="Exhibit C",
        caption_text="Risk register for the depot relocation project, as at 1 November 2026",
        footnotes=[
            Footnote(
                "",
                "Likelihood and impact are scored from 1 (very low) to 5 (very high). Rating = "
                "likelihood times impact: 15 or more is High, 8 to 14 Medium, 7 or less Low.",
            )
        ],
        context_before=["The project board reviews the risk register at each monthly meeting."],
        context_after=["Risks rated High are reported to the council's audit committee."],
        stresses=["free_text_cells", "non_table_caption_label", "scale_defined_in_note", "composite_cell_values"],
    )
    top = ratings.index(max(ratings))
    highs = [f"R{k + 1}" for k, r in enumerate(ratings) if r >= 15]
    t.facts += [
        F(
            "top_risk",
            "extreme",
            f"The highest-rated risk is R{top + 1} ({RISKS[chosen[top]][0].rstrip('.')}), rated "
            f"{ratings[top]}; its mitigation is: {RISKS[chosen[top]][1]}",
            ["cells", "column_headers"],
            check=both(terms(f"R{top + 1}"), numbers(ratings[top])),
        ),
        F(
            "high_count",
            "count",
            f"{len(highs)} of the 7 risks are rated High ({', '.join(highs)}).",
            ["cells", "all_rows"],
            check=numbers(len(highs)),
        ),
        F(
            "scale",
            "footnote",
            "Likelihood and impact are scored 1 to 5 and the rating is their product, banded "
            "High (15+), Medium (8-14) and Low (7 or less).",
            ["footnotes"],
            source="footnotes",
            check=both(terms(["likelihood"]), terms(["impact"])),
        ),
        F(
            "owners_are_roles",
            "entity",
            "Each risk has an owner, given as a job role rather than a named person.",
            ["cells", "column_headers"],
            importance="detail",
            check=terms(["owner", "role"]),
        ),
        F(
            "project",
            "caption",
            "The register is for the depot relocation project, as at 1 November 2026.",
            ["caption"],
            source="caption",
            check=terms(["depot"]),
        ),
        F(
            "escalation",
            "context",
            "Risks rated High are reported to the audit committee.",
            ["context"],
            source="context",
            importance="detail",
            check=terms(["audit committee"]),
        ),
        F(
            "no_dates",
            "absent",
            "The register gives no dates for when risks were raised or closed, and no costs of mitigation.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T07 wide (17 columns), two-level header, landscape, missing month


def t07(rng: random.Random) -> Table:
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    season = [1.5, 1.4, 1.15, 0.95, 0.85, 0.75, 0.7, 0.72, 0.85, 1.05, 1.3, 1.5]
    sites = [
        "Rail yard",
        "School gate",
        "Ring road",
        "Allotments",
        "Hospital",
        "Bus station",
        "Riverside path",
        "Industrial estate",
        "Town hall",
        "Reservoir",
    ]
    body = []
    stats = {}
    for i, site in enumerate(sites):
        base = rng.uniform(5.5, 13.5)
        m = [round(base * s * rng.uniform(0.92, 1.08), 1) for s in season]
        sid = f"AQ-{i + 1:02d}"
        shown: list[float | None] = list(m)
        if sid == "AQ-06":
            shown[7] = None
        present = [x for x in shown if x is not None]
        mean, mx, mn = round(sum(present) / len(present), 1), max(present), min(present)
        stats[sid] = (site, mean, mx, mn, shown)
        cells: list[Cell] = [cat(sid, notes=["a"] if sid == "AQ-06" else []), cat(site)]
        cells += [num(x, 1) if x is not None else empty() for x in shown]
        cells += [num(mean, 1), num(mx, 1), num(mn, 1)]
        body.append(Row(cells))
    hdr = [
        Row(
            [
                h("Sensor", rowspan=2),
                h("Site", rowspan=2),
                h("Monthly mean (µg/m³)", colspan=12),
                h("Annual summary (µg/m³)", colspan=3),
            ],
            "header",
        ),
        Row([h(m) for m in months] + [h("Mean"), h("Max"), h("Min")], "header"),
    ]
    cols = [Column("Sensor", "category", role="stub"), Column("Site", "category", role="dimension")]
    cols += [Column(m, "number", "µg/m³") for m in months]
    cols += [Column(x, "number", "µg/m³") for x in ("Mean", "Max", "Min")]
    t = Table(
        id="t07_wide_monthly_pm25",
        title="Air quality, monthly (wide: 17 columns, landscape)",
        subject="Monthly mean PM2.5 concentrations in 2025 at ten urban sensors, with each sensor's annual mean, "
        "maximum and minimum month.",
        heading="Air quality monitoring",
        entities="air quality sensors and their sites",
        header_rows=hdr,
        body_rows=body,
        columns=cols,
        caption_label="Table 7",
        caption_text="Fine particulate matter (PM2.5) at urban monitoring sensors: monthly means, 2025",
        footnotes=[
            Footnote("a", "Sensor offline for calibration in August; its annual figures use the other eleven months.")
        ],
        context_before=["The council's network of low-cost sensors reports particulate concentrations every hour."],
        context_after=["The council uses an annual guideline level of 10 µg/m³ for PM2.5."],
        landscape=True,
        font_size=7.0,
        stresses=[
            "wide",
            "hierarchical_header",
            "landscape_page",
            "seasonal_pattern",
            "missing_value_with_note",
            "summary_columns",
        ],
        markdown_losses=[
            "The group headers 'Monthly mean (µg/m³)' and 'Annual summary (µg/m³)' are folded into each leaf header."
        ],
    )
    hi = max(stats, key=lambda s: stats[s][1])
    lo = min(stats, key=lambda s: stats[s][1])
    above = sorted(s for s in stats if stats[s][1] > 10)
    t.facts += [
        F(
            "seasonal",
            "trend",
            "Concentrations follow a seasonal pattern at every sensor: highest in winter "
            "(December to February) and lowest in summer (June to August).",
            ["cells", "header_hierarchy", "all_rows"],
            check=both(terms(["winter", "December", "January"]), terms(["summer", "July", "June"])),
        ),
        F(
            "highest_site",
            "extreme",
            f"{hi} ({stats[hi][0]}) has the highest annual mean, {stats[hi][1]:.1f} µg/m³.",
            ["cells", "column_headers"],
            check=both(terms([hi, stats[hi][0]]), numbers(stats[hi][1])),
        ),
        F(
            "lowest_site",
            "extreme",
            f"{lo} ({stats[lo][0]}) has the lowest annual mean, {stats[lo][1]:.1f} µg/m³.",
            ["cells", "column_headers"],
            importance="detail",
            check=terms([lo, stats[lo][0]]),
        ),
        F(
            "summary_columns",
            "header_hierarchy",
            "The last three columns summarise each sensor's year (annual mean, "
            "highest and lowest monthly mean); the first twelve are monthly means.",
            ["header_hierarchy"],
            check=terms(["annual"]),
        ),
        F(
            "units",
            "unit",
            "Concentrations are in micrograms per cubic metre (µg/m³).",
            ["column_headers"],
            check=terms(["µg/m³", "µg/m3", "micrograms", "ug/m3"]),
        ),
        F(
            "aq06_gap",
            "footnote",
            "AQ-06 has no August value because it was offline for calibration; its annual "
            "figures use eleven months (note a).",
            ["cells", "footnotes"],
            source="footnotes",
            check=both(terms("AQ-06"), terms(["August", "Aug"])),
        ),
        F(
            "above_guideline",
            "context_join",
            f"{len(above)} of the 10 sensors have an annual mean above the 10 µg/m³ guideline level.",
            ["cells", "context", "all_rows"],
            source="context",
            check=numbers(len(above), 10),
        ),
        F(
            "no_other_pollutants",
            "absent",
            "The table gives no other pollutants (such as PM10 or nitrogen dioxide) and no hourly or daily values.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T08 large (260 rows) across pages, header repeated, final total row


def t08(rng: random.Random) -> Table:
    cats = {
        "Tyres": (0.5, 2.5, 80, 900, 2, 10),
        "Brakes": (1.0, 4.0, 120, 1400, 4, 20),
        "Servicing": (1.5, 5.0, 60, 600, 3, 12),
        "Electrical": (0.5, 6.0, 40, 2200, 2, 30),
        "Bodywork": (2.0, 12.0, 150, 3800, 8, 72),
        "Hydraulics": (1.0, 8.0, 200, 4600, 6, 48),
    }
    weights = [26, 18, 30, 12, 8, 6]
    start = dt.date(2026, 1, 5)
    days = sorted(rng.randint(0, 175) for _ in range(260))
    rows = []
    recs = []
    for k, d in enumerate(days, start=1):
        c = rng.choices(list(cats), weights)[0]
        lo_h, hi_h, lo_c, hi_c, lo_d, hi_d = cats[c]
        rec = (
            f"WO-26-{k:04d}",
            (start + dt.timedelta(days=d)).isoformat(),
            f"V-{rng.randint(101, 148)}",
            rng.choice(["North", "East", "South"]),
            c,
            round(rng.uniform(lo_h, hi_h), 1),
            rng.randint(lo_c, hi_c),
            rng.randint(lo_d, hi_d),
        )
        recs.append(rec)
        rows.append(
            Row(
                [
                    cat(rec[0]),
                    Cell(rec[1], "date"),
                    cat(rec[2]),
                    cat(rec[3]),
                    cat(rec[4]),
                    num(rec[5], 1),
                    num(rec[6]),
                    num(rec[7]),
                ]
            )
        )
    tl, tc, td = round(sum(r[5] for r in recs), 1), sum(r[6] for r in recs), sum(r[7] for r in recs)
    rows.append(Row([lab("Total"), empty(), empty(), empty(), empty(), num(tl, 1), num(tc), num(td)], role="total"))
    t = Table(
        id="t08_large_maintenance_repeated_header",
        title="Fleet maintenance log (large: 260 rows, multi-page, header repeated)",
        subject="Every fleet maintenance work order from January to June 2026, with its date, vehicle, depot, "
        "category, labour hours, parts cost and downtime.",
        heading="Maintenance activity",
        entities="maintenance work orders",
        header_rows=[
            Row(
                [
                    h("Work order"),
                    h("Date"),
                    h("Vehicle"),
                    h("Depot"),
                    h("Category"),
                    h("Labour (h)"),
                    h("Parts cost (£)"),
                    h("Downtime (h)"),
                ],
                "header",
            )
        ],
        body_rows=rows,
        columns=[
            Column("Work order", "category", role="stub"),
            Column("Date", "date", "ISO date", role="dimension"),
            Column("Vehicle", "category", role="dimension"),
            Column("Depot", "category", role="dimension"),
            Column("Category", "category", role="dimension"),
            Column("Labour (h)", "number", "hours"),
            Column("Parts cost (£)", "number", "£"),
            Column("Downtime (h)", "number", "hours"),
        ],
        caption_label="Table 8",
        caption_text="Fleet maintenance work orders, January to June 2026",
        footnotes=[Footnote("", "Downtime runs from the vehicle's withdrawal from service to its return.")],
        context_before=[
            "Every repair or service on a council vehicle is logged as a work order by the depot that carries it out."
        ],
        context_after=["The fleet has 48 vehicles."],
        repeat_header=True,
        font_size=7.5,
        stresses=["large", "multi_page", "repeated_header", "total_row_at_end_only", "dates", "aggregation_needed"],
    )
    cnt = Counter(r[4] for r in recs)
    top_cat, top_n = cnt.most_common(1)[0]
    cost_by = defaultdict(int)
    down_by = defaultdict(int)
    veh = Counter(r[2] for r in recs)
    for r in recs:
        cost_by[r[4]] += r[6]
        down_by[r[3]] += r[7]
    c_cost = max(cost_by, key=cost_by.get)  # type: ignore[arg-type]
    d_down = max(down_by, key=down_by.get)  # type: ignore[arg-type]
    big = max(recs, key=lambda r: r[6])
    v_top, v_n = veh.most_common(1)[0]
    first, last = recs[0][1], recs[-1][1]
    t.facts += [
        F(
            "row_count",
            "shape",
            "The log lists 260 work orders, followed by a single Total row.",
            ["all_rows"],
            check=numbers(260),
        ),
        F(
            "date_range",
            "scope",
            f"Work orders run from {first} to {last}.",
            ["cells", "all_rows"],
            importance="detail",
            check=terms(["January", first, "Jan"]),
        ),
        F(
            "totals",
            "total",
            f"The Total row gives {fmt(tl, 1)} labour hours, £{fmt(tc)} in parts and {fmt(td)} hours of downtime.",
            ["cells", "row_structure"],
            check=numbers(tc),
        ),
        F(
            "top_category",
            "aggregate",
            f"{top_cat} is the most frequent category ({top_n} work orders).",
            ["cells", "all_rows"],
            check=terms(top_cat),
        ),
        F(
            "cost_category",
            "aggregate",
            f"{c_cost} accounts for the most parts cost (£{fmt(cost_by[c_cost])}).",
            ["cells", "all_rows"],
            check=terms(c_cost),
        ),
        F(
            "downtime_depot",
            "aggregate",
            f"{d_down} depot has the most downtime ({fmt(down_by[d_down])} hours).",
            ["cells", "all_rows"],
            importance="detail",
            check=terms(d_down),
        ),
        F(
            "costliest_order",
            "extreme",
            f"The costliest single work order is {big[0]} ({big[4]}, vehicle {big[2]}), with £{fmt(big[6])} of parts.",
            ["cells", "all_rows"],
            check=both(terms(big[0]), numbers(big[6])),
        ),
        F(
            "busiest_vehicle",
            "aggregate",
            f"Vehicle {v_top} has the most work orders ({v_n}).",
            ["cells", "all_rows"],
            importance="detail",
            check=terms(v_top),
        ),
        F(
            "downtime_def",
            "footnote",
            "Downtime runs from withdrawal from service to return.",
            ["footnotes"],
            source="footnotes",
            importance="detail",
            check=terms(["withdraw"]),
        ),
        F(
            "no_mileage",
            "absent",
            "The log has no mileage, driver, supplier or fault-description information, and nothing after June 2026.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T09 large (180 rows) across pages, header NOT repeated, units in a column, flags explained in notes


def t09(rng: random.Random) -> Table:
    analytes = [
        ("Lead", "µg/L", 0.5, 18.0, 10.0, 2),
        ("Cadmium", "µg/L", 0.1, 7.5, 5.0, 2),
        ("Zinc", "mg/L", 0.02, 1.8, None, 3),
        ("Copper", "mg/L", 0.05, 2.9, 2.0, 2),
        ("Nitrate", "mg/L", 0.5, 48.0, None, 1),
    ]
    loq = {"Lead": 1.0, "Cadmium": 0.2, "Zinc": 0.05, "Copper": 0.1, "Nitrate": 1.0}
    rows = []
    recs = []
    date0 = dt.date(2026, 7, 6)
    for k in range(180):
        batch = k // 15 + 1
        name, unit, lo, hi, action, dec = analytes[k % 5]
        v = round(rng.uniform(lo, hi) * rng.choice([0.3, 1, 1, 1]), dec)
        if v < loq[name]:
            res, flag, val = f"<{loq[name]}", "LOQ", None
        else:
            res, flag, val = f"{v:.{dec}f}", ("H" if action is not None and v > action else ""), v
        date = (date0 + dt.timedelta(days=7 * (batch - 1) + (k % 3))).isoformat()
        recs.append((f"S-{k + 1:04d}", f"B{batch:02d}", date, name, val, unit, flag, res))
        rows.append(
            Row(
                [
                    cat(f"S-{k + 1:04d}"),
                    cat(f"B{batch:02d}"),
                    Cell(date, "date"),
                    cat(name),
                    Cell(res, "number" if val is not None else "text", val),
                    cat(unit),
                    cat(flag) if flag else empty(),
                ]
            )
        )
    t = Table(
        id="t09_large_assay_no_repeated_header",
        title="Groundwater assays (large: 180 rows, multi-page, header not repeated)",
        subject="Laboratory results for 180 groundwater samples in twelve batches, five analytes each, with units "
        "and quality flags.",
        heading="Groundwater monitoring results",
        entities="groundwater samples (one analyte result per row)",
        header_rows=[
            Row([h("Sample"), h("Batch"), h("Assay date"), h("Analyte"), h("Result"), h("Unit"), h("Flag")], "header")
        ],
        body_rows=rows,
        columns=[
            Column("Sample", "category", role="stub"),
            Column("Batch", "category", role="dimension"),
            Column("Assay date", "date", "ISO date", role="dimension"),
            Column("Analyte", "category", role="dimension"),
            Column("Result", "number", "see Unit column"),
            Column("Unit", "category", role="attribute"),
            Column("Flag", "category", role="attribute"),
        ],
        caption_label="Table 9",
        caption_text="Laboratory assay results for groundwater samples, batches B01 to B12",
        caption_position="below",
        footnotes=[
            Footnote("LOQ", "Below the limit of quantification; the value shown is the limit."),
            Footnote(
                "H",
                "Above the action level (lead 10 µg/L; cadmium 5 µg/L; copper 2.0 mg/L). Zinc and nitrate "
                "have no action level.",
            ),
        ],
        context_before=[
            "Samples were taken from the monitoring boreholes around the former landfill and analysed by "
            "an accredited laboratory."
        ],
        context_after=["Boreholes with H flags will be resampled in the next quarter."],
        repeat_header=False,
        font_size=7.5,
        stresses=[
            "large",
            "multi_page",
            "header_not_repeated",
            "units_in_a_column",
            "censored_values",
            "flags_explained_in_notes",
            "caption_below",
            "long_format_data",
        ],
    )
    h_by = Counter(r[3] for r in recs if r[6] == "H")
    loq_n = sum(1 for r in recs if r[6] == "LOQ")
    lead = [r for r in recs if r[3] == "Lead" and r[4] is not None]
    top_lead = max(lead, key=lambda r: r[4])
    t.facts += [
        F(
            "long_format",
            "structure",
            "The data are in long format: each row is one analyte result for one sample, "
            "so each sample number has one analyte and the unit is given per row in the Unit column.",
            ["cells", "column_headers"],
            check=terms(["unit"]),
        ),
        F(
            "size",
            "shape",
            "There are 180 results in 12 batches (B01 to B12) of 15, covering five analytes: lead, "
            "cadmium, zinc, copper and nitrate (36 results each).",
            ["cells", "all_rows"],
            check=both(numbers(180), terms("Lead", "Cadmium", "Zinc", "Copper", "Nitrate")),
        ),
        F(
            "h_flags",
            "aggregate",
            f"{sum(h_by.values())} results are flagged H (above the action level): "
            + ", ".join(f"{a} {n}" for a, n in sorted(h_by.items()))
            + ".",
            ["cells", "footnotes", "all_rows"],
            check=numbers(sum(h_by.values())),
        ),
        F(
            "loq",
            "aggregate",
            f"{loq_n} results are below the limit of quantification, shown as '<limit'.",
            ["cells", "footnotes", "all_rows"],
            importance="detail",
            check=numbers(loq_n),
        ),
        F(
            "max_lead",
            "extreme",
            f"The highest lead result is {top_lead[7]} µg/L in sample {top_lead[0]} (batch {top_lead[1]}).",
            ["cells", "all_rows"],
            check=both(numbers(top_lead[4]), terms(top_lead[0])),
        ),
        F(
            "action_levels",
            "footnote",
            "Action levels exist for lead (10 µg/L), cadmium (5 µg/L) and copper "
            "(2.0 mg/L), but not for zinc or nitrate.",
            ["footnotes"],
            source="footnotes",
            check=numbers(10, 5, 2.0),
        ),
        F(
            "landfill",
            "context",
            "The samples come from monitoring boreholes around a former landfill.",
            ["context"],
            source="context",
            check=terms(["landfill"]),
        ),
        F(
            "no_locations",
            "absent",
            "The table gives no borehole locations or depths, and no results for analytes other than the five listed.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T10 three-level column header, row-spanning stub, total row from counts


def _pct(counts: list[int]) -> list[int]:
    """Integer percentages summing to 100 (largest remainder)."""
    n = sum(counts)
    raw = [100 * c / n for c in counts]
    base = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - base[i], reverse=True)[: 100 - sum(base)]:
        base[i] += 1
    return base


def t10(rng: random.Random) -> Table:
    bands = ["18 to 34", "35 to 54", "55 and over"]
    tenures = ["Owner", "Renter"]
    q1_bias = {"18 to 34": 0.38, "35 to 54": 0.52, "55 and over": 0.71}
    q2_bias = {"18 to 34": 0.74, "35 to 54": 0.58, "55 and over": 0.33}
    body = []
    agg = [[0, 0, 0], [0, 0, 0]]
    rows_data = {}
    for b in bands:
        for j, tnr in enumerate(tenures):
            n = rng.randint(80, 260)
            qs = []
            for q, bias in enumerate((q1_bias[b], q2_bias[b] + (0.06 if tnr == "Renter" else -0.04))):
                a = round(n * min(0.92, bias * rng.uniform(0.92, 1.08)))
                neu = round((n - a) * rng.uniform(0.3, 0.5))
                counts = [a, neu, n - a - neu]
                for k in range(3):
                    agg[q][k] += counts[k]
                qs.append(_pct(counts))
            rows_data[(b, tnr)] = (n, qs)
            cells: list[Cell] = [cat(b, rowspan=2)] if j == 0 else []
            cells += [cat(tnr), num(n)] + [num(x) for x in qs[0] + qs[1]]
            body.append(Row(cells))
    n_all = sum(v[0] for v in rows_data.values())
    tot = [_pct(agg[0]), _pct(agg[1])]
    body.append(Row([lab("All respondents", colspan=2), num(n_all)] + [num(x) for x in tot[0] + tot[1]], "total"))
    hdr = [
        Row(
            [
                h("Age band", rowspan=3),
                h("Tenure", rowspan=3),
                h("Respondents (n)", rowspan=3),
                h("Share of respondents (%)", colspan=6),
            ],
            "header",
        ),
        Row(
            [h("Q1. Opening hours meet my needs", colspan=3), h("Q2. I would use a weekend mobile library", colspan=3)],
            "header",
        ),
        Row([h("Agree"), h("Neutral"), h("Disagree")] * 2, "header"),
    ]
    cols = [
        Column("Age band", "category", role="stub"),
        Column("Tenure", "category", role="stub"),
        Column("Respondents (n)", "number", "count", role="attribute"),
    ]
    cols += [Column(f"{q} {r}", "number", "%") for q in ("Q1", "Q2") for r in ("Agree", "Neutral", "Disagree")]
    t = Table(
        id="t10_survey_three_level_header",
        title="Library survey (three-level header, row-spanning stub, total row)",
        subject="Library users' agreement with two statements, by age band and housing tenure, as percentages of "
        "each group, with group sizes.",
        heading="Survey findings",
        entities="respondent groups (age band by tenure)",
        header_rows=hdr,
        body_rows=body,
        columns=cols,
        caption_label="Table 10",
        caption_text="Library user survey: agreement with two statements, by age band and tenure, autumn 2026",
        footnotes=[
            Footnote(
                "",
                "Percentages are of the respondents in each group who answered the question; each "
                "question's three percentages sum to 100.",
            )
        ],
        context_before=["The library service surveyed 1 in 10 registered users in October 2026."],
        context_after=["The weekend mobile library would start in spring 2027 if funded."],
        stresses=[
            "three_level_header",
            "row_span_in_stub",
            "column_span_in_total_row",
            "percent_rows_sum_to_100",
            "group_sizes",
        ],
        markdown_losses=[
            "Three header levels collapse into one row ('Share of respondents (%) Q1. ... Agree').",
            "Each age band appears only on its first tenure row; the second row's age band cell is empty.",
            "'All respondents' spanning two stub columns appears in the first column only.",
        ],
    )
    best_q1 = max(rows_data, key=lambda k: rows_data[k][1][0][0])
    best_q2 = max(rows_data, key=lambda k: rows_data[k][1][1][0])
    t.facts += [
        F(
            "header_levels",
            "header_hierarchy",
            "The columns have three header levels: share of respondents (%), then "
            "the question (Q1 opening hours, Q2 weekend mobile library), then the response (agree, neutral, "
            "disagree).",
            ["header_hierarchy"],
            check=terms(["Q1", "opening hours"], ["Q2", "mobile library"]),
        ),
        F(
            "stub",
            "merge",
            "Rows are age band by tenure: each age band spans an owner row and a renter row.",
            ["spans", "cells"],
            check=terms(["owner"], ["renter"]),
        ),
        F(
            "n_total",
            "total",
            f"{fmt(n_all)} people responded in all.",
            ["cells", "row_structure"],
            check=numbers(n_all),
        ),
        F(
            "overall",
            "total",
            f"Overall, {tot[0][0]}% agree that opening hours meet their needs and {tot[1][0]}% would "
            "use a weekend mobile library.",
            ["cells", "header_hierarchy", "row_structure"],
            check=numbers(tot[0][0], tot[1][0]),
        ),
        F(
            "age_gradient",
            "trend",
            "Agreement with Q1 rises with age, while support for a weekend mobile library (Q2) falls with age.",
            ["cells", "header_hierarchy", "spans", "all_rows"],
            check=terms(["older", "age", "55"], ["younger", "18"]),
        ),
        F(
            "best_q1",
            "extreme",
            f"{best_q1[1]}s aged {best_q1[0]} agree most with Q1 ({rows_data[best_q1][1][0][0]}%).",
            ["cells", "header_hierarchy", "spans"],
            importance="detail",
            check=numbers(rows_data[best_q1][1][0][0]),
        ),
        F(
            "best_q2",
            "extreme",
            f"{best_q2[1]}s aged {best_q2[0]} are keenest on Q2 ({rows_data[best_q2][1][1][0]}%).",
            ["cells", "header_hierarchy", "spans"],
            importance="detail",
            check=numbers(rows_data[best_q2][1][1][0]),
        ),
        F(
            "sum_100",
            "footnote",
            "Each question's three percentages sum to 100 within a row.",
            ["footnotes"],
            source="footnotes",
            importance="detail",
        ),
        F(
            "sample",
            "context",
            "The survey covered 1 in 10 registered users in October 2026.",
            ["context"],
            source="context",
            importance="detail",
            check=terms(["1 in 10", "one in ten", "10%"]),
        ),
        F(
            "no_non_users",
            "absent",
            "The table gives no views of people who are not library users, and no "
            "breakdown by sex, ethnicity or branch.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T11 time series across columns, trends and a crossover, zero vs dash


def t11(rng: random.Random) -> Table:
    years = list(range(2018, 2026))
    n = len(years)

    def series(a: float, b: float, jitter: float) -> list[int]:
        return [round((a + (b - a) * i / (n - 1)) * rng.uniform(1 - jitter, 1 + jitter)) for i in range(n)]

    data = {
        "Wind": series(1800, 5200, 0.05),
        "Solar": series(300, 2600, 0.06),
        "Hydro": series(900, 900, 0.08),
        "Natural gas": series(6000, 3400, 0.04),
        "Coal": [round(x) for x in (1900, 1650, 1300, 980, 640, 310)] + [0, -1],
        "Bioenergy": series(380, 620, 0.05),
    }
    body = []
    for src, vals in data.items():
        cells = [cat(src)]
        for _y, v in zip(years, vals, strict=True):
            if v < 0:
                cells.append(Cell("-", "text", notes=["b"]))
            else:
                cells.append(num(v))
        body.append(Row(cells))
    totals = [sum(max(0, data[s][i]) for s in data) for i in range(n)]
    body.append(Row([lab("Total")] + [num(x) for x in totals], "total"))
    t = Table(
        id="t11_energy_time_series",
        title="Electricity generation by source (years across columns, trends)",
        subject="Annual electricity generation in a grid area from six sources, 2018 to 2025, with yearly totals.",
        heading="Generation mix",
        entities="generation sources",
        header_rows=[Row([h("Source")] + [h(str(y), notes=["p"] if y == 2025 else []) for y in years], "header")],
        body_rows=body,
        columns=[Column("Source", "category", role="stub")] + [Column(str(y), "number", "GWh") for y in years],
        caption_label="Table 11",
        caption_text="Electricity generation by source, Corrin Bay grid area, 2018 to 2025 (GWh)",
        footnotes=[
            Footnote("p", "Provisional."),
            Footnote(
                "b",
                "The last coal plant closed in March 2024: 0 means it generated nothing in 2024 "
                "while still registered; '-' means no coal capacity existed.",
            ),
        ],
        context_before=["The Corrin Bay grid area publishes generation statistics each spring."],
        context_after=["Imports over the interconnector are not included."],
        stresses=["years_across_columns", "trends", "crossover", "zero_vs_dash", "total_row", "units_only_in_caption"],
    )
    cross = next(y for i, y in enumerate(years) if data["Wind"][i] > data["Natural gas"][i])
    ren = lambda i: sum(data[s][i] for s in ("Wind", "Solar", "Hydro", "Bioenergy"))  # noqa: E731
    r18, r25 = round(100 * ren(0) / totals[0]), round(100 * ren(-1) / totals[-1])
    t.facts += [
        F(
            "units",
            "unit",
            "Figures are gigawatt-hours (GWh) of generation; the unit is given only in the caption.",
            ["caption"],
            source="caption",
            check=terms(["GWh", "gigawatt"]),
        ),
        F(
            "years_axis",
            "structure",
            "Years run across the columns (2018 to 2025) and sources down the rows, with a "
            "total for each year in the last row.",
            ["column_headers", "row_structure"],
            check=terms("2018", "2025"),
        ),
        F(
            "growth",
            "trend",
            f"Wind and solar grow steadily: wind from {fmt(data['Wind'][0])} to "
            f"{fmt(data['Wind'][-1])} GWh and solar from {fmt(data['Solar'][0])} to {fmt(data['Solar'][-1])} GWh.",
            ["cells", "all_rows"],
            check=terms("wind", "solar"),
        ),
        F(
            "decline",
            "trend",
            "Natural gas declines and coal falls to zero by 2024.",
            ["cells", "all_rows"],
            check=terms(["gas"], ["coal"]),
        ),
        F(
            "crossover",
            "comparison",
            f"Wind first generates more than natural gas in {cross}.",
            ["cells", "column_headers", "all_rows"],
            check=numbers(cross),
        ),
        F(
            "renewable_share",
            "derived",
            f"The renewable share (wind, solar, hydro, bioenergy) rises from about {r18}% "
            f"in 2018 to about {r25}% in 2025.",
            ["cells", "row_structure", "all_rows"],
            importance="detail",
            check=numbers(r25, tol=0.05),
        ),
        F(
            "zero_vs_dash",
            "footnote",
            "For coal, 0 in 2024 means the plant generated nothing while registered, and "
            "'-' in 2025 means no capacity existed (note b).",
            ["cells", "footnotes"],
            source="footnotes",
            check=terms(["closed", "capacity"]),
        ),
        F(
            "provisional",
            "footnote",
            "2025 figures are provisional.",
            ["footnotes"],
            source="footnotes",
            importance="detail",
            check=terms(["provisional"]),
        ),
        F(
            "no_imports",
            "context",
            "Imports over the interconnector are not included.",
            ["context"],
            source="context",
            check=terms(["import"]),
        ),
        F(
            "no_capacity",
            "absent",
            "The table gives generation only: no installed capacity, prices or emissions.",
            [],
            polarity="absent",
        ),
    ]
    return t


# ---------------------------------------------------------------------------------------------------------------------
# T12 sparse matrix, blank cells with a meaning


def t12(rng: random.Random) -> Table:
    modules = [f"CM-{c}" for c in "ABCDEFGHIJ"]
    fw = ["4.0", "4.1", "4.2", "5.0", "5.1", "5.2", "6.0", "6.1"]
    body = []
    grid: dict[str, list[str]] = {}
    for _i, m in enumerate(modules):
        line = []
        for j, _v in enumerate(fw):
            p_tested = 0.95 - 0.11 * j
            if (m == "CM-C") or rng.random() < p_tested:
                r = rng.random()
                val = "Yes" if r < 0.7 else "Partial" if r < 0.88 else "No"
                if m == "CM-C":
                    val = "Yes"
            else:
                val = ""
            line.append(val)
        grid[m] = line
    grid["CM-A"][7] = ""
    grid["CM-H"] = ["No", "No", "No", "Partial", "Yes", "Yes", "Yes", ""]
    for m in modules:
        body.append(Row([cat(m)] + [cat(x) if x else empty() for x in grid[m]]))
    hdr = [
        Row([h("Connector module", rowspan=2), h("Controller firmware version", colspan=8)], "header"),
        Row([h(v) for v in fw], "header"),
    ]
    t = Table(
        id="t12_sparse_compatibility_matrix",
        title="Compatibility matrix (sparse, blank cells meaningful)",
        subject="Whether each of ten connector modules works with each of eight controller firmware versions, where "
        "tested.",
        heading="Compatibility",
        entities="connector modules (rows) by firmware versions (columns)",
        header_rows=hdr,
        body_rows=body,
        columns=[Column("Connector module", "category", role="stub")]
        + [Column(v, "category", role="measure") for v in fw],
        caption_label="Table 12",
        caption_text="Connector module compatibility with controller firmware",
        footnotes=[
            Footnote(
                "",
                "Yes: all functions work. Partial: works with reduced functions. No: does not work. "
                "Blank: combination not tested.",
            )
        ],
        context_before=[
            "Before upgrading controller firmware, check that every connector module on site is supported."
        ],
        context_after=["Firmware 6.1 was released in October 2026; testing is continuing."],
        stresses=["sparse_matrix", "blank_cells_meaningful", "categorical_values", "hierarchical_header"],
        markdown_losses=[
            "The 'Controller firmware version' header spanning eight columns is folded into each version header."
        ],
    )
    blanks = {v: sum(1 for m in modules if not grid[m][j]) for j, v in enumerate(fw)}
    tested61 = [m for m in modules if grid[m][7]]
    nos = sum(1 for m in modules for x in grid[m] if x == "No")
    all_yes = [m for m in modules if all(x in ("Yes", "") for x in grid[m]) and any(grid[m])]
    t.facts += [
        F(
            "blank_meaning",
            "empty_cells",
            "A blank cell means the combination has not been tested, not that it is incompatible.",
            ["footnotes"],
            source="footnotes",
            check=terms(["not tested", "untested"]),
        ),
        F(
            "testing_falls",
            "trend",
            f"Newer firmware is less tested: {blanks['6.1']} of 10 modules are untested on 6.1, "
            f"against {blanks['4.0']} on 4.0.",
            ["cells", "column_headers", "footnotes", "all_rows"],
            check=terms("6.1"),
        ),
        F(
            "cm_c",
            "extreme",
            "CM-C is the only module tested on every firmware version and works fully on all of them."
            if all_yes == ["CM-C"] or "CM-C" in all_yes
            else "CM-C works on every version.",
            ["cells", "all_rows"],
            check=terms("CM-C"),
        ),
        F(
            "cm_h",
            "trend",
            "CM-H does not work on firmware 4.x, works partially on 5.0 and fully from 5.1.",
            ["cells", "column_headers"],
            importance="detail",
            check=terms("CM-H"),
        ),
        F(
            "no_count",
            "count",
            f"{nos} combinations are marked No.",
            ["cells", "all_rows"],
            importance="detail",
            check=numbers(nos),
        ),
        F(
            "tested_61",
            "count",
            f"Only {len(tested61)} modules have been tested on firmware 6.1 ({', '.join(tested61)}).",
            ["cells", "all_rows"],
            importance="detail",
            check=numbers(len(tested61)),
        ),
        F(
            "release",
            "context",
            "Firmware 6.1 was released in October 2026 and testing continues.",
            ["context"],
            source="context",
            importance="detail",
            check=terms(["October"]),
        ),
        F(
            "no_hardware_rev",
            "absent",
            "The matrix gives no hardware revisions, release dates for older firmware, or reasons for incompatibility.",
            [],
            polarity="absent",
        ),
    ]
    return t


BUILDERS: list[Callable[[random.Random], Table]] = [t01, t02, t03, t04, t05, t06, t07, t08, t09, t10, t11, t12]


def build_all(seed: int = MASTER_SEED) -> list[Table]:
    tables = []
    for i, build in enumerate(BUILDERS, start=1):
        rng = random.Random(seed * 100 + i)
        table = build(rng)
        table.grid(table.header_rows)
        table.grid(table.body_rows)
        tables.append(table)
    return tables
