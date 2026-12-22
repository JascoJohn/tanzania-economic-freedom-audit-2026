# Analytical release record

| Item | Value |
|---|---|
| Run dates | 24–25 October 2026 (step logs in `outputs/efw2026/logs/`) |
| Data | Fraser EFW **2026 edition**, data to 2024. Tanzania 2024 summary **6.26**, rank **104** of 165 (`validation.tza_published`) |
| Earlier results | EFW 2025 edition (data to 2023: Tanzania 6.27, rank 102). Used only to check the code and to show revisions (`data/intermediate/prior_run_efw2025/`) |
| Checks of the run | Chapter 2 tables: 709 cells, 704 exact, 5 explained by rounding. Decomposition: passed. Box 2.1: passed. Impact model: G1 coefficients reproduced; G2 14 of 15 area changes reproduced and 1 explained; G3 Table 3.2 reproduced. Details in `docs/methodology/methods_log_efw2026.md` |
| Configuration | `config/config_efw2026.yaml` |
| Outputs | `outputs/efw2026/` |
| Report traceability | `docs/reproducibility/report_traceability_register.csv` |
