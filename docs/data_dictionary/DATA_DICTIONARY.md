# Data dictionary (key files)

Codes follow the Fraser EFW index:
- `SUMMARY`: summary rating.
- `AREA1`–`AREA5`: areas.
  - 1 = Size of Government;
  - 2 = Legal System and Property Rights;
  - 3 = Sound Money;
  - 4 = Freedom to Trade Internationally;
  - 5 = Regulation.
- Components (`1A`…`5D`) and subcomponents (`1Ai`…).
- `AREA2_UNADJ`: Area 2 before the gender adjustment, `AREA2 = AREA2_UNADJ × (1 + GDI) / 2`.
- `_L1`: one-year lag. `_idx`: rating from the index sheet, as opposed to the panel sheet.
- Ratings are on a 0–10 scale. Ranks are global.

## Inputs

| File | Columns |
|---|---|
| `data/raw/wdi/wdi_raw_efw2026.csv` | `iso3`, `year`, `indicator` (WDI/WGI code), `value`, `variable` (name used in the model, config `impact.wdi`/`impact.wgi`). Long format, 15,444 rows |
| `data/raw/nbs_1c/efw_1C_extract.csv` | `iso`, `year`, `efw_1C_data_govt_inv_share_pct` (government investment as % of total investment, EFW raw input), `efw_1C_rating` |
| `data/raw/nbs_1c/icsd_extract.csv` | IMF ICSD investment in local currency: general government (`P51G_S13_V_XDC_gg_inv`), private, PPP; derived shares (%); shares of GDP |
| `data/intermediate/prior_run_efw2025/results/all_results.csv` | `reg_id`, `spec`, `outcome`, `regressors`, `variable`, `coef`, `se`, `t`, `p`, `ci_lo`, `ci_hi`. Every coefficient of the EFW 2025-edition run |
| `…/results/regression_meta.csv` | Per regression: `N`, `countries`, `n_time`, `time_min`, `time_max`, `within_r2`, `df_t`, `time_unit`, `sample`, `countries_list` |
| `…/results/vcov_areas.csv` | `reg_id`, `var1`, `var2`, `cov`. Clustered covariance of the area coefficients |
| `…/ssa_efw_wdi_panel.csv` | Annual SSA panel of the 2025-edition run: outcomes, EFW ratings, lags, controls. Columns described in `prior_panel_variable_dictionary.csv` |
| `…/04_area1_score_decomposition.csv` | `period`, `from_year`, `to_year`, `component`, `value_start`, `value_end`, `delta`, `contribution_to_area1_change`, `pct_of_total_area1_change` |

## Component 1C (`data/processed/1C/`)

`1C_reconciliation*.csv`, one row per year:
- `efw_1C_raw_share_pct`, `efw_1C_rating`, `efw_rating_recomputed`: the formula `(50 − share)/(50 − 15) × 10`, clipped to [0, 10].
- NBS public share of gross fixed capital formation for each vintage (`nbs2017_23_`, `nbs2018_24_`, `nbs2019_25_rebased_`) and definition:
  - `a` = central government;
  - `b` = central government + parastatals;
  - `c` = all public, which includes institutions.
- WDI-implied and IMF ICSD shares.

`1C_peer_check.csv` compares the EFW raw share, IMF ICSD and the WDI-implied share for peer countries.

## Outputs (`outputs/efw2026/tables/`)

| File | Content |
|---|---|
| `report_tables_efw2026.xlsx` | One sheet per report table. Row 1 holds the note or title. See `docs/reproducibility/report_traceability_register.csv` |
| `validation_efw2026.xlsx` | Gate sheets: `V1_*` load/validate, `V2_*` vintage, `V4_gate_decomp`, `V6_*`, `V7_gate1–3` |
| `panel_ssa_efw2026.csv` / `panel_ssa_5yr_efw2026.csv` | Annual and five-year SSA panels of step 07 (EFW 2026 edition + WDI) |
| `wdi_raw_efw2026.csv` | Same as the cached input |
