# Methods log: EFW 2026 extension

**Scope.** This run extends the Tanzania EFW audit analysis from the EFW 2025 edition (data 2014–2023) to the EFW 2026 edition (data 2014–2024). It is not a new study.

**Conventions.** Every parameter is in `config/config_efw2026.yaml`. Every script writes a log (`outputs/efw2026/logs/`).

**Run order.** Scripts `01`–`07` and `09`, in sequence. The run of 24 October 2026 passed every check.

## 1. Main decisions

- **Chapter 2 tables.** The scripts were first run on the 2025 edition and compared with reference tables, then on the 2026 edition.
- **Component 1C sensitivity.** The public share of investment is NBS definition (c): 2019–24 from the rebased 2019–25 edition, 2017–18 from the 2017–23 edition, and 2014–16 from IMF ICSD. The Box 2.1 series is reported alongside.
- **Comparators.** SADC ∪ EAC members.

The share file is `data/processed/1C/1C_reconciliation_efw2026.csv`. Its 2014–2023 rows are identical to the Box 2.1 file. Its 2024 NBS (c) value of 30.00% was checked against Table 23 of the 2019–25 publication: (17,600,311 + 1,887,044 + 2,041,273) / 71,772,679 = 29.995%.

## 2. Reused versus new

| Element | Source | Status | Change |
|---|---|---|---|
| Header and column parsing (`find_header_row`, `classify_index_columns`, `CODE_RE`) | `extract_efw_trends.py` (earlier run) | **Reused** (verbatim copy `lib_extract_efw_trends_efw2026.py`) | Sheet name passed from config. `detect_sheets` keys on "index", which would miss the 2026 sheet "EFW Ratings". |
| Area 1 decomposition, Δ/5 | Area 1 analysis (earlier run) | **Reused rule, generalised** | Extended to all areas, to subcomponents and to the Area 2 gender term. An explicit composition term is added so contributions always sum; the old script used Δ/5 even when a component was missing. Reproduces the old output (`04_area1_score_decomposition.csv`, 2015–23) to 1e-4. |
| Chapter 2 tables 2.1–2.15 | none existed | **New** (`ch2_build_efw2026.py`, `03_ch2_tables_efw2026.py`) | Gated against 2025-edition reference (section 3). |
| 1C formula (50 − share)/35 × 10 | `1C_reconciliation.md` / `build_1C_table.py` | **Reused** | Vmax, Vmin and clip moved to config. |
| Panel estimator `fe_cluster` (two-way FE, Frisch–Waugh, country-clustered SE, t(G−1)) | `03_estimate.py` (earlier run) | **Reused verbatim** (`lib_estimate_efw2026.py`) | None. |
| WDI fetch, `lag1`, `consecutive_pct_change`, `build_five_year` | `01_build_panel.py` (earlier run) | **Reused verbatim** (`lib_build_panel_efw2026.py`) | Module constants overridden from config: `YEAR_MAX` = 2025, `PERIODS` to 2020–24, output path. The function's hard-coded message "last period 2020-23 has 4 years" is now wrong and is noted in the log. |
| EFW panel load | `01_build_panel.py::load_efw` | **Rewritten** | The 2026 panel sheet renames its columns and has no World Bank Region column. Regions now come from the ratings sheet. |
| Scenario deltas | `04_scenarios.py` (earlier run; fixed values) | **Replaced by computation** | Reform → component mapping rebuilt from Appendix 4/6 and Table 3.4 (`config: scenarios.reforms`). Gated against Table 3.1 (section 3). |
| Spec A, Spec B, core p < 0.10, joint CI | `03_estimate.py`, `04_scenarios.py` | **Reused** | 2026 ratings, longer sample, 2024 baseline, two benchmarks, three extra outcomes. |

## 3. Validation gates (all on the 2025 edition or the previous run)

