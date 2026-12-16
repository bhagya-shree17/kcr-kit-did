# Difference in Deliveries: Evaluating Telangana's KCR Kit Maternity Scheme

Arsh Aryan, Bhagyashree and Sanghamitra Tomar
Term paper, Causal Methods in Health Economics and Public Policy (ECO717), IIT Kanpur, November 2026

**Paper:** [`paper/KCR_Kit_term_paper.pdf`](paper/KCR_Kit_term_paper.pdf)

## Question

In June 2017 Telangana launched the KCR Kit scheme, a cash transfer paid only to women who give birth in a public hospital. We ask whether it moved births from private hospitals and homes into public hospitals, and whether it changed C-section rates.

## Data

District-month reports from India's Health Management Information System (HMIS), April 2014 to March 2020, for Telangana (treated) and Andhra Pradesh, Karnataka and Maharashtra (comparison states).

Building the panel took most of the work:
- HMIS changed its reporting format in April 2017, so every item was matched by its code and label across the two formats (`first_block/audit/label_map.csv`, `last_block/audit/label_map.csv`).
- Missing, zero and implausible values were audited before any estimation (`step1_audit/`).
- Telangana split its 10 districts into 31 in October 2016. The 31 new districts were mapped back to the 10 original ones so that districts are comparable over time (`mapping/`, `analysis/audit/telangana_grouping.csv`).

The result is a panel of 7,596 district-months, and an analysis panel with Telangana as its 10 original districts.

## Methods

- Difference-in-differences and event studies at state and district level, with Andhra Pradesh as the main comparison state.
- **Randomisation inference** for a single treated state: Newey–West standard errors flagged 57–71% of placebo dates in the pre-period as significant, so we do not rely on them.
- Robustness: synthetic difference-in-differences, HonestDiD bounds on violations of parallel trends, alternative samples and comparison states.
- **Crowding out:** a count-based DiD on monthly deliveries by provider, to see where the extra public-hospital births came from.

## Main results

- Telangana's public share of deliveries rose by about **4.8 to 6.6 percentage points** relative to Andhra Pradesh (district-level randomisation p = 0.02–0.03). The private share fell by about the same amount, and the home share did not change.
- In counts, about 2,100 more public deliveries a month (p = 0.002) against roughly 3,000 fewer private deliveries, with no significant change in total deliveries. The private and total changes are imprecise, but the pattern is consistent with full crowding out of private hospitals.
- No robust effect on C-section rates.

See the paper for full results, limitations and references.

## Repository structure

| Path | Contents |
|---|---|
| `paper/` | The term paper |
| `hmis_common.py` | Shared rules for reading HMIS files: month conversion, missing values, district names, constructed variables |
| `step1_audit.py` → `step1_audit/` | Inventory and audit of the raw data |
| `build_first_block.py` → `first_block/` | Reads 2014-15 to 2016-17 (old HMIS format) |
| `build_last_block.py` → `last_block/` | Reads 2017-18 to 2019-20 (revised format) |
| `build_final.py` → `final/` | Joins both blocks into one panel per state |
| `build_analysis_panel.py` → `analysis/` | Groups Telangana into its 10 original districts |
| `make_excel_copies.py` | Optional: writes an Excel copy of every CSV |
| `DiD/` | All estimation, in the order it was done: baseline DiD (`01_`, `02_`), event study (`round2_`), placebo dates and HonestDiD (`round3_`), synthetic DiD (`round4_`), robustness (`round5_`), final specification with randomisation inference (`round6_`), crowding out (`round7_`), and an independent re-check of key numbers (`final_check/`). Each round has its own README. |

## Reproducing the results

The raw HMIS files are not included because they are too large (about 1.4 GB). To rebuild from scratch:

1. Download the district-wise monthly HMIS reports for the four states and six financial years from the HMIS portal (https://hmis.mohfw.gov.in).
2. Save them in folders `2014-2015/` to `2019-2020/`, named as listed in `step1_audit/raw_files.csv`.
3. Run, in order:

```bash
pip install -r requirements.txt
python build_first_block.py
python build_last_block.py --allow-quoted-codes
python build_final.py
python build_analysis_panel.py
```

The cleaned panels (`final/`, `analysis/`) are included, so the estimation in `DiD/` can be run without the raw files. Each round's README lists its scripts in order.

The R scripts need `HonestDiD` (0.2.8), `synthdid` (0.0.9) and `jsonlite`, installed in your R library.
