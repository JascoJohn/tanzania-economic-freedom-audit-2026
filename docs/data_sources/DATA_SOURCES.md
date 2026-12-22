# Data sources

**Raw third-party data is not redistributed.** It is available only from its owners, on their terms, and results are reported as aggregates only.

For every file under `data/raw/`, `data/raw_checksums.csv` records:
- the owner;
- the edition;
- the source;
- the terms;
- the citation;
- the SHA-256 of the copy used.

`python data/fetch_raw_data.py --verify` checks local copies against these checksums offline. `--instructions` prints where to obtain each file. None of these files is in this repository.

## Required citations

- **Fraser Institute (EFW 2026 edition):** Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). *Economic Freedom Dataset*, published in *Economic Freedom of the World: 2026 Annual Report*. Fraser Institute. The Fraser Institute reserves all rights. The 2025-edition files are cited in the same form with the 2025 Annual Report.
- **World Bank:** World Bank (2026). *World Development Indicators*; *Worldwide Governance Indicators*. CC BY 4.0. They are downloaded by the code, not redistributed here.
- **IMF:** International Monetary Fund (2025). *Investment and Capital Stock Dataset (ICSD)*, IMF.FAD/ICSD 1.0.0.
- **NBS:** National Bureau of Statistics (Tanzania). *National Accounts Statistics of Mainland Tanzania*: editions 2017–2023 (Nov 2024), 2018–2024 and 2019–2025 (rebased).

## Files

| Folder / file | Source | Version / date | Used by | In this repository |
|---|---|---|---|---|
| `data/raw/fraser_efw/efotw-2026-master-index-data-for-researchers-iso.xlsx` | Fraser Institute, EFW researcher master file. Sheets "EFW Ratings" (header row 4) and "EFW Panel Dataset" | 2026 edition, data to 2024 | Steps 01–09, report builders | No |
| `data/raw/fraser_efw/efotw-2025-master-index-data-for-researchers-iso.xlsx` | Fraser Institute, EFW 2025. Sheet "EFW Index 1970-2023" | 2025 edition, data to 2023 | Steps 01–04 and 07 (check G2) | No |
| `data/raw/fraser_efw/annual_csv_2025_edition/economicdata*.csv` | Fraser EFW web downloads, 2013–2023 (2023 also Tanzania only) | 2025 edition | Pillar 02 `efw_benchmark.py` | No |
| `data/raw/wdi/wdi_raw_efw2026.csv` (+ `_meta.json`) | World Bank WDI and WGI API (config `impact.wdi`, `impact.wgi`) | Downloaded 24 Oct 2026. Reused so reruns match | Step 07 | No (download it with the code) |
| `data/raw/nbs_1c/NBS_National_Accounts_Mainland_*.pdf` | NBS, *National Accounts Statistics of Mainland Tanzania*: 2017–2023 (Nov 2024), 2018–2024, 2019–2025 rebased | As published | Component 1C | No |
| `data/raw/nbs_1c/icsd_raw.xml`, `icsd_extract.csv` | IMF ICSD (IMF.FAD/ICSD 1.0.0, published 1 Jul 2025) | As downloaded | Component 1C | No |
| `data/raw/nbs_1c/wdi_*.json` | World Bank WDI API, gross fixed capital formation | Downloaded 4 Oct 2026 (lastupdated 13 Jul 2026) | Component 1C | No |
| `data/raw/nbs_1c/efw_1C_extract.csv`, `nbs_vintages.json` | Extracts made by the authors: EFW 2025 1C rating and data column; NBS vintage values transcribed from the PDFs | 2025 edition; NBS editions above | Component 1C | No |
| `data/intermediate/prior_run_efw2025/` | Results of the earlier analysis on the EFW 2025 edition | Frozen | Step 07 gates G1/G3 and Spec A rerun; step 04 Area 1 gate | Model results and decomposition: yes. `ssa_efw_wdi_panel.csv` holds raw EFW and WDI values: no |
| `data/processed/1C/` | Component 1C reconciliation tables, built from **published** NBS, IMF and WDI figures (table sources below) | 4 and 24 Oct 2026 | Step 06 | Yes |

## Component 1C reconciliation: NBS sources (published)

| Series in `1C_reconciliation*.csv` | NBS edition | Table |
|---|---|---|
| `nbs2017_23_*` (2017–2023; Box 2.1 series) | *National Accounts Statistics of Mainland Tanzania 2017–2023* (Nov 2024) | Table 23: Gross Capital Formation at Current Prices by Public and Private Sectors, TZS million (values transcribed in `build_1C_table.py`) |
| `nbs2018_24_*` | *National Accounts Statistics of Mainland Tanzania 2018–2024* | Table "GCF by Public and Private Sectors" (`nbs_vintages.json`) |
| `nbs2019_25_rebased_*`, including the 2024–2025 rows of `1C_reconciliation_efw2026.csv` | *National Accounts Statistics of Mainland Tanzania 2019–2025* (rebased) | **Table 23**: Gross Capital Formation at Current Prices by Public and Private Sectors, p. 45. 2025 is provisional |

**Not distributed:** the literature corpus (citations in `corpus_citations.csv`) and the consultation records. See `EXCLUDED.md`.