| Gate | Result | Where |
|---|---|---|
| Step 1 anchors | TZA 2024 = 6.26, rank 104 (2026 edition); TZA 2023 = 6.27, rank 102 (2025 edition). **PASS.** | `V1_anchor` |
| Step 1: areas and summary rebuilt from components, TZA | 2025 edition: 160/160 checks; 2026 edition: 176/176; maximum difference 0.005 (rounding of the published summary). **PASS.** | `V1_tza_reproduction` |
| Gender adjustment | Area 2 = unadjusted × **(1 + GDI)/2**, exact for every country-year in both editions (error 2e-15). √GDI was the initial assumption and was rejected by the data. | log 01 |
| Chapter 2 tables | 709 cells: 704 exact, 5 explained, 0 unexplained. **PASS.** The 5 are 2025-edition reference rounding conventions, each within 0.01: T2.4 continental average and gap for Area 1 average rounded country values; three T2.11 changes use unrounded differences, whereas T2.1/T2.2 use differences of rounded ratings. New tables use one rule: changes, gaps and contributions are differences of the displayed (2-dp) ratings, and averages are means of unrounded values. | `V3_gate_ch2` (not in the public copy) |
| Decomposition | Table 2.2 contributions and the previous Area 1 output reproduced. 2025-edition reference divides the change between rounded ratings (Area 4: −0.28/5 = −0.06; unrounded −0.0545). The new T2.2 follows the same display rule; exact values are in `D2.2_*`. **PASS.** | `V4_gate_decomp` |
| Box 2.1 | Spliced IMF/NBS(c) series on the 2025 edition gives: 1C 2023 = 5.46 (≈ 5.5); Area 1 6.99 → 6.62 (≈ 7.0 → 6.6); summary 6.42 → 6.42 (≈ 6.43 → 6.42). **PASS.** | `V6_box21_gate` |
| 1C formula | Reproduces every published 1C rating: 4,401 (2025 edition) and 4,562 (2026 edition) country-years. | `V6_1C_formula_all` |
| G1 estimator | Spec A rerun on the previous frozen panel reproduces the previous coefficients (max difference 2e-15). | `V7_gate1_coefs` |
| G2 scenario deltas | 14 of 15 Table 3.1 area deltas reproduced. **Exception:** Moderate Area 5 is 0.18 in 2025-edition reference but 0.22 under the documented rule (half of every mapped gap). The 2025-edition reference's 0.18 equals half the gap without 5Dii, yet 5Dii is in B18's full-closure effect (+0.04, Table 3.4). The documented rule is used here, so the 2025-edition reference's Moderate Area 5 effects were understated by about 0.04 points of Area 5. | `V7_gate2_table31` |
| G3 effects | All 25 Table 3.2 cells reproduced from the previous coefficients and 2025-edition reference deltas. | `V7_gate3_table32` |

**Reform mapping, inferred and confirmed by G2.**
- B1 → 1C; B5 → 2C; B6 → GDI to 1; B7 → 2B, 2F; B8 → 4Div; B10 → 2H; B12 → 3D (discrete 0/5/10); B14 → 4Bii; B15 → 4Bi.
- B16 → 4Di + 4Dii (Table 3.4: +0.10).
- B18 → 5Ci + 5Cii + 5Dii (+0.04).
- B20 → 5Civ; B21 → 5Aii.
- B22 → 5B subcomponents below the benchmark; conscription (5Bvi) excluded, which gives Table 3.4's +0.03.
- Low scenario = B5, B7, B14. This matches the Economic Impact Modelling Brief ("land certification, judicial modernisation and port and border facilitation").

## 4. What changed relative to the 2025-edition run, and why

1. **Data vintage.** The EFW 2026 edition revises 2014–2023 (`T_REV`, 2,757 flagged cells across 21 of 22 countries). For Tanzania:
   - **Area 2:** −0.05 to −0.09 in 2020–23, from revisions to 2A, 2B, 2E and 2G. 2023: 5.22 → 5.17.
   - **Area 4:** 2020: 6.01 → 5.77; 2021–23 +0.02 to +0.03 (4Ai trade tax revenue).
   - **Area 5:** about +0.04 in every year (5Ai, 5Di).
   - **Summary:** +0.01 in most years; 2020: 6.42 → 6.36.
   - **Ranks:** several move; 2014 Area 1 rank 50 → 48.
   - **1C inputs:** identical across editions.
