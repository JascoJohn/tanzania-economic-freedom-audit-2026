# What is not in this repository, and why

| Not included | Why | What is available instead |
|---|---|---|
| Raw third-party data: Fraser EFW 2025 and 2026 editions, World Bank WDI and WGI, IMF ICSD, and the NBS National Accounts | It belongs to its owners and is available on their terms | `data/fetch_raw_data.py` and `data/raw_checksums.csv` give the source, edition and SHA-256 of each file |
| Estimation panels and other files that hold raw third-party values | The same reason | Coefficients, standard errors, p-values and samples in `outputs/efw2026/tables/report_tables_efw2026.xlsx` |
| Literature corpus: laws, reports, indices and articles | Copyrighted or third-party documents | `docs/data_sources/corpus_citations.csv` (title, pages and SHA-256) and the theme tables in `outputs/literature/` |
| Consultation records and the extracts coded from them | Participants' words and identities are confidential | The Stakeholder Consultation Synthesis Report (https://doi.org/10.5281/zenodo.24441801) |
| Validation responses from institutions and the private sector | Confidential | Nothing; no analysis here uses them |
| Reference tables used to check the 2025-edition results | They are not published | The results of those checks, in `outputs/efw2026/tables/validation_efw2026.xlsx` |

## Fraser ratings: what is shown

Component ratings are shown for Tanzania. For other countries, the repository shows summary and area ratings, and the component values printed in Tables 2.7 to 2.15 of the final report. Other component values are withheld:

- **`validation_efw2026.xlsx`:** sheets `V2_vintage_all` and `V3_gate_ch2` are left out.
- **`report_tables_efw2026.xlsx`:** sheet `T_REV` covers Tanzania, plus the summary and area ratings and ranks of other countries.
- **Gap-test sheets** (`S6_gap_test`, `S6_gap_candidates`, `V6_gap_test_area_leader`): leader names are kept. A leader's 2024 value is kept only where the final report prints it. Where it is withheld, the figures from which it could be worked out are blank as well.
- **Logs 06 and 06b, the methods log and the Area 1 note:** the same values are marked as withheld.
- **`data/processed/1C/1C_peer_check.csv`:** Tanzania only.

Top-quartile benchmark values (`M7_scenario_components` and the `*_TOPQ` sheets) are kept. Each is the mean of at least five countries, so none is a single country's value.

> Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). Economic Freedom Dataset, published in Economic Freedom of the World: 2026 Annual Report. Fraser Institute.

Other citations are in `docs/data_sources/DATA_SOURCES.md`.
