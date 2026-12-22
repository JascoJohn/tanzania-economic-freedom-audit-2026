# Reproducibility check

This record summarises how the published results were checked. Environment: Windows 11, Python 3.14.1, packages in `requirements.txt` (full pins in `requirements-lock.txt`). Tolerance: 0.01 (`validation.tolerance` in the configuration). A run writes its detailed results to `build/compare_report.csv` and `build/compare_summary.md`.

## 1. The authors' full run

The full run uses files that are not published: raw third-party data and a set of reference tables from the 2025 edition.

| Check | Result |
|---|---|
| Chapter 2 tables rebuilt on the 2025 edition, against the reference tables | 709 cells: 704 exact, 5 explained by rounding, 0 unexplained |
| Decomposition (Table 2.2) and Area 1 components | Passed |
| Box 2.1 series | Passed |
| G1: earlier impact-model coefficients reproduced | Largest difference 1.8e-13 |
| G2: scenario changes on the 2025 edition | 14 of 15 reproduced, 1 explained (see the methods log) |
| G3: effects table on the 2025 edition | 25 of 25 cells reproduced |
| All table sheets and figures against the published outputs | Tables match within tolerance; 38 of 38 figures pixel-identical |
| Component 1C tables | Exact match |

## 2. The public run

`python run_all.py --public`, from a clean copy, with the original World Bank download of 24 October 2026:

- every step succeeds, and all 38 figures are pixel-identical;
- the Chapter 2 tables and the impact-model results match within tolerance;
- the sheets that differ are those built from inputs that are not published (`T2.5`, `T_REV`, `APPX_old6_crosswalk`, `V4_gate_decomp`, `V7_gate1_coefs`, `V7_gate2_table31`, `V7_gate3_table32`);
- withheld sheets and columns are marked WITHHELD (`EXCLUDED.md`).

**With a new World Bank download, results move slightly,** because the World Bank revises its data. On 22 December 2026 the high-scenario growth effect was 1.31 percentage points a year instead of 1.28, and the gain in GDP by 2030 was 4.7% instead of 4.6%. The scenario ratings did not change.

## 3. Notes

- **Rounding.** Changes are differences of the ratings as displayed. For example, component 1E changed by −1.03 between 2014 and 2024 (Table 2.6).
- **`1C_reconciliation_efw2026.csv`** is not built by a script. Its 2024 and 2025 rows were transcribed from NBS Table 23, as described in `docs/methodology/1C_reconciliation_efw2026_provenance.md`.
- **`theme_document_matrix_CLEANED.csv`** (literature, Legal System) was cleaned by hand.
- **World Bank data.** When a cached download is present in `data/raw/wdi/`, the run reuses it (`impact.use_cached_wdi: true`).

## 4. Known limitations

1. The literature pipelines need a corpus that cannot be redistributed. `docs/data_sources/corpus_citations.csv` lists it.
2. The National Bureau of Statistics has not verified the Component 1C data as assembled here. Results that use them are illustrative.
3. The 2026-edition estimates have no system-GMM robustness check.
4. The package versions used on 24–25 October 2026 were not recorded. The later runs used those in `requirements.txt`.