2. **Window.** 2014–2024. The component tables now use 2014, 2016, 2018, 2020, 2022, 2023 and 2024 for every area, so the 2025-edition reference's 2015/2017/2019/2021 columns are dropped.
3. **Comparators.** The seven-country set (three EAC peers plus three continental benchmarks) is replaced by SADC ∪ EAC: 22 members, 21 rated in 2024.
   - South Sudan is never rated; Somalia is rated from 2019; Comoros from 2017.
   - Group averages are unweighted and exclude Tanzania. Their composition varies by year (log 05).
   - The old six appear only in `APPX_old6_crosswalk`.
4. **Decomposition** covers 2014–2024 and 2023–2024. Within-area contributions always sum exactly to the area change.
5. **1C sensitivity.** The splice replaces the Box 2.1 series from 2019 onward with the rebased NBS edition. Splice points are logged (2016|2017: 29.70 → 30.90; 2018|2019: 30.34 → 29.70). In 2023 the rebased share is 29.30, against 30.90 in the 2017–23 edition. Both series are in `S6_1C_sensitivity`. Ranks are not recomputed.
6. **Gap test.** This is new (Step 6b). It is reported under two leader rules:
   - **Literal:** the best-rated member. Somalia leads Areas 1 and 3 in the EAC although 1C and 3A are unrated for it.
   - **Complete coverage:** the best-rated member with every component of the area rated. This rule also drops Rwanda, Mauritius and Seychelles on Area 2, because 2D is unrated for them.
7. **Impact model.**
   - **Specification.** Unchanged, re-estimated with the 2026 ratings.
   - **Sample end.** The main specification still ends in 2021: WDI natural resource rents (a control) stop in 2021, so that is as far as WDI allows for the spec as written. The no-rents variant runs to 2025 and is shown as an extra Table 3.2 column.
   - **Coefficients (Spec A, growth).** Area 2: 2.27 (p = 0.002) → 1.71 (p = 0.025). Area 5: 0.94 → 0.96 (p = 0.097).
   - **Employment growth.** No area is significant at 10% any more, so core employment effects are "No reliable effect".
   - **Investment.** Area 5: 3.31 → 4.12.
   - **Baseline and benchmarks.** Baseline 2024. Benchmark (i) Kenya/Uganda/Rwanda average (`*_EAC3`, the 2025-edition reference method). Benchmark (ii) SADC ∪ EAC top-quartile mean per component (`*_TOPQ`).
   - **Extra outcomes.** Poverty headcount, children in employment and control of corruption. Coverage is in the log only: poverty N = 129; child employment N = 66 (data end 2015); control of corruption N = 743.
## 5. Headline results (EFW 2026 edition)

- **Summary rating:** 2024 = 6.26, 104th of 165. 2014–2024: −0.23. 2023–2024: −0.01.
- **Area contributions to the 2014–2024 change:** Area 1 −0.30, Area 2 −0.02, Area 3 +0.12, Area 4 −0.05, Area 5 +0.02. Largest component contribution: 1C −0.22.
- **Within SADC ∪ EAC (2024):**
  - Summary: 10th of 21.
  - Areas: Area 1 15th, Area 2 7th, Area 3 8th, Area 4 16th, Area 5 5th.
  - Tanzania outperforms 11 of the other 20 members on the summary rating.
- **1C sensitivity (NBS (c) spliced):** 1C 2024 = 5.71 (published 2.33). Area 1 6.99 → 6.47 (published 7.30 → 5.79). Summary 6.43 → 6.39 (published 6.49 → 6.26).
- **Scenarios, EAC3 benchmark, 2024 baseline:** summary 6.33 (Low), 6.72 (Moderate), 6.94 (High), against the 2025-edition reference's 6.35 / 6.76 / 7.01.
- **Core growth effects (EAC3):** 0.15 / 0.64 / 1.28 pp, against 0.20 / 0.74 / 1.57.

## 6. Notes

- **Rounding.** One rule is used throughout (section 3).
- **Not EFW outputs.** The WJP column of Table 2.9, and Table 3.5.
- **Table 3.3 values.** Money values convert the level effect at 2025 GDP of US$91.8bn.

## 7. Revision of 24 October 2026

Only the gap test was recomputed, by a separate script; then Step 7 was re-run.

