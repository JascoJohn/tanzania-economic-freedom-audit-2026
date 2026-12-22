# Tanzania Economic Freedom Audit 2026

Code, documentation, aggregate results and an interactive dashboard for the **Tanzania Economic Freedom Audit 2026**, commissioned by Liberty Sparks. The audit measures Tanzania's economic freedom with the Fraser Institute's *Economic Freedom of the World* (EFW) index, 2026 edition (data to 2024). It combines the index with a literature review, stakeholder consultations, and ministerial and private-sector validation.

- **Headline:** Tanzania's EFW summary rating is **6.26** in 2024, ranked **104th of 165**.
- **Repository:** https://github.com/JascoJohn/tanzania-economic-freedom-audit-2026
- **Dashboard:** https://tanzania-economic-freedom-audit-2026.streamlit.app/
- **DOI (this code):** [10.5281/zenodo.24442024](https://doi.org/10.5281/zenodo.24442024). The other records are listed under *Citation* below.

## Contents

| Path | What it is |
|---|---|
| `app/` | Interactive dashboard (Streamlit), built from aggregate data only. Run: `pip install -r app/requirements.txt`, then `streamlit run app/app.py` |
| `reports/` | Published reports (CC BY-NC-ND 4.0): the Economic Impact Modelling Brief (`Economic_Impact_Modelling_Brief_2026.pdf`) |
| `app/data/` | The tidy data behind each dashboard page. Each file starts with a `# Source:` line, and `app/data/SOURCES.csv` lists them all. `app/data/report_extracts/` holds tables taken from the final report |
| `code/` | The analysis code: EFW 2026 extension steps 01–09, Component 1C reconciliation, literature pipelines |
| `config/` | Central configuration: every parameter, with package-relative paths |
| `outputs/` | Aggregate outputs of the authoritative run (24–25 Oct 2026): report tables, validation, figures, logs, literature theme tables |
| `data/` | No raw third-party data. `data/raw_checksums.csv` and `data/fetch_raw_data.py` record where to obtain each input, its edition and its SHA-256. `data/processed/1C/` holds the Component 1C reconciliation tables (published NBS, IMF and WDI figures) |
| `docs/` | Methodology (including the impact-model method note `docs/methodology/impact_model_efw2026.md`), data sources, data dictionary, report traceability register, analytical release record |
| `tools/build_app_data.py` | Rebuilds `app/data/` from `outputs/` and the final report |
| `REPRO_CHECK.md` | How the published results were checked and reproduced |
| `requirements.txt`, `app/requirements.txt` | Two environments: `requirements.txt` for the analysis (`run_all.py`); `app/requirements.txt` for the dashboard (used by Streamlit Community Cloud) |
| `EXCLUDED.md` | What is not in this repository, and why |
| `MANIFEST.csv` | SHA-256 of every file |

## Reproducing the analysis

The analysis needs the Fraser EFW and World Bank data, which this repository does not redistribute. Some of the authors' checks also need files that cannot be published (reference tables from the 2025 edition, an estimation panel with raw values and the literature corpus). The repository therefore offers a **public mode** that runs everything a public user can obtain the inputs for, and says what it skips.

### What you can re-run

1. **Environment.** Python 3.14, then `pip install -r requirements.txt` (the analysis environment; the dashboard has its own, `app/requirements.txt`).
2. **Fraser EFW data.** Download the researcher master files of the 2026 and 2025 editions from the Fraser Institute (https://www.fraserinstitute.org/economic-freedom/dataset) and save them as
   - `data/raw/fraser_efw/efotw-2026-master-index-data-for-researchers-iso.xlsx` (2026 edition, data to 2024), and
   - `data/raw/fraser_efw/efotw-2025-master-index-data-for-researchers-iso.xlsx` (2025 edition, data to 2023).

   `python data/fetch_raw_data.py --instructions` lists them, and `--verify` checks your copies against the SHA-256 of the editions used.
3. **Run** `python run_all.py --public`. It needs an internet connection: the economic impact model (step 07) downloads the World Bank WDI and WGI series from the World Bank API (`https://api.worldbank.org/v2`) for the 44 Sub-Saharan African countries.
   - **Runs:** the EFW 2026 extension steps 01–07 and 09 (data checks, vintage comparison, Chapter 2 tables and decomposition, comparators, Component 1C sensitivity, gap test, impact model, figures) and the report figure and appendix builders. Output goes to `build/`.
   - **Skips, and prints why:** the impact-model gates G1–G3 and the Chapter 2 checks against the 2025-edition reference file (both need unpublished files); the Component 1C table build (it reads raw NBS extracts; the built table is in `data/processed/1C/`); and the literature pipelines.
4. **Compare.** `build/compare_summary.md` compares your run with `outputs/`. The Chapter 2 tables and figures should match. The impact-model coefficients can differ slightly, because the World Bank revises its data: the published results used the download of 24 Oct 2026.

### What you can inspect but not re-run

- The authors' gate results: `outputs/efw2026/tables/validation_efw2026.xlsx` (sheets `V4_gate_decomp`, `V6_box21_gate`, `V7_gate1_coefs`, `V7_gate2_table31`, `V7_gate3_table32`).
- The Component 1C reconciliation: `data/processed/1C/`.
- The literature theme tables: `outputs/literature/`.

`REPRO_CHECK.md` documents the authors' full run (with every gate) and its known differences.

### The economic impact model (Chapter 3; Economic Impact Modelling Brief)

Method: `docs/methodology/impact_model_efw2026.md`. Code: `code/03_efw_analysis/07_impact_model_efw2026.py` with `lib_estimate_efw2026.py`, `lib_build_panel_efw2026.py` and `lib_scenarios_efw2026.py`. Every parameter is in `config/config_efw2026.yaml` (sections `impact` and `scenarios`). Results, in `outputs/efw2026/tables/report_tables_efw2026.xlsx`:

| Sheet | Contents |
|---|---|
| `M7_coefficients` | Coefficients, standard errors, p-values and samples (brief Tables 3.1 and A.1) |
| `M7_scenario_components` | Component baselines, benchmark targets and scenario values |
| `M7_reform_area_deltas` | Per-reform change in each area rating and the summary rating (brief Table A.2) |
| `T3.1_*` … `T3.4_*` | Report Tables 3.1–3.4 (brief Tables 2.1, 4.1–4.4) |
| `T3.6_welfare` | Report Table 3.6 (brief Table 4.5) |

`*_EAC3` is benchmark (i), the Kenya/Uganda/Rwanda average; `*_TOPQ` is benchmark (ii), the SADC and EAC top-quartile average. The run log, with coverage by outcome, is `outputs/efw2026/logs/07_impact_model_efw2026.log`.

## Third-party data

Raw third-party data is not redistributed. It is available only from its owners, on their terms, and results are reported as aggregates only. Country ratings shown here are summary and area ratings for the SADC and EAC members as published in the report. Component ratings are shown for Tanzania only, apart from report Tables 2.7–2.15, which are reproduced as printed.

> Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). Economic Freedom Dataset, published in Economic Freedom of the World: 2026 Annual Report. Fraser Institute.

Other sources and citations: `docs/data_sources/DATA_SOURCES.md`.

## Licensing

- Reports, and figures and tables copied from them (here: reports/, outputs/efw2026/figures/ and app/data/report_extracts/): © 2026 Liberty Sparks, CC BY-NC-ND 4.0. Permission for other uses should be sought from Liberty Sparks.
- Code, including app/, tools/ and config/: © 2026 Rosemary Mnongya, Jasco John, Samwel Sanga Alananga and Mboni Kibelloh, MIT licence.
- The authors' own derived data: © 2026 Rosemary Mnongya, Jasco John, Samwel Sanga Alananga and Mboni Kibelloh, CC BY 4.0.
- Fraser Institute ratings: credited to the Fraser Institute and not covered by these licences. Obtain them from https://www.fraserinstitute.org/economic-freedom/dataset.
- Other third-party data: under the terms of its source.

Licence files: [LICENSE](LICENSE) (MIT, code) and [LICENSE-DATA](LICENSE-DATA) (CC BY 4.0, the authors' own derived data and the documentation in `docs/`).

## Authors and acknowledgements

**Authors** (all Ardhi University):
1. Rosemary Mnongya (ORCID [0000-0001-6097-6249](https://orcid.org/0000-0001-6097-6249))
2. Jasco John (ORCID [0009-0007-3630-7943](https://orcid.org/0009-0007-3630-7943))
3. Samwel Sanga Alananga (ORCID [0000-0002-3995-6486](https://orcid.org/0000-0002-3995-6486))
4. Mboni Kibelloh (ORCID [0000-0001-8896-3466](https://orcid.org/0000-0001-8896-3466))

**Contributors** (researchers): Amos Kasumba and Tyson Simple Mbedule.

**Acknowledgements.** Amos Kasumba (review; stakeholder consultation support, Legal System and Property Rights) and Tyson Simple Mbedule (literature review and extraction, Regulation and Business Environment; inception report).

## Citation

**Preferred citation (the report):**

> Mnongya, R., John, J., Alananga, S. S., & Kibelloh, M. (2026). *Tanzania Economic Freedom Audit 2026 Report (2025 Reporting Year)*. Liberty Sparks. https://doi.org/10.5281/zenodo.24439592

**This code and dashboard:**

> Mnongya, R., John, J., Alananga, S. S., & Kibelloh, M. (2026). *Tanzania Economic Freedom Audit 2026: Analysis Code and Dashboard* (Version 1.0.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.24442024

**The aggregate data:**

> Mnongya, R., John, J., Alananga, S. S., & Kibelloh, M. (2026). *Tanzania Economic Freedom Audit 2026: Aggregate Data and Results* (Version 1.0.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24442148

Machine-readable metadata: [CITATION.cff](CITATION.cff) and [.zenodo.json](.zenodo.json).

**All records of the audit (Zenodo):**

| Record | DOI |
|---|---|
| Tanzania Economic Freedom Audit 2026 Report (2025 Reporting Year) | [10.5281/zenodo.24439592](https://doi.org/10.5281/zenodo.24439592) |
| Economic Impact Modelling Brief | [10.5281/zenodo.24441081](https://doi.org/10.5281/zenodo.24441081) |
| Master Literature Review | [10.5281/zenodo.24441499](https://doi.org/10.5281/zenodo.24441499) |
| Stakeholder Consultation Synthesis Report | [10.5281/zenodo.24441801](https://doi.org/10.5281/zenodo.24441801) |
| Tanzania Economic Freedom Audit 2026: Policy Paper (2025 Reporting Year) | [10.5281/zenodo.24441818](https://doi.org/10.5281/zenodo.24441818) |
| Tanzania Economic Freedom Audit 2026: Analysis Code and Dashboard | [10.5281/zenodo.24442024](https://doi.org/10.5281/zenodo.24442024) |
| Tanzania Economic Freedom Audit 2026: Aggregate Data and Results | [10.5281/zenodo.24442148](https://doi.org/10.5281/zenodo.24442148) |

## Status

Version 1.0.0. The dashboard's report extracts come from the final report (corrected version of 22 December 2026), via `tools/build_app_data.py`. The Economic Impact Modelling Brief is in `reports/`; the other documents are available from their Zenodo records, listed above.
