# Economic impact model (EFW 2026 edition): method note

This note describes the model behind Chapter 3 of the Tanzania Economic Freedom Audit 2026 Report and the Economic Impact Modelling Brief. Code: `code/03_efw_analysis/07_impact_model_efw2026.py`, with `lib_estimate_efw2026.py` (estimator), `lib_build_panel_efw2026.py` (panel and World Bank download) and `lib_scenarios_efw2026.py`. Every parameter is in `config/config_efw2026.yaml`: section `impact` (outcomes, controls, samples, significance rule, phase-in, GDP) and section `scenarios` (reform-to-component mapping, benchmarks, scenario shares).

## 1. What the model does

It answers one question: if Tanzania's economic-freedom ratings moved by the amounts the proposed reforms imply, how large are the associated changes in growth, investment and other outcomes? It does this in three separate steps, so that each assumption can be inspected:

1. **Reform shocks.** Each reform action is mapped to the EFW components it would change. A scenario moves those components from Tanzania's 2024 value towards a benchmark. The index rules then turn the components into area ratings and the summary rating.
2. **Estimated relationships.** The association between each EFW area rating and each outcome is estimated on a panel of Sub-Saharan African countries.
3. **Translation.** The estimated coefficients are applied to the scenario changes in the area ratings. The steady-state effects are then phased in and converted into a GDP level, US dollars and jobs.

The estimates are associations within countries over time, not causal effects of a specific intervention.

## 2. Estimation

**Equation (specification A, annual).** For country *i* in year *t*:

y<sub>it</sub> = Σ<sub>k=1..5</sub> β<sub>k</sub> · Area<sub>k,i,t−1</sub> + γ₁ ln(GDP per capita)<sub>i,t−1</sub> + γ₂ population growth<sub>it</sub> + γ₃ natural-resource rents<sub>it</sub> + α<sub>i</sub> + τ<sub>t</sub> + ε<sub>it</sub>

- **Area ratings:** the five EFW area ratings from the Fraser **"EFW Panel Dataset"** sheet of the 2026 edition (the chain-linked series), lagged one year. Column names are mapped in `impact.panel_columns_2026`.
- **Fixed effects:** country (α<sub>i</sub>) and year (τ<sub>t</sub>), removed by the within transformation (Frisch–Waugh). Countries with a single observation are dropped.
- **Standard errors:** clustered by country, with the small-sample factor G/(G−1)·(N−1)/(N−K−1). Tests and confidence intervals use the t distribution with G−1 degrees of freedom (G = number of countries).
- **Estimator:** `lib_estimate_efw2026.fe_cluster`, reused unchanged from the earlier (EFW 2025-edition) run. It was cross-checked against `linearmodels.PanelOLS`.

**Variants.**

| Specification | Sample | Use |
|---|---|---|
| A | Annual, 2001–2021 | Main estimates. The sample ends in 2021 because WDI natural-resource rents (a control) end in 2021 |
| A_noRents | Annual, 2001–2025, without the rents control | Extended-sample column of Table 3.2 |
| B | Five-year averages: 2000–04, 2005–09, 2010–14, 2015–19, 2020–24 (at least 3 years per period) | Robustness column of Table 3.2 |

**Sample.** The 44 Sub-Saharan African countries rated in the EFW index, as far as the World Bank data allow. N and the number of countries per outcome and specification are in sheet `M7_coefficients` and in the log `outputs/efw2026/logs/07_impact_model_efw2026.log`.

**Outcomes (World Bank WDI, source 2; WGI, source 3).**

| Outcome | Code | Unit |
|---|---|---|
| GDP per capita growth | NY.GDP.PCAP.KD.ZG | % per year |
| Gross capital formation | NE.GDI.TOTL.ZS | % of GDP |
| Foreign direct investment, net inflows | BX.KLT.DINV.WD.GD.ZS | % of GDP |
| Exports of goods and services | NE.EXP.GNFS.ZS | % of GDP |
| Employment growth | derived: SL.EMP.TOTL.SP.ZS × (SP.POP.TOTL − SP.POP.0014.TO) | % per year |
| Poverty headcount at the international poverty line (as defined by the World Bank at download) | SI.POV.DDAY | % of population |
| Children in employment (7–14) | SL.TLF.0714.ZS | % of children |
| Control of corruption | GOV_WGI_CC.EST | WGI estimate |

Controls: NY.GDP.PCAP.KD (log, lagged), SP.POP.GROW and NY.GDP.TOTL.RT.ZS. The data are downloaded for 1999–2025 from the World Bank API (`https://api.worldbank.org/v2`). The published run used the download of 24 Oct 2026 (`impact.use_cached_wdi: true`). The World Bank revises its data, so a new download can move the coefficients slightly.

## 3. From coefficients to effects

For a scenario with area changes Δ<sub>k</sub>:

- **Core effect (reported):** Σ β<sub>k</sub> · Δ<sub>k</sub> over the areas whose coefficient has p < 0.10 (`impact.core_p`). The other areas count as zero. If none of the areas a scenario moves is significant, the result is "No reliable effect".
- **Full-model effect:** Σ β<sub>k</sub> · Δ<sub>k</sub> over all five areas, with a joint 95% interval from the clustered covariance matrix: ± t<sub>0.975, G−1</sub> · √(Δ′ V Δ).
- The effects are **steady-state annual** effects: the change in the outcome per year once the ratings have moved, not a forecast.

## 4. Scenarios and benchmarks

**Baseline.** Tanzania's component ratings in 2024 (`scenarios.baseline_year`), from the "EFW Ratings" sheet of the 2026 edition.

