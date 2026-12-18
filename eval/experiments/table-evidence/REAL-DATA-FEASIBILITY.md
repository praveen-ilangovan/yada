# Real-world records for the constructed corpus: feasibility (2026-12-18)

A short, time-boxed check, as the reviewers asked: about 30 minutes of web reading. Nothing was downloaded on purpose,
generated, run or changed. A PDF the fetch tool saved was read locally. Each statement is **[checked]** (on a page
read today, cited) or **[not checked]** / **[interpretation]**.

## Recommendation

**Approach 2, but not on Thames Water's data.**
- **Backbone:** the Annual Performance Report (APR) tables of a water company that publishes them under an **open
  licence**. Northumbrian Water publishes four years of APR tables as Excel and CSV under **CC BY 4.0**.
- **Identity:** re-identified as a fictional company, with the attribution CC BY requires, and changes indicated.
- **Synthetic records only where the APR has none:** transaction-level spend, contracts and assets, generated to
  reconcile with the real aggregates.
- **Thames Water's terms** reserve all rights and forbid changes to downloaded content. Its records can't be
  modified, rendered as DOCX and prose twins, or committed. At most they are a reference for what real amendments
  look like.

## 1. What was found

| Question | Thames Water | Northumbrian Water (NWG) | Ofwat | Octopus Energy |
|---|---|---|---|---|
| **Multi-year machine-readable records** | **[checked]** APRs 2020-21 to 2025-26. Every year has APR tables as xlsx, plus models; reporting criteria and accounting methodology statements per year ([regulatory library](https://www.thameswater.co.uk/about-us/performance/regulatory-library)) | **[checked]** APR tables 2022-23 to 2025-26, xlsx; CSV from 2023-24; CSV metadata ([open data](https://www.nwg.co.uk/open-data/)) | **[not checked]** Its pages refused automated access (HTTP 403). Search results show it sets the APR table formats (RAG 3, RAG 4) and publishes performance-report data | **[not checked]** Not a regulated monopoly with an APR. Probably statutory accounts only. Not pursued |
| **Structure** | **[checked]** Standard Ofwat tables: 1A–1F financial, 2A–2R price review and segmental, 3A–3K performance commitments, 4A onwards additional ([APR 2025-26](https://www.thameswater.co.uk/media-library/2upd1y40/apr-2025-26.pdf), per search) | Same Ofwat table set (file names "3A-3J", "excluding 3A-3J") **[checked]** | Common format for all companies | – |
| **Relationships across tables and periods** | **[checked]** The 2023-24 amendment summary names cross-table identities: 3D.4–3D.5 must equal relevant lines of 2E and 2K; 2B.7 and 2B.10 follow 4D and 4E; 4D and 4E align with 4J to 4M; 7A follows 4K.14 ([summary](https://www.thameswater.co.uk/media-library/yelcgvtp/amendment-summary-2023-24-apr.pdf)) | Same tables, so the same identities should hold **[not checked on the data]** | Line definitions in RAG 4 make the identities explicit **[not checked]** | – |
| **Natural discrepancies, corrections, restatements** | **[checked]** Amendments published for 2021-22, 2022-23, 2023-24 (a 28 MB amended APR and a summary) and 2024-25; restated 2020-21 bioresources tables. The 2023-24 summary lists a total that didn't sum its components (2N.50), transposition errors (7B.3), corrected prior-year capex (7F), a credit rating change (4H.10), and revised lease dates, with "previously reported" and "restated" extracts | **[not checked]** Whether NWG published amendments. Prior-year comparatives within each year's tables would let restatements be detected deterministically | – | – |
| **Deterministic ground truth** | Possible in principle (line-referenced values, totals, cross-table identities, comparatives), but terms block use (below) | **[interpretation]** Same; each value is a line reference, description, unit and value. Totals, identities and comparatives can be checked by code | – | – |
| **DOCX and prose twins** | Prohibited: "must not make any changes" to downloaded content **[checked]** | **[interpretation]** Well suited. Line-level data renders deterministically to DOCX tables, and one sentence per line keeps evidential equivalence. CC BY permits adaptation | – | – |
| **Licence and redistribution** | **[checked]** All rights reserved. Personal, non-commercial downloads only; no copying into other sites; no open licence stated ([terms](https://www.thameswater.co.uk/legal/terms-and-conditions)). The open-data portal states no licence ([listing](https://opennetzero.org/thames-water-utilities-limited)) | **[checked]** CC BY 4.0 on every APR row: attribution, adaptation and redistribution allowed | OGL on Ofwat's own reports (per search). Not verified for data | – |
| **Reproducibility** | Files change: some tables were "updated January 2024/2025". Labels inconsistent: the 2021-22 methodology entry links an xlsx of tables **[checked]** | Dated releases; freeze by hash on download | – | – |

**What the APR does not contain [interpretation]:**
- **Transaction-level records:** payments, contracts, purchase orders, an asset-by-asset register. The APR is
  aggregated regulatory reporting.
- **So, real data alone cannot carry these scenarios:** the payments-against-contract, split-procurement,
  renamed-supplier and duplicate-payment cases (X1–X3, X8, W4). Those remain a genuine gap, to be filled
  synthetically.

## 2. The three approaches

| | 1 Entirely synthetic (as proposed) | 2 Real records with controlled synthetic modifications | 3 Original real documents and records |
|---|---|---|---|
| **Realism** | Lowest; invented structure and vocabulary | **High** for the regulatory backbone: real line definitions, units, reconciliation structure, real-looking volatility | Highest |
| **Experimental control** | Full | **High:** inherited inconsistencies are catalogued first. Modifications are recorded, deterministic and attributable | Low: unknown anomalies; "no discrepancy" unprovable |
| **Ground truth** | Deterministic | **Deterministic** for identities, totals, comparatives and planted items. Inherited items carry an "inherited, unverified" flag | Hand-found; uncertain |
| **Cross-document investigation** | Designed in | Real: across years (comparatives), across tables (identities), against methodology prose. Synthetic: transaction-level documents anchored to real aggregates | Real, but limited to what was published |
| **Twins (DOCX and prose)** | Yes | **Yes, if openly licensed** | Not for Thames (no changes permitted); possible for CC BY sources |
| **Genuine vs planted** | Nothing genuine | Kept apart by a **fictional identity**, a modification log, and a rule that inherited inconsistencies are never reported as findings about the source | Everything genuine: findings concern a real company |
| **Licensing** | None | CC BY attribution, with changes indicated | Thames: blocked. Open sources: fine |
| **Build effort** | Highest (simulate everything) | Moderate: parse and render the real tables; generate the transaction layer | Low build; high annotation |

**Why approach 2 suits the scenarios [interpretation]:**
- **Within-document (W1–W3):** real totals and movements; planted or inherited errors.
- **Across documents and periods (X4–X7):** real comparatives, real identities between tables, methodology statements.
- **Transaction-level (X1–X3, X8, W4):** synthetic spend, contracts and assets reconciled to real totex lines, so
  they are coherent with the real backbone.
- **Negatives:** real tables whose identities hold, after the inherited-inconsistency sweep.

## 3. Rules for approach 2

1. **A fictional identity** for every modified record set: company, region, and people or site names where they
   occur. "Derived from Northumbrian Water APR tables, CC BY 4.0, modified" goes in the corpus README, not inside the
   investigated documents.
2. **Sweep before modifying:** run the deterministic consistency sweep on the *unmodified* source tables. Catalogue
   every inherited inconsistency as **inherited, unverified**. These are not findings about the source company, and
   they become documented ground truth.
3. **Every modification is logged:** line, old value, new value, cause. Planted items are distinguishable from
   inherited ones in the ground truth, never in the documents.
4. **Synthetic layers reconcile** to the real aggregates they sit beneath.
5. **Freeze:** source files, by hash and date, and the generator.

## 4. The evaluation principle (reviewers, 2026-12-18), applied to this corpus

**Corpus checks:** deterministic, with no model calls. Sweep, round trip, identities.

**Runtime estimates**, from recorded sessions [measured]:
- Qwen3.6: table lookups had a median of 25–34 s (repeat-001). Investigative text questions took 22–253 s, mean about
  105 s (eval-2026-11-29).
- Gemma 4: roughly 2–4 times as long.

| Evaluation | Shape | Estimate |
|---|---|---|
| Targeted, one research question | 6–10 scenarios × 1 library × Qwen3.6 | about 10–25 min |
| Intervention check | the targeted slice + about 6 representative controls, before and after | about 30–60 min |
| Baseline | about 30 scenarios × 2 libraries (T, P) + text comparator (13) × 2 models | Qwen3.6 about 2–3 h; Gemma 4 about 5–8 h. Run once, unattended |

**Recommendation:** design scenarios as reusable slices, tagged by research question, so targeted runs are subsets of
the baseline and need no new material.

## 5. Proposed next step (needs approval: it downloads files)

A deterministic probe of about 1–2 hours, with no YADA runs:
1. Download NWG's APR tables for 2022-23 to 2025-26: xlsx and CSV, a few MB, CC BY 4.0. The exact files and sizes
   would be listed for approval first.
2. Count tables and lines.
3. Test the cross-table identities and prior-year comparatives in code.
4. Catalogue any inherited inconsistencies.
5. Check whether other companies (for example South East Water, whose open-data licence is CC BY-compatible per
   search) give comparable open APR data.

**Output:** whether the backbone is as usable as it appears, before any corpus design is revised.

## Sources

- [Thames Water regulatory library](https://www.thameswater.co.uk/about-us/performance/regulatory-library)
- [Thames Water terms and conditions](https://www.thameswater.co.uk/legal/terms-and-conditions)
- [Thames Water, summary of amendments to the 2023-24 APR](https://www.thameswater.co.uk/media-library/yelcgvtp/amendment-summary-2023-24-apr.pdf)
- [Thames Water APR 2025-26](https://www.thameswater.co.uk/media-library/2upd1y40/apr-2025-26.pdf) (table index, via search)
- [Northumbrian Water Group open data](https://www.nwg.co.uk/open-data/)
- [Ofwat, annual performance report](https://www.ofwat.gov.uk/regulated-companies/company-obligations/annual-performance-report/) (refused automated access)
- [Open Net Zero, Thames Water listing](https://opennetzero.org/thames-water-utilities-limited)
- [South East Water open data licence](https://opendata.southeastwater.co.uk/licence/) (via search only)
