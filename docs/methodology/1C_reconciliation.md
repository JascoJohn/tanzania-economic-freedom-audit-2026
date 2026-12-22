# EFW component 1C (Government investment): Tanzania reconciliation

Note of 4 October 2026, on the EFW 2025 edition. The tables are in `data/processed/1C/`; `code/05_data_reconciliation/build_1C_table.py` builds them. No series has been imputed or adjusted. Each column is either a published value or a ratio of two published values from the same source and vintage.

## 1. EFW source, definition and formula (verbatim)

From *Economic Freedom of the World 2025 Annual Report*, Appendix "Economic Notes and Data Sources", Area 1, component C (p. 80).:

> **C. Government investment**
> Data on government investment as a share of total investment are used to construct the 0-to-10 ratings. Countries with more government investment as a share of total investment receive lower ratings. The rating for this component is equal to: (Vmax − Vi) / (Vmax − Vmin) × 10. The Vi is the country's ratio of government investment to total investment, while the Vmax and Vmin values are set at 50% and 15%, respectively.
> Sources: International Monetary Fund, Investment and Capital Stock Dataset; World Bank, World Development Indicators; Organisation for Economic Co-operation and Development, OECD Data.

**Master file:** `efotw-2025-master-index-data-for-researchers-iso.xlsx`, sheet "EFW Index 1970-2023". The rating is in column N, "1C Government investment", and the raw share is in column O, headed only "data". The workbook has no cell comment, note or definition for 1C. The only comments are on AF4 (gender index), the panel sheet and the 1950–65 sheet.

**Formula check:** (50 − Vi)/35 × 10, clamped to 0–10, reproduces every published 1C rating for TZA, KEN, UGA and RWA, 2000–2023. That is 96 of 96 country-years, with a maximum difference of 2e-15. The rating is therefore a mechanical function of the "data" column. The problem lies in the input share, not the scoring.

## 2. Reconciliation table: Tanzania, government or public share of GFCF (%)

| Year | EFW raw 1C | EFW rating | NBS (a) CG | NBS (b) CG+para | NBS (c) all public | NBS (c) 2018–24 ed. | NBS (c) 2019–25 rebased | WDI implied public | IMF ICSD gen. govt |
|---|---|---|---|---|---|---|---|---|---|
| 2014 | 22.60 | 7.83 | – | – | – | – | – | 28.37 | 27.99 |
| 2015 | 22.58 | 7.83 | – | – | – | – | – | 28.78 | 28.67 |
| 2016 | 25.00 | 7.14 | – | – | – | – | – | 28.75 | 29.70 |
| 2017 | 25.00 | 7.14 | 25.90 | 28.30 | 30.90 | – | – | 28.75 | 30.90 |
| 2018 | 30.44 | 5.59 | 26.05 | 28.24 | 30.34 | 30.34 | – | 30.44 | 30.34 |
| 2019 | 37.59 | 3.55 | 25.20 | 27.30 | 29.70 | 29.70 | 29.70 | 37.59 | 29.70 |
| 2020 | 39.31 | 3.05 | 25.90 | 28.30 | 30.90 | 30.90 | 30.90 | 39.31 | – |
| 2021 | 42.55 | 2.13 | 25.20 | 27.65 | 30.25 | 30.25 | 30.25 | 42.55 | – |
| 2022 | 43.25 | 1.93 | 24.53 | 27.08 | 29.64 | 29.64 | 29.64 | 43.25 | – |
| 2023 | 44.07 | 1.69 | 25.90 | 28.30 | 30.90 | 29.30 | 29.30 | 44.07 | – |

**Sources:**
- **NBS (a)–(c):** *National Accounts of Mainland Tanzania 2017–2023* (NBS, Nov 2024), Table 23, current prices.
  - (a) = central government ÷ GFCF; (b) = (central government + parastatals) ÷ GFCF; (c) = (central government + parastatals + institutions) ÷ GFCF.
  - The same Table 23 appears in the *2018–2024* edition (Nov 2025) and in the *2019–2025* edition (first edition of the rebased series, base year 2019; posted Sep 2026).
- **WDI:** World Bank API, source 2, last updated 2026-07-13. Implied public share = 1 − NE.GDI.FPRV.ZS / NE.GDI.FTOT.ZS.
- **IMF ICSD:** dataflow IMF.FAD/ICSD 1.0.0, published 2025-07-01, ends 2019. Share = P51G_S13_V_XDC ÷ (P51G_S13_V_XDC + P51G_PS_V_XDC). Tanzania has no PPP investment in ICSD.
- Full columns, including (a) and (b) for the later editions and WDI % of GDP, are in `1C_reconciliation.csv`. The peer countries are in `1C_peer_check.csv`.

