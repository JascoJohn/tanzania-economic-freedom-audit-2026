# 1C_reconciliation_efw2026.csv: provenance of added rows

Base file: 1C_reconciliation.csv (rows 2014–2023 unchanged).

Rows added: 2024 and 2025.

## NBS shares (columns nbs2019_25_rebased_a / b / c)
Source: NBS, National Accounts Statistics of Mainland Tanzania 2019–2025, Table 23
(Gross Capital Formation at Current Prices by Public and Private Sectors, p. 45).
- a = Central Government / GFCF
- b = (Central Government + Parastatals) / GFCF
- c = (Central Government + Parastatals + Institutions) / GFCF  <- definition used in Box 2.1

Check: the same formulas applied to Table 23 reproduce the existing 2019–2023
rebased values in the base file exactly (to 2 d.p.).

| Year | a | b | c |
|---|---|---|---|
| 2024 | 24.52 | 27.15 | 30.00 |
| 2025 (provisional) | 24.92 | 27.52 | 30.36 |

2025 is marked provisional ("p") by NBS.

## EFW index input (2024 row only)
Source: EFW 2026 edition, "EFW Ratings" sheet, TZA 2024.
- 1C rating 2.33
- raw government share 41.86%

The 2026 edition's 1C inputs for 2014–2023 are identical to the base file.

## WDI and IMF columns
Not updated (no new source supplied).