**Gap test (`code/03_efw_analysis/06b_gap_test_component_efw2026.py`, log `06b_…`)**
- **Rule.** The two area-level leader rules are replaced by a component-level rule. For each candidate component, the leading peer is the best-rated SADC ∪ EAC member, excluding Tanzania, among members with that component rated in 2024. The driving component is the one contributing most to Tanzania's shortfall against those leaders. For Area 2, the gender factor (GDI) is also a candidate.
- **Exclusions, all logged.**
  - South Sudan: unrated in 2024.
  - Somalia: 1C, 3A and 5A unrated.
  - 2D unrated: Burundi, Comoros, Lesotho, Mauritius, Rwanda, Eswatini, Seychelles.
- **Results.**

| Area | Driver | Change | Leader | Area | Summary |
|---|---|---|---|---|---|
| 1 | 1C | 2.33 → 10.00 | Namibia | +1.53 | +0.31 |
| 2 | 2D | 5.83 → withheld | Namibia | withheld | withheld |
| 3 | 3D | 5.00 → 10.00 | Mauritius, tied with 8 others | +1.25 | +0.25 |
| 4 | 4B | 2.28 → 8.40 | Mauritius | +1.53 | +0.31 |
| 5 | 5B | 5.39 → 7.33 | Mauritius | +0.49 | +0.10 |

*Public copy: the Area 2 result is withheld because the final report does not print Namibia's 2D rating.*

- **Where things are.** `S6_gap_test` (replaced), `S6_gap_candidates` (new), and the gap-test rows of `S6_assumptions` (replaced). The previous variants are kept only in `validation_efw2026.xlsx` → `V6_gap_test_area_leader`.

**Step 7 additions**
- **WDI data.** `impact.use_cached_wdi: true`: Step 7 reuses the download from 24-10-2026 (`tables/wdi_raw_efw2026.csv`). All three gates, and all previously reported estimates, are unchanged.
- **Benchmarks side by side.** `T3.1_benchmarks` and `T3.2_benchmarks` show benchmark (i) (EAC3) next to benchmark (ii) (SADC ∪ EAC top-quartile mean per component). Full sheets are `T3.x_EAC3` and `T3.x_TOPQ`. Under (ii), the summary rating is 6.40 / 7.04 / 7.58 (Low / Moderate / High), against 6.33 / 6.72 / 6.94 under (i).
- **New table `T3.6_welfare`.** Poverty headcount, children in employment and WGI control of corruption, estimated with the same specification (Spec A, plus the no-rents extended sample). It gives coefficients, standard errors, coverage, and effects under both benchmarks. Coverage per outcome is in log 07.
  - Area 2 is significant for poverty: −8.95, p < 0.05.
  - Area 2 is significant for control of corruption: +0.17, p < 0.01.
  - Children in employment is not reliable: N = 66, 23 countries, data end 2015.

## 8. Figures v2 (25-10-2026)

No analysis was re-run. `code/03_efw_analysis/09_figures_v2_efw2026.py` redraws the figures from the existing output tables (`D2.2_areas`, `C5_averages_trend`) and from the EFW 2026 ratings, which it reads only for 2024 values and component coverage. The 18 v1 files are kept; there are 18 new `_efw2026_v2` files (PNG at 300 dpi, plus SVG).

**F2.2 contributions (2014–2024 and 2023–2024)**
- **Titles:** shown in full, wrapped rather than truncated.
- **Labels:** the axis has extra room on both sides, so negative labels no longer reach the area names. Any |value| < 0.005 is labelled "<0.01".
- **Palette:** same as F2.3/F2.5 — slot 1 blue for positive, slot 2 orange for negative.

**F2.3 ranked bars (all six)**
- An asterisk marks any member whose rating averages fewer components than the full set, i.e. a component of that area is unrated in 2024. For the summary chart, this applies to a component of any area.
- Each chart's note lists the actual cases:
  - **Somalia:** 1C (Area 1), 3A (Area 3), 5A (Area 5).
  - **2D unrated:** Burundi, Comoros, Eswatini, Lesotho, Mauritius, Rwanda and Seychelles. These are starred on the Area 2 and summary charts.
- Area 4 has no starred members.

**F2.5 summary trends**
- End labels are spaced at least 7% of the y-range apart (v1: 4.5%), with thin leader lines to each line end. This separates "Sub-Saharan Africa avg" from "SADC avg".
