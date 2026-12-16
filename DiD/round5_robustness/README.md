# Round 5: Robustness checks (7 Nov 2026)

Earlier rounds are untouched.

## How to run
```
cd DiD/round5_robustness
python r5_01_robustness.py
python r5_02_figures.py
```

| File | Contents |
|---|---|
| `results/robustness_table.md` | Main table. |
| `results/robustness_results.csv` / `.xlsx` | Every estimate: coefficient, SE, t, p, months, units, and the difference from the baseline. |
| `figures/forest_<outcome>.png` | All variants with the baseline marked. |

## Setup
- **Baseline:** Telangana vs Andhra Pradesh, pre-period April 2016 – May 2017, post-period July 2017 – February 2020, June 2017 excluded.
- **Estimators:**
  - state B (all districts, complete months);
  - district-weighted TWFE;
  - state A (same districts every month).
- **Inference:** Newey–West on the monthly Telangana-minus-control gap. Round 3 showed these t-statistics are **too optimistic** (30–70% of fake dates came out significant), so **compare coefficients with the baseline**, not t-values.
- **Correctness check:** the baseline row reproduces round 2 exactly (state A 3.831563, state B 5.403725, district weighted 6.54). The script stops if it doesn't.

## Results: public delivery share (pp; baseline state B 5.40, district weighted 6.54, state A 3.83)

| Check | State B | District weighted | State A |
|---|---|---|---|
| **R1** June 2017 counted as post | 5.34 | 6.50 | 3.83 |
| **R2** treatment from January 2017 (anticipation) | 5.49 | 7.12 | 4.73 |
| **R2** October–December 2016 excluded (reorganisation) | 5.40 | 5.60 | 3.27 |
| **R3** controls: Karnataka | 4.27 | 5.20 | 3.05 |
| **R3** controls: Maharashtra | 9.39 | 9.41 | 6.98 |
| **R3** controls: all three | 7.23 | 7.64 | 5.27 |
| **R4** filled home deliveries dropped* | not estimated | 10.08 | 10.47 |
| **R4** short private gaps filled (same district, year and side) | 4.81 | 6.62 | 4.81 |
| **R4** Hyderabad dropped | 7.64 | 9.34 | 6.73 |
| **R4** one Telangana district left out at a time | — | 4.69 (without Mahbubnagar) to 9.34 (without Hyderabad) | 2.22 (without Karim Nagar) to 6.73 (without Hyderabad) |
| **R6** post-period ends March 2019 | 6.03 | 7.92 | 7.91 |
| **R7** pre-period from April 2015 (2015-16 artifact) | 10.43 | 10.27 | 6.63 |

\* Dropping filled home deliveries removes Hyderabad's entire 2016-17 pre-period, so this mostly repeats "Hyderabad dropped". It is not a clean test of the home-delivery filling, whose weight in totals is about 0.02%.

**Private delivery share:** mirror image in every variant, −2.6 to −10.4 pp.

**Public C-section rate** (baseline 4.47 / 3.81 / 4.47):
- From 3.5 to 5.3 with Andhra as the control.
- Only **1.8–2.8 with Karnataka, Maharashtra or all three as controls**.
- 5.2 with treatment from January 2017.

**Other outcome definitions** (baseline sample):

| Outcome | State B | District weighted | State A |
|---|---|---|---|
| Public share of institutional deliveries | +5.36 | +6.65 | +3.89 pp |
| Public C-sections per 100 deliveries | +4.64 | +4.63 | +3.47 |
| 100 × ln(public ÷ private) | +21.6 | +27.5 | +15.6 (about 16–32% higher public-to-private ratio) |

## Reading
**Estimated findings:**
- **Direction is fully robust.** Every variant gives a higher public share and a lower private share for Telangana after July 2017.
- **Size is not.** The public-share effect ranges from about +2 to +10 pp:
  - **Comparison state:** Karnataka gives smaller effects, Maharashtra larger ones.
  - **Hyderabad:** the only Telangana district where the public share fell relative to Andhra. Without it, effects are larger.
  - **Including 2015-16:** inflates the estimate (the known reporting artifact).
- **Timing variants change little:** June 2017 as post, January 2017 start, or dropping October–December 2016 all stay within about 1 pp of the baseline (district weighted 5.6–7.1).
- **Public C-section rate:** depends on the comparison state. About +4.5 against Andhra, about +2 against Karnataka or Maharashtra, and much smaller under synthetic DiD (round 4).

**Methodological recommendation:**
- Report the public-share result as a range across comparison groups and estimators, with Hyderabad discussed separately.
- Present the C-section result as suggestive at most.