## 3. Findings

1. **EFW 2018–2023 is the WDI implied share, to two decimals.** From 2018, EFW's raw 1C for Tanzania equals 1 − NE.GDI.FPRV.ZS/NE.GDI.FTOT.ZS in the current WDI. So the 44.07% for 2023 comes from World Bank WDI, not from the IMF ICSD listed first in the appendix. The same holds for Uganda, where EFW matches WDI in 2017 and 2020–23 and is close in 2018–19.
   - For Kenya and Rwanda, EFW instead equals ICSD (KEN 2014–15, 2017, 2019; RWA 2017–19). It then carries the 2019 ICSD value forward unchanged to 2023.
   - Which source is used therefore differs by country. The 2025 report does not document this.
2. **The 2015 starting point comes from a different, older series.**
   - EFW's 2014–2017 values (22.60, 22.58, 25.00, 25.00) match neither current WDI (28.4–28.8) nor current ICSD (28.0–30.9).
   - Their floating-point residue in the master file (e.g. 24.999999661 for 2016) suggests they were carried over from earlier EFW editions.
   - Of the 21.5-point rise from 2015 to 2023, about 6.2 points (22.58 versus 28.78) is this splice between vintages. The remaining about 15.3 points is WDI's own rise from 28.8% to 44.1%.
3. **No national or IMF source shows the rise.**
   - **NBS:** public GFCF is 29.3–30.9% of GFCF in every year and in all three editions, under the broadest public definition (c). Even this broadest definition sits 14.8 points below EFW in 2023.
   - **IMF ICSD:** general government (S13) investment is 29.7% in 2019, against EFW/WDI 37.59%.
   - **General versus central government; parastatals:** these cannot explain the gap. Every public definition available from NBS stays far below WDI.
4. **The divergence sits in WDI's level estimates. WDI's TZS levels for 2018–23 cannot be matched to any NBS edition.**
   - In 2017, WDI GDP (TZS 118,742 bn) and GFCF (TZS 41,749 bn) equal NBS Mainland exactly.
   - From 2018, WDI GFCF exceeds NBS Mainland GFCF in every edition. In 2023 it is TZS 80.5 tn, against NBS 74.2 tn (2017–23 edition), 71.5 tn (2018–24) and 68.5 tn (2019–25).
   - WDI private GFCF is lower than NBS: TZS 45.0 tn in 2023, against NBS 48.4–51.3 tn.
   - As a result, WDI's implied public GFCF is TZS 35.5 tn in 2023, against NBS 20.1–22.9 tn. In 2019 it is 22.4 tn, against 14.9 tn.
   - **Union versus Mainland coverage** cannot close this. Zanzibar is about 3–4% of Union GDP (NBS 2019–25 edition, Table 26).
   - WDI's metadata lists "Country official statistics…; … Staff estimates, World Bank". These are probably World Bank staff estimates, but that is not verified.
5. **Caveat on the NBS series.**
   - The NBS public/private split is evidently ratio-based. The shares are identical in 2017, 2020 and 2023 (25.90/28.30/30.90) in the 2017–23 edition.
   - The shares are unchanged across all three editions, including the rebased series, even though GFCF levels were revised by up to TZS 11.7 tn (2021: 67.2 tn → 55.5 tn).
   - ICSD's Tanzania shares for 2017–19 equal NBS (c) exactly, so ICSD is not independent of NBS.
   - The NBS figure is official and stable, but it is not a direct measure of a constant public share. WDI also shows fixed-ratio periods: 24.29% for 2000–04 and 28.75% for 2016–17.
6. **Other causes considered and found not to explain the gap:**
   - Rebasing: shares are unchanged in the 2019-base edition.
   - Capital transfers or project loans counted as investment: no evidence in any source. WDI's definition is SNA GFCF.
   - Data gaps filled by estimates: present in every series, as noted above, but they do not produce the 2019–23 rise.

**Conclusion: (iii), unexplained.** The 2015–2023 increase is not supported by an independent national or international source. It is not a definitional difference either. EFW faithfully reproduces WDI. But WDI's public–private split for 2019–2023 contradicts every published NBS edition and the IMF ICSD. About 6 points of the measured increase is a splice between data vintages within EFW's own series.
