# Size of Government: Area 1 analysis on the EFW 2025 edition
**Tanzania Economic Freedom Audit 2026**

This note records the earlier analysis on the 2025 edition. The published results use the 2026 edition.

**Source:** Fraser Institute EFW master dataset (`efotw-2025-master-index-data-for-researchers-iso.xlsx`), sheet "EFW Index 1970-2023"
**Method:** Direct extraction and decomposition of Tanzania's Area 1 (Size of Government) sub-component scores, 1970–2023, benchmarked against Sub-Saharan Africa and a peer-country set.

---

## 1. Headline Finding

Tanzania's Area 1 (Size of Government) score fell from **7.34/10 in 2015 (its post-2000 peak, ranked 48th of 165)** to **5.87/10 in 2023 (ranked 125th)** — a decline of 1.48 points and 77 rank positions in eight years.

**One sub-component explains 83% of that entire decline: 1C, Government enterprises and investment.**

| Component | 2015 | 2023 | Change | Contribution to Area 1 decline |
|---|---|---|---|---|
| **1C — Government investment** | 7.83 | **1.69** | **−6.14** | **−1.228 pts (83.1%)** |
| 1B — Transfers and subsidies | 8.07 | 7.43 | −0.64 | −0.128 pts (8.7%) |
| 1E — State ownership of assets | 7.24 | 6.90 | −0.34 | −0.068 pts (4.6%) |
| 1A — Government consumption | 7.58 | 7.31 | −0.27 | −0.054 pts (3.7%) |
| 1D — Top marginal tax rate | 6.00 | 6.00 | 0.00 | 0.0% |
| **Total Area 1 score** | **7.34** | **5.87** | **−1.48** | **100%** |

*(Area 1 is confirmed to be an unweighted average of the five sub-scores — the decomposition above reproduces the actual score change to four decimal places.)*

**What 1C is actually measuring:** the raw metric behind the 1C score is government's share of gross fixed capital formation (total investment in the economy). That raw figure shows the story in plain terms:

| Year | Govt. share of gross fixed capital formation | 1C score |
|---|---|---|
| 2015 | 22.6% | 7.83 |
| 2018 | 30.4% | 5.59 |
| 2020 | 39.3% | 3.05 |
| 2023 | **44.1%** | **1.69** |

Government's share of total investment in the economy nearly **doubled between 2015 and 2023**. This is the quantitative fingerprint of the infrastructure push already described qualitatively in the Working Group tool (SGR, Julius Nyerere Hydropower Project, and related public investment) — the Fraser data and the fiscal narrative now cross-validate each other precisely.

Tax policy (1D) contributed nothing to the decline — it has been flat. This confirms the literature review's earlier judgment that Tanzania's Area 1 gap is not a tax-rate story.

---

## 2. Historical Trend, 1970–2023

Full year-by-year series in `01_tanzania_area1_full_series.csv`. Key waypoints:

| Year | Area 1 score | Global rank | Note |
|---|---|---|---|
| 1970 | 4.08 | 96 | |
| 1995 | 7.48 | 32 | Post-liberalization high |
| 2000 | 7.11 | 50 | |
| **2015** | **7.34** | **48** | **Peak of the 2000–2023 window** |
| 2018 | 6.78 | 77 | Decline underway |
| 2020 | 6.33 | 96 | |
| 2022 | 5.95 | 125 | |
| 2023 | 5.87 | 125 | Latest available |

The score was broadly stable in the 6.9–7.3 range for the entire 2000–2017 period (consistent with the historical Audit's "6.5–7.5 through 2000–2014" characterization), then fell in nearly every year from 2018 onward.

---

## 3. Regional Benchmark: Tanzania vs. Sub-Saharan Africa and World

Full series in `03_tanzania_vs_ssa_world_benchmark.csv`. This produces a second, independent finding beyond the decomposition:

| Year | Tanzania | SSA average (n=43-44) | Tanzania − SSA |
|---|---|---|---|
| 2014 | 7.30 | 6.57 | **+0.73** |
| 2015 | 7.34 | 6.68 | **+0.66** |
| 2018 | 6.78 | 6.90 | −0.12 |
| 2020 | 6.33 | 6.87 | −0.54 |
| 2022 | 5.95 | 6.92 | −0.97 |
| 2023 | 5.87 | 6.95 | **−1.08** |

**Tanzania did not simply decline in absolute terms — it inverted its position relative to the region.** In 2014–2015 Tanzania was comfortably *outperforming* the SSA average (+0.7 points). By 2023 it was *underperforming* the SSA average by more than a full point. Crucially, the SSA regional average itself did not fall over this period — it held essentially flat (6.57 → 6.95, if anything slightly rising). This rules out "regional headwind" as an explanation: Tanzania's decline is country-specific, not a case of the whole region moving together.

---

## 4. Peer Snapshot, 2023

*Public copy: the table of Area 1 and component 1C ratings for ten other countries, and the comments on it, are withheld. This repository shows component ratings for Tanzania only, apart from report Tables 2.7–2.15. The ratings can be obtained from the Fraser Institute: https://www.fraserinstitute.org/economic-freedom/dataset.*

---

## 5. Limits

This analysis uses Fraser Institute data only. It does not explain the institutional cause of the change in component 1C. Box 2.1 of the final report compares the component with national accounts data.

---

## Files produced

Files of the original analysis; those with other countries' ratings are not distributed.

| File | Contents |
|---|---|
| `01_tanzania_area1_full_series.csv` | Tanzania Area 1 + all 5 sub-components, every year 1970–2023 |
| `02_peer_comparator_area1_2000_2023.csv` | Same fields for 11-country peer set, 2000–2023 |
| `03_tanzania_vs_ssa_world_benchmark.csv` | Tanzania vs. SSA average vs. world average, per year |
| `04_area1_score_decomposition.csv` | Sub-component contribution to score change, 3 periods |
| `05_peer_snapshot_2023.csv` | Latest-year head-to-head across peer set |
| `phase2_4_analysis.py` | Extraction/analysis script (fully reproducible from the source xlsx) |
