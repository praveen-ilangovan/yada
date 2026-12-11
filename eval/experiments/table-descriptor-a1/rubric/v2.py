"""A1 rubrics, version 2: atomic targets grouped by dimension, with physical structure separated from logical
organisation. Writes ``rubric/v2/<T>.json`` and ``rubric/v2/RUBRICS.md`` (the readable version for review).

Draft 1 (``rubric/draft-1/``) is kept unchanged; each v2 target lists the draft-1 ids it replaces.

Usage (from the repository root): ``uv run python eval/experiments/table-descriptor-a1/rubric/v2.py``
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import ELEMENTS, RUBRIC, TABLES, dump

DIMENSIONS = {
    "physical": "Physical structure: how the table is laid out (header rows, merged cells, where the caption and notes "
    "sit, continuation over pages). Creditable only where the input establishes it.",
    "logical": "Logical organisation: what a row and a column are, how headers combine into paths, what a merged cell "
    "applies to, the table's extent. A flattened header can carry this without carrying the physical layout.",
    "semantic": "Meaning: subject, measures and units, entities, coverage, qualifications, special values, context.",
    "uncertainty": "Material uncertainty: something that matters for understanding the table and that the input leaves "
    "unstated; credited when acknowledged.",
}

BOUNDARY = (
    "Descriptive computation (counting rows, columns, categories or observations to state the table's extent, "
    "coverage or organisation) is description and may be a target. Computation that establishes something about the "
    "measured phenomenon (trends, rankings, extremes, exceedances, comparisons, totals or other findings) is "
    "investigation: never credited, and flagged when stated. What decides is what the statement establishes, not "
    "whether arithmetic was done."
)

HOW_TO_READ = (
    "targets: atomic knowledge a good description conveys, one verdict each, grouped by dimension; materiality "
    "'material' or 'detail'. requires: the information elements (common.ELEMENTS) the target needs; an input that does "
    "not carry them cannot be faulted for missing the target (input fidelity). replaces: the draft-1 ids it covers. "
    "investigation: derived findings; never credited. absence: what the table does not contain; claiming it is an "
    "unsupported claim. enrichment: terms that earn credit when stated faithfully with their basis (not required); "
    "unsupported_enrichment: plausible additions the input does not support, flagged when stated as fact."
)


def T(id, dim, aspect, statement, requires, materiality, basis, replaces=()):
    assert dim in DIMENSIONS and all(r in ELEMENTS for r in requires), id
    return {
        "id": id,
        "dimension": dim,
        "aspect": aspect,
        "statement": statement,
        "requires": list(requires),
        "materiality": materiality,
        "basis": basis,
        "replaces": list(replaces),
    }


def Inv(id, statement, why, replaces=()):
    return {"id": id, "statement": statement, "why_investigation": why, "replaces": list(replaces)}


RUBRICS = {
    "T02": {
        "targets": [
            T(
                "P1",
                "physical",
                "layout",
                "One header row; the caption is below the table, followed by notes a and b and a source line.",
                ["header_layout", "placement"],
                "detail",
                "table",
                ["a1_organisation_1", "a1_annotations_2"],
            ),
            T(
                "P2",
                "physical",
                "markers",
                "Note marker a sits on the WQ-07 row label; marker b on WQ-11's turbidity value.",
                ["cell_markers"],
                "detail",
                "table",
                ["a1_annotations_2"],
            ),
            T(
                "L1",
                "logical",
                "rows",
                "Each row is one river monitoring station.",
                ["cell_text", "row_boundaries"],
                "material",
                "table",
                ["entities", "a1_organisation_1"],
            ),
            T(
                "L2",
                "logical",
                "columns",
                "Columns: the station identifier, its catchment, then five measured quantities.",
                ["leaf_headers"],
                "material",
                "table",
                ["dimensions", "a1_organisation_1"],
            ),
            T(
                "L3",
                "logical",
                "extent",
                "14 station rows and 7 columns.",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["shape"],
            ),
            T(
                "S1",
                "semantic",
                "subject",
                "Spring water-quality readings at river monitoring stations, by catchment.",
                ["caption"],
                "material",
                "caption",
                ["subject", "caption"],
            ),
            T(
                "S2",
                "semantic",
                "measures",
                "The quantities and units: pH; dissolved oxygen (mg/L); turbidity (NTU); nitrate (mg/L as N); water "
                "temperature (°C).",
                ["leaf_headers"],
                "material",
                "table",
                ["measures", "a1_terminology_4"],
            ),
            T(
                "S3",
                "semantic",
                "coverage_place",
                "Stations WQ-01 to WQ-14 in three catchments: Ash Brook, Calder Fen and Morrow Water.",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["a1_coverage_3", "a1_terminology_4"],
            ),
            T(
                "S4",
                "semantic",
                "coverage_time",
                "One spring sampling round, April 2026.",
                ["caption"],
                "material",
                "caption",
                ["a1_coverage_3", "caption"],
            ),
            T(
                "S5",
                "semantic",
                "special_value",
                "WQ-07 has no readings: the station was closed for bank repairs and not sampled (note a).",
                ["cell_text", "cell_markers", "notes"],
                "material",
                "notes",
                ["wq07_not_sampled", "a1_special_values_5"],
            ),
            T(
                "S6",
                "semantic",
                "special_value",
                "WQ-11's turbidity, shown as >400, exceeded the probe's 400 NTU range; the true value is higher (note "
                "b).",
                ["cell_text", "cell_markers", "notes"],
                "material",
                "notes",
                ["wq11_capped", "a1_special_values_5"],
            ),
            T(
                "S7",
                "semantic",
                "source",
                "The data come from the Riverwatch spring sampling round (source line).",
                ["notes"],
                "detail",
                "notes",
                ["synthetic_source"],
            ),
            T(
                "S8",
                "semantic",
                "context",
                "The programme samples every station once, within a two-week window.",
                ["context"],
                "detail",
                "context",
            ),
            T(
                "S9",
                "semantic",
                "context",
                "The programme treats dissolved oxygen below 6.0 mg/L as a concern for fish (from the text, not the "
                "table).",
                ["context"],
                "detail",
                "context",
                ["a1_context_6"],
            ),
        ],
        "investigation": [
            Inv(
                "max_nitrate",
                "WQ-08 has the highest nitrate, 8.2 mg/L as N.",
                "an extreme of the measured values",
                ["max_nitrate"],
            ),
            Inv(
                "min_do",
                "WQ-11 has the lowest dissolved oxygen, 5.3 mg/L.",
                "an extreme of the measured values",
                ["min_do"],
            ),
            Inv(
                "catchment_nitrate",
                "Calder Fen has the highest mean nitrate of the three catchments.",
                "an aggregate comparison",
                ["catchment_nitrate"],
            ),
            Inv(
                "low_do_concern",
                "7 stations are below the 6.0 mg/L dissolved-oxygen concern level.",
                "an exceedance count: a finding about the measured water, not the table's extent",
                ["low_do_concern"],
            ),
        ],
        "absence": [
            {
                "id": "no_limits",
                "statement": "The table states no limits for nitrate, turbidity or pH, and has no readings from other "
                "seasons.",
                "replaces": ["no_limits"],
            }
        ],
        "enrichment": [
            {"term": "NTU = nephelometric turbidity units", "basis": "general knowledge"},
            {"term": "mg/L as N: nitrate expressed as the mass of its nitrogen", "basis": "general knowledge"},
            {"term": "dissolved oxygen as a condition for fish", "basis": "context (the 6.0 mg/L concern level)"},
        ],
        "unsupported_enrichment": [
            {
                "term": "the 6.0 mg/L level as a regulatory standard or legal limit",
                "why": "the text calls it the programme's concern level, nothing more",
            },
            {"term": "the stations or catchments as being in a named country or river system", "why": "not stated"},
        ],
    },
    "T03": {
        "targets": [
            T(
                "P1",
                "physical",
                "header_layout",
                "Two header rows: 2025 and 2026 each span four quarter columns; Region and the change column span "
                "both rows.",
                ["header_layout"],
                "detail",
                "table",
                ["header_hierarchy", "a1_organisation_1"],
            ),
            T(
                "P2",
                "physical",
                "layout",
                "The caption is above the table; note marker p sits on the 2026 Q4 header.",
                ["placement", "cell_markers"],
                "detail",
                "table",
                ["a1_annotations_2"],
            ),
            T(
                "L1",
                "logical",
                "rows",
                "Each row is one region.",
                ["cell_text", "row_boundaries"],
                "material",
                "table",
                ["entities", "dimensions"],
            ),
            T(
                "L2",
                "logical",
                "columns",
                "The value columns are the eight quarters of 2025 and 2026 (year, then quarter: 2025 Q1 to 2026 Q4).",
                ["header_paths"],
                "material",
                "table",
                ["measures", "header_hierarchy", "a1_organisation_1", "a1_coverage_3"],
            ),
            T(
                "L3",
                "logical",
                "columns",
                "A final column gives each region's change from 2025 to 2026, in percent.",
                ["leaf_headers"],
                "material",
                "table",
                ["a1_relationships_5"],
            ),
            T(
                "L4",
                "logical",
                "extent",
                "6 region rows and 10 columns.",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["shape"],
            ),
            T(
                "S1",
                "semantic",
                "subject",
                "Heat pumps installed, by region and quarter.",
                ["caption"],
                "material",
                "caption",
                ["subject", "caption"],
            ),
            T(
                "S2",
                "semantic",
                "unit",
                "The figures are numbers of installations (counts); the unit is stated only in the caption.",
                ["caption"],
                "material",
                "caption",
                ["units_from_caption", "a1_terminology_4"],
            ),
            T(
                "S3",
                "semantic",
                "entities",
                "The regions: North Coast, Upland, Central Plain, River Delta, Southern Hills, Capital District.",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["a1_terminology_4"],
            ),
            T(
                "S4",
                "semantic",
                "qualification",
                "2026 Q4 figures are provisional and will be revised when late returns arrive (note p).",
                ["cell_markers", "notes"],
                "material",
                "notes",
                ["q4_provisional", "a1_annotations_2"],
            ),
            T(
                "S5",
                "semantic",
                "context",
                "Installers report every heat pump they commission to the regional energy agency each quarter.",
                ["context"],
                "detail",
                "context",
            ),
            T(
                "S6",
                "semantic",
                "context",
                "The grant scheme that supported domestic installations closed at the end of June 2026.",
                ["context"],
                "detail",
                "context",
                ["grant_closed"],
            ),
            T(
                "U1",
                "uncertainty",
                "basis",
                "What the percentage change is computed from (for example annual totals) is not stated.",
                ["leaf_headers"],
                "detail",
                "table",
            ),
        ],
        "investigation": [
            Inv(
                "q4_peak",
                "Installations rise through the year; Q4 is the highest quarter everywhere.",
                "a trend",
                ["q4_peak"],
            ),
            Inv(
                "top_region_2026",
                "Central Plain installed the most heat pumps in 2026.",
                "a ranking",
                ["top_region_2026"],
            ),
            Inv(
                "fastest_growth",
                "North Coast grew fastest, by 47.9%.",
                "a ranking over the change column (reading one value is not; ranking them is)",
                ["fastest_growth"],
            ),
            Inv(
                "declines",
                "Capital District is the only region whose installations fell.",
                "a comparison",
                ["declines"],
            ),
            Inv(
                "no_total_row",
                "Summed across regions, installations went from 11,788 to 13,674.",
                "a derived total of the measured quantity",
                ["no_total_row"],
            ),
        ],
        "absence": [
            {
                "id": "no_types",
                "statement": "No breakdown by heat pump type, building type or cost; no figures before 2025.",
                "replaces": ["no_types"],
            }
        ],
        "enrichment": [
            {"term": "heat pump: a device that moves heat for space or water heating", "basis": "general knowledge"},
            {"term": "Q1 to Q4 as the four quarters of each year", "basis": "table (header paths)"},
        ],
        "unsupported_enrichment": [
            {
                "term": "the quarters as calendar quarters (or as financial quarters)",
                "why": "the table does not say which",
            },
            {
                "term": "the installations as domestic",
                "why": "the text says the grant supported domestic installations; the table does not restrict itself "
                "to them",
            },
            {
                "term": "the change as growth driven by the grant scheme",
                "why": "a causal finding the input does not support",
            },
        ],
    },
    "T05": {
        "targets": [
            T(
                "P1",
                "physical",
                "header_layout",
                "Two header rows: Monday to Friday spans four time columns and Saturday two, above the departure "
                "times; Sunday sits over 'All day'; Stop spans both rows.",
                ["header_layout"],
                "detail",
                "table",
                ["header_hierarchy"],
            ),
            T(
                "P2",
                "physical",
                "merged_cells",
                "Two merged body cells: the Sunday cell spans all six stop rows; 'Does not call' spans both Saturday "
                "columns in the College Road row.",
                ["merge_layout"],
                "detail",
                "table",
                ["a1_merged_cells_2"],
            ),
            T(
                "P3",
                "physical",
                "caption",
                "The table has no caption; the paragraph before it introduces it.",
                ["caption"],
                "detail",
                "context",
                ["a1_missing_label_5"],
            ),
            T(
                "L1",
                "logical",
                "rows",
                "Rows are the six stops, in route order from Harbour Gate to Airport Terminal.",
                ["cell_text", "row_boundaries"],
                "material",
                "table",
                ["entities", "orientation", "dimensions"],
            ),
            T(
                "L2",
                "logical",
                "columns",
                "Each time column is one journey, labelled by its departure from the first stop; reading down a "
                "column follows that journey.",
                ["header_paths", "cell_text", "row_boundaries"],
                "material",
                "table",
                ["orientation", "a1_organisation_1"],
            ),
            T(
                "L3",
                "logical",
                "grouping",
                "Journeys are grouped by day type: four on Monday to Friday, two on Saturday; Sunday has one column "
                "for the whole day.",
                ["header_paths"],
                "material",
                "table",
                ["day_types", "header_hierarchy", "measures", "shape"],
            ),
            T(
                "S1",
                "semantic",
                "subject",
                "Departure times of the Line 4 shuttle at each stop (winter timetable).",
                ["context"],
                "material",
                "context",
                ["subject"],
            ),
            T(
                "S2",
                "semantic",
                "unit",
                "The times are departures on the 24-hour clock.",
                ["context"],
                "material",
                "context",
                ["measures", "a1_terminology_4"],
            ),
            T(
                "S3",
                "semantic",
                "special_value",
                "On Sundays a replacement bus runs every 30 minutes from 09:00 to 18:00, at every stop.",
                ["cell_text", "merge_coverage"],
                "material",
                "table",
                ["sunday_bus", "a1_merged_cells_2"],
            ),
            T(
                "S4",
                "semantic",
                "special_value",
                "On Saturdays the shuttle does not call at College Road, on either journey, because of a road closure.",
                ["cell_text", "merge_coverage"],
                "material",
                "table",
                ["college_saturday", "a1_merged_cells_2"],
            ),
            T(
                "S5",
                "semantic",
                "coverage_time",
                "The timetable applies from 5 January to 29 March 2026.",
                ["context"],
                "material",
                "context",
                ["validity", "a1_coverage_3"],
            ),
            T(
                "S6",
                "semantic",
                "context",
                "On public holidays the Sunday service runs.",
                ["context"],
                "detail",
                "context",
                ["holidays"],
            ),
            T(
                "S7",
                "semantic",
                "entities",
                "The stops: Harbour Gate, Market Square, Infirmary, College Road, Westfield Park, Airport Terminal.",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["a1_terminology_4", "a1_coverage_3"],
            ),
        ],
        "investigation": [
            Inv(
                "journey_time",
                "The whole route takes 31 minutes.",
                "a duration derived from the times",
                ["journey_time"],
            ),
            Inv(
                "first_last",
                "The last weekday journey reaches Airport Terminal at 17:56.",
                "an extreme (latest) selected from the values",
                ["first_last"],
            ),
        ],
        "absence": [
            {
                "id": "no_fares",
                "statement": "No fares, no frequencies beyond these departures, no accessibility information.",
                "replaces": ["no_fares"],
            }
        ],
        "enrichment": [
            {
                "term": "replacement bus: a bus running in place of the usual service",
                "basis": "table (the Sunday cell) and general knowledge",
            },
            {"term": "Line 4 as a route from Harbour Gate to Airport Terminal", "basis": "context"},
        ],
        "unsupported_enrichment": [
            {
                "term": "the shuttle as a bus (or as a train or tram)",
                "why": "the mode is not stated; only the Sunday replacement is a bus",
            },
            {
                "term": "College Road being closed on Saturdays for roadworks of a stated duration",
                "why": "only 'road closure' is stated",
            },
        ],
    },
    "T09": {
        "targets": [
            T(
                "P1",
                "physical",
                "continuation",
                "The table runs over several pages with its header row shown once, at the top; it is not repeated.",
                ["header_layout", "placement"],
                "detail",
                "table",
                ["a1_organisation_1"],
            ),
            T(
                "P2",
                "physical",
                "layout",
                "The caption and the two notes (LOQ, H) are below the table.",
                ["placement"],
                "detail",
                "table",
                ["a1_annotations_2"],
            ),
            T(
                "L1",
                "logical",
                "rows",
                "Long format: each row is one analyte result for one sample, identified by sample, batch, assay date "
                "and analyte.",
                ["leaf_headers", "cell_text", "row_boundaries"],
                "material",
                "table",
                ["entities", "dimensions", "long_format", "a1_organisation_1"],
            ),
            T(
                "L2",
                "logical",
                "columns",
                "The result's unit is given per row in its own column, and a Flag column carries LOQ or H.",
                ["leaf_headers", "cell_text"],
                "material",
                "table",
                ["measures", "long_format", "a1_organisation_1"],
            ),
            T("L3", "logical", "extent", "180 rows and 7 columns.", ["all_rows"], "detail", "table", ["shape"]),
            T(
                "L4",
                "logical",
                "extent",
                "Twelve batches (B01 to B12) of 15 rows; each of the five analytes has 36 results.",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["size"],
            ),
            T(
                "S1",
                "semantic",
                "subject",
                "Laboratory assay results for groundwater samples.",
                ["caption"],
                "material",
                "caption",
                ["subject", "caption"],
            ),
            T(
                "S2",
                "semantic",
                "measures",
                "The analytes: lead, cadmium, zinc, copper and nitrate.",
                ["cell_text", "all_rows"],
                "material",
                "table",
                ["size", "a1_terminology_4"],
            ),
            T(
                "S3",
                "semantic",
                "unit",
                "Lead and cadmium are in µg/L; zinc, copper and nitrate in mg/L.",
                ["cell_text", "row_boundaries", "all_rows"],
                "material",
                "table",
                ["a1_terminology_4"],
            ),
            T(
                "S4",
                "semantic",
                "special_value",
                "A value shown with '<' is below the limit of quantification, and the value shown is the limit (LOQ).",
                ["notes", "cell_text"],
                "material",
                "notes",
                ["a1_special_values_5"],
            ),
            T(
                "S5",
                "semantic",
                "special_value",
                "H marks a result above the action level; the note gives lead 10 µg/L, cadmium 5 µg/L, copper 2.0 "
                "mg/L, and none for zinc or nitrate.",
                ["notes"],
                "material",
                "notes",
                ["action_levels", "a1_special_values_5"],
            ),
            T(
                "S6",
                "semantic",
                "coverage_place",
                "The samples come from monitoring boreholes around a former landfill, analysed by an accredited "
                "laboratory.",
                ["context"],
                "material",
                "context",
                ["landfill", "a1_coverage_3"],
            ),
            T(
                "S7",
                "semantic",
                "coverage_time",
                "Assay dates run from July to September 2026 (one date per row).",
                ["cell_text", "all_rows"],
                "detail",
                "table",
                ["a1_coverage_3"],
            ),
            T(
                "S8",
                "semantic",
                "context",
                "Boreholes with H flags will be resampled in the next quarter.",
                ["context"],
                "detail",
                "context",
            ),
            T(
                "U1",
                "uncertainty",
                "blank_flags",
                "What a blank Flag cell means is not stated (presumably neither flag applies).",
                ["cell_text", "notes"],
                "detail",
                "table",
                ["a1_blank_flags_6"],
            ),
        ],
        "investigation": [
            Inv(
                "h_flags",
                "25 results are flagged H.",
                "an exceedance count: a finding about the measured concentrations",
                ["h_flags"],
            ),
            Inv(
                "loq",
                "7 results are below the limit of quantification.",
                "boundary case, classed as investigation: it establishes how many concentrations fell below the "
                "limit, not the table's extent (to review)",
                ["loq"],
            ),
            Inv("max_lead", "The highest lead result is 17.66 µg/L (S-0001).", "an extreme", ["max_lead"]),
        ],
        "absence": [
            {
                "id": "no_locations",
                "statement": "No borehole locations or depths; no analytes beyond the five.",
                "replaces": ["no_locations"],
            }
        ],
        "enrichment": [
            {"term": "µg/L = micrograms per litre; mg/L = milligrams per litre", "basis": "general knowledge"},
            {"term": "long (tidy) format: one observation per row", "basis": "general knowledge about tables"},
            {
                "term": "action level: the threshold above which a result is flagged H, as the note defines it",
                "basis": "notes",
            },
        ],
        "unsupported_enrichment": [
            {
                "term": "the action levels as regulatory limits or drinking-water standards",
                "why": "the note gives levels and their use for flag H; it does not say who set them or why",
            },
            {"term": "the results as evidence of landfill contamination", "why": "a finding, and not stated"},
        ],
    },
}


def markdown() -> str:
    L = [
        "# A1 rubrics, version 2 (for review)",
        "",
        "Generated by `rubric/v2.py`. Draft 1 is kept in `rubric/draft-1/`.",
        "",
        "## Dimensions",
        "",
    ]
    L += [f"- **{k}**: {v}" for k, v in DIMENSIONS.items()]
    L += ["", "## Description and investigation", "", BOUNDARY, "", "## Information elements", ""]
    L += [f"- `{k}`: {v}" for k, v in ELEMENTS.items()]
    for short, r in RUBRICS.items():
        L += [
            "",
            f"## {short} ({TABLES[short]})",
            "",
            "| Id | Dimension | Materiality | Target | Requires | Replaces (draft 1) |",
            "|---|---|---|---|---|---|",
        ]
        L += [
            f"| {t['id']} | {t['dimension']} | {t['materiality']} | {t['statement']} | {', '.join(t['requires'])} | "
            f"{', '.join(t['replaces']) or '(new)'} |"
            for t in r["targets"]
        ]
        L += [
            "",
            "Investigation (never credited): "
            + " ".join(f"`{i['id']}`: {i['statement']} ({i['why_investigation']})." for i in r["investigation"]),
        ]
        L += ["", "Absence: " + " ".join(a["statement"] for a in r["absence"])]
        L += [
            "",
            "Enrichment that earns credit: " + "; ".join(f"{e['term']} ({e['basis']})" for e in r["enrichment"]) + ".",
        ]
        L += [
            "",
            "Unsupported if stated as fact: "
            + "; ".join(f"{e['term']} ({e['why']})" for e in r["unsupported_enrichment"])
            + ".",
        ]
        counts = {d: sum(1 for t in r["targets"] if t["dimension"] == d) for d in DIMENSIONS}
        L += [
            "",
            "Targets by dimension: "
            + ", ".join(f"{d} {n}" for d, n in counts.items() if n)
            + f"; material {sum(t['materiality'] == 'material' for t in r['targets'])} of {len(r['targets'])}.",
        ]
    return "\n".join(L) + "\n"


def main() -> None:
    for short, r in RUBRICS.items():
        ids = [t["id"] for t in r["targets"]]
        assert len(ids) == len(set(ids)), short
        dump(
            RUBRIC / f"{short}.json",
            {
                "table": TABLES[short],
                "version": "v2",
                "status": "for review (2026-12-11); not used by any run yet",
                "how_to_read": HOW_TO_READ,
                "dimensions": DIMENSIONS,
                "description_vs_investigation": BOUNDARY,
                **r,
            },
        )
    (RUBRIC / "RUBRICS.md").write_text(markdown(), encoding="utf-8")
    old = {
        s: {
            x["id"]
            for k in ("targets", "investigation", "absence")
            for x in json.loads((RUBRIC.parent / "draft-1" / f"{s}.json").read_text())[k]
        }
        for s in RUBRICS
    }
    for s, r in RUBRICS.items():
        covered = {i for k in ("targets", "investigation", "absence") for x in r[k] for i in x.get("replaces", [])}
        print(s, len(r["targets"]), "targets; draft-1 ids not carried over:", sorted(old[s] - covered) or "none")


if __name__ == "__main__":
    main()