**Benchmarks** (both are reported):
- **(i) EAC3:** the average of Kenya, Uganda and Rwanda in 2024, per component (sheets `*_EAC3`).
- **(ii) TOPQ:** for each component, the mean of the top quartile of the rated members of SADC and the EAC, excluding Tanzania. The quartile is k = max(1, ⌈0.25 · n⌉) countries, where n is the number of rated members for that component (sheets `*_TOPQ`; `comparators.top_quartile_share`).

**Gap rule.** A reform moves a component only if Tanzania is below the benchmark: new = base + share × (benchmark − base). Components where Tanzania is at or above the benchmark do not move ("no gap").

| Scenario | Reforms | Share of the gap closed |
|---|---|---|
| Low | Reforms under way when the modelling was done: land certification (B5), judicial modernisation (B7), port and border facilitation (B14) | 0.5 |
| Moderate | Every mapped reform | 0.5 |
| High | Every mapped reform | 1.0 |

Special cases:
- **B12 (component 3D, foreign currency accounts)** can take only the values 0, 5 or 10. Any move snaps up to the next value, so 3D moves fully even under a half share.
- **B6 (women's economic rights)** moves the gender disparity adjustment (GDI) towards full legal parity (1.00), not towards a benchmark.

The reform-to-component mapping is `scenarios.reforms`. Components are rebuilt from subcomponents, areas from components (with the GDI adjustment for Area 2), and the summary from the areas, by the index's own aggregation rules (`aggregation`).

**Per-reform contributions (Table 3.4).** Each reform alone closes its full gap; the resulting area and summary changes are in sheet `M7_reform_area_deltas` (both benchmarks), and the core growth and investment effects are in `T3.4_*`. Reform-level figures allocate the estimated area-level associations to each reform's change in the index. They are not separately estimated effects of each intervention, and they are not additive across reforms.

## 5. Phase-in and conversion

- **Phase-in** (`impact.phase_in`, horizon 2030): 0 in 2026, 0.5 in 2027, 1 from 2028. The yearly factors 2026–2030 are therefore 0, 0.5, 1, 1, 1.
- **GDP level by 2030:** ∏<sub>t</sub> (1 + g · f<sub>t</sub> / 100) − 1, with g the core steady-state growth effect and f<sub>t</sub> the factor of year t.
- **US dollars:** the level change × GDP 2025 (US$ 91.8 bn, `impact.gdp_2025_usd_bn`), at 2025 prices and on the 2025 level, with no baseline growth path.
- **Investment per year at full effect:** (core investment effect in % of GDP / 100) × 91.8.
- **Jobs:** the employment-growth path applied to 23.5 m employed (`impact.employment_m`). In this run no area is significant for employment growth, so the result is "No reliable effect".

## 6. Checks (gates) in the authors' run

Before the 2026 estimates, step 07 checks itself against the previous (EFW 2025-edition) run:

| Gate | Check | Needs |
|---|---|---|
| G1 | Specification A on the previous run's frozen panel reproduces the previous coefficients (max difference 1e-8) | the frozen 2025-edition panel (raw Fraser and World Bank values; not distributed) |
| G2 | The scenario rule on the 2025 edition (2023 baseline, EAC3) reproduces the scenario table of the 2025-edition results | the 2025 edition; one documented discrepancy (Moderate, Area 5) |
| G3 | The previous coefficients and scenario changes reproduce the effects table of the 2025-edition results | the 2025-edition reference file (not distributed) |

The results are sheets `V7_gate1_coefs`, `V7_gate2_table31` and `V7_gate3_table32` of `outputs/efw2026/tables/validation_efw2026.xlsx`. `run_all.py --public` skips the three gates, so that the model can be re-run from public inputs (see the README).

## 7. Outputs

| Sheet (`outputs/efw2026/tables/report_tables_efw2026.xlsx`) | Contents |
|---|---|
| `M7_coefficients` | Coefficients, standard errors, p-values, intervals, N, countries and sample, for specifications A, A_noRents and B |
| `M7_scenario_components` | Component baselines, benchmark values and scenario values |
| `M7_reform_area_deltas` | Per-reform area and summary changes (full gap, both benchmarks) |
| `T3.1_*` | Scenario changes in the area and summary ratings |
| `T3.2_*` | Steady-state effects by scenario (core, full model with interval, five-year, extended sample) |
| `T3.3_*` | Cumulative effects by 2030 |
| `T3.4_*` | Per-reform contributions |
| `T3.6_welfare` | Poverty, children in employment and control of corruption |
| `T3.1_benchmarks`, `T3.2_benchmarks` | Benchmarks (i) and (ii) side by side |

## 8. Limitations

- **Associations, not causal effects.** Two-way fixed effects remove stable country differences and common shocks, but not every source of reverse causality or omitted variables.
- **Sample end.** The main specification ends in 2021 because of the rents control; the extended sample without it is shown separately.
- **Data revisions.** World Bank series are revised; the published results use the download of 24 Oct 2026.
- **Coverage.** Employment growth has no area significant at 10%. Children in employment has little data (66 observations, data to 2015) and is not reliable.
- **Allocation to reforms.** Reform-level figures allocate area-level associations; they are not estimates of each intervention.
- **Top-quartile benchmark.** Where few SADC and EAC members are rated on a component, the top quartile can be a single country. In this run it never is: each of the 22 components the reforms move has 18–20 rated members in 2024, so each top quartile is 5 countries.
- **No dynamic-panel (GMM) check** was run on the 2026-edition estimates.
- **Scope.** The effects assume that the reforms change the measured ratings by the stated amounts; implementation lags beyond the phase-in are not modelled.

Sources of this note: the step 07 code and docstring, `config/config_efw2026.yaml`, `docs/methodology/methods_log_efw2026.md` (decision 7 and the Step 7 additions), and the Economic Impact Modelling Brief (§3 and Annex A).
