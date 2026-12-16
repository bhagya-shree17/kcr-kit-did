# Round 3: HonestDiD sensitivity and placebo-date tests (7 Nov 2026)

## Purpose
- Round 2 found effects (public share about +4 to +7 pp, public C-section rate about +4 pp), but it **rejected parallel trends** before June 2017, and its **Newey–West t-statistics looked implausibly large**.
- This round asks how much those effects can be believed, using two tools:
  1. **Placebo-date tests:** does the method find "effects" when nothing happened? And is the June 2017 jump unusual compared with gap changes at other dates?
  2. **HonestDiD** (Rambachan and Roth, 2023): how large a departure from parallel trends after June 2017 would be needed to make the effect disappear?
- **Comparison:** Telangana vs Andhra Pradesh, with the round-2 baseline window (pre-period April 2016 – May 2017, post-period July 2017 – February 2020, June 2017 excluded).
- **Earlier rounds untouched:** round 1 is identical (SHA-256) and no round-2 file was modified. Round-2 panels and functions are only read.

## How to run
Python steps use the `did` conda environment. R uses the project-local library `rlib/` (HonestDiD 0.2.8 and its dependencies, installed here only).
```
cd DiD/round3_sensitivity
python r3_01_export_es.py   # event-study coefficients and full covariance
Rscript r3_02_honestdid.R                                             # about 8 min per specification (all: about 80 min serial)
python r3_03_placebo.py
python r3_05_summary.py
python r3_04_figures.py
```

| File | Contents |
|---|---|
| `data/es_*.json` | Event-study coefficients (4 pre-period and 11 post-period quarters) with full Newey–West covariance, for 10 specifications. Checked: identical to round 2. |
| `results/honestdid_summary.md` | **Main HonestDiD table.** |
| `results/honestdid_results_ALL.csv` | Every robust confidence interval, with any warning recorded on its own row. |
| `results/honestdid_breakdown_ALL.csv` | Breakdown values per specification and target. |
| `results/placebo_summary.md` | **Main placebo table.** |
| `results/placebo_fake_dates.csv` | Every fake-date estimate. |
| `results/placebo_jumps.csv`, `results/placebo_jump_summary.csv` | Every placebo jump, and the summary. |
| `figures/honest_*.png` | Robust intervals as the allowed violation grows. |
| `figures/fake_dates_*.png` | Fake-date estimates against the real estimate. |
| `figures/placebo_jumps_*.png` | Placebo-jump distributions with the June 2017 jump marked. |
| `results/log_*.txt` | R run logs (no errors). |

## 1. Placebo A: fake policy dates within the pre-period
**Method:** using only April 2016 – May 2017 data, pretend the scheme started in each month from August 2016 to February 2017 (at least 4 months on each side), and apply the same estimator and Newey–West test.

| Outcome | Model | Fake dates significant at 5% | Largest fake "effect" | Real estimate |
|---|---|---|---|---|
| Public share | State A | **4 of 7** | 3.37 pp | 3.83 pp |
| Public share | District weighted | **4 of 7** | 3.45 pp | 6.54 pp |
| Private share | State A / district weighted | 4 of 7 / 2 of 7 | 2.8 / 3.0 pp | −3.94 / −6.64 pp |
| Public C-section rate | State A / district weighted | 4 of 7 / 5 of 7 | 3.1 pp | 4.47 / 3.81 pp |
| Public C-section rate, April 2015 window | State A / district weighted | 7 of 19 each | 2.3 pp | 4.28 / 3.62 pp |

State B has only 2 usable fake dates (its October 2016 – March 2017 months are missing).

**Finding.** A valid 5% test should flag about 5% of fake dates. These flag 30–70%.
- **The Newey–West t-statistics cannot be taken at face value in this design.**
- The fake effects (up to about 3.4 pp) come from the gap rising during October 2016 – May 2017.
- They are about as large as state A's real public-share estimate (3.8 pp), but about half the district-weighted one (6.5 pp).

## 2. Placebo B: how unusual is the June 2017 jump? (no Newey–West)
**Method.**
- A "jump" is the average gap over L months minus the average over the previous L months.
- The real jump compares July 2017 onwards with the L months up to May 2017.
- Placebo jumps are taken at every date where both windows fall entirely before or entirely after June 2017.
- Permutation p-value = (placebo jumps at least as large + 1) / (number of placebos + 1).
- With L = 12, the baseline pre-period is too short for pre-period placebos, so all placebos come from after June 2017. Those may contain real dynamics, such as the 2019 fall.

| Outcome | Model | L | Real jump | Placebos as large / total | Permutation p (smallest possible) |
|---|---|---|---|---|---|
| Public share | District weighted | 6 | +5.07 | 0 / 24 | **0.040** (0.040) |
| Public share | District weighted | 12 | +7.89 | 0 / 9 | 0.100 (0.100) |
| Public share | State A | 6 | +3.97 | 7 / 24 | 0.320 |
| Public share | State A | 12 | +6.80 | 2 / 9 | 0.300 |
| Private share | District weighted | 6 / 12 | −5.20 / −7.84 | 0 / 24, 0 / 9 | 0.040 / 0.100 |
| Public C-section rate | State A | 6 / 12 | +3.28 / +4.89 | 4 / 24, 0 / 9 | 0.200 / 0.100 |
| Public C-section rate | District weighted | 6 / 12 | +2.45 / +3.81 | 7 / 24, 0 / 9 | 0.320 / 0.100 |
| Public C-section rate, April 2015 window | State A | 6 / 12 | +3.28 / +4.89 | 4 / 36, 0 / 12 | 0.135 / 0.077 |

**Finding:**
- **District-weighted public and private shares:** the June 2017 jump is the largest change in the series, at the 5% level for 6-month windows and at the 10% limit the data allow for 12-month windows.
- **State A** (7 fixed Telangana districts): the jump is not unusual.
- **Public C-section rate:** unusual over 12 months (p about 0.08–0.10), but not over 6 months, because the rate had already risen in January 2017.

## 3. HonestDiD sensitivity
**Targets:**
- average effect over the first post-policy quarter (July–September 2017);
- the first year (July 2017 – June 2018);
- all post-policy quarters (July 2017 – February 2020).

Each is relative to April–May 2017. Full table: `results/honestdid_summary.md`.

**Two ways to allow violations:**
- **Relative magnitudes (Mbar):** after June 2017, the Telangana-Andhra trend may change each quarter by up to Mbar × the **largest quarter-to-quarter change seen before June 2017**. That largest change is October–December 2016 → January–March 2017: 3.7 pp (state A) and 4.9 pp (district weighted), the swing around Telangana's district reorganisation.
- **Smoothness (M):** the trend may bend by up to M pp per quarter. M = 0 means the pre-policy linear trend simply continues. Two numbers are reported:
  - the first M at which zero enters the interval;
  - the M from which zero stays in.

| Outcome (model) | Target | Estimate | Breakdown Mbar | Breakdown M (first / stable) |
|---|---|---|---|---|
| Public share (district weighted) | first quarter | 3.56 | 0.5 | 0.4 / 0.9 |
| Public share (district weighted) | first year | 5.05 | 0.4 | 0.2 / 0.2 |
| Public share (district weighted) | all post | 3.74 | 0.1 | 0 / 0 |
| Public share (state A) | first quarter | 3.05 | 0.6 | 1.2 / 1.2 |
| Public share (state A) | first year | 4.12 | 0.4 | 0.2 / 0.2 |
| Public share (state A) | all post | 1.04 | 0.1 | 0.2 / 0.2 |
| Private share (district weighted) | first quarter / year / all | −3.69 / −5.20 / −4.11 | 0.6 / 0.4 / 0.2 | 0.5–0.9 / 0.25 / 0 |
| Public C-section rate (state A) | first quarter / year / all | 2.21 / 3.01 / 2.37 | 0.6 / 0.4 / 0.2 | 1.6 / 0 / 0.2 |
| Public C-section rate (district weighted) | first quarter / year / all | 1.86 / 2.41 / 2.11 | 0.4 / 0.25 / 0.1 | 1.8 / 0–0.6 / 0.2 |

The April 2015 window for the public C-section rate gives the same breakdown values to within 0.1.

**Finding:**
- **First quarter:** effects survive post-policy violations up to about **half the largest pre-policy swing** (Mbar 0.4–0.75), or a bend of 0.4–1.8 pp per quarter in the trend. This is the most robust part.
- **First year:** survives only up to Mbar of about 0.4 and M of about 0.2.
- **Whole post-period:** breaks down at Mbar 0.1–0.2 and M of about 0. If the pre-policy trend simply continued in a straight line, it could explain the longer-run averages.

**Two qualifications pulling in opposite directions:**
- **Benchmark may be too strict.** The pre-policy swing used as the benchmark is the reorganisation-period jump, which is probably partly reporting. That makes the relative-magnitude benchmark large, so the breakdown values may **understate** robustness.
- **Intervals are probably too narrow.** The robust intervals use the Newey–West covariance, which placebo A shows is too small. So the breakdown values may **overstate** robustness.

## 4. Numerical checks
- **Exported coefficients:** match round 2 exactly. The covariance matrices are symmetric positive definite (symmetrised to remove asymmetry of about 1e-15).
- **HonestDiD itself:** reproduces its own documented example. Target estimates were re-derived by hand (for example, the first-year public share for state A is 4.1151).
- **Search grid:** a first run used HonestDiD's default grid, which was too narrow ("CI open at an endpoint"). It was discarded and re-run on a −40 to +40 pp grid (1,000 points).
  - The remaining open-endpoint warnings (63 rows) occur only at Mbar ≥ 1, all above every breakdown value.
  - Relative-magnitude intervals are nested to within the 0.08 pp grid step.
- **Smoothness solver warnings** ("Solution may be inaccurate", 575 of 690 rows): rescaling estimates ×10 and ×100 cut the warnings from 28 to 3 and left every interval unchanged, so they don't affect results. Smoothness intervals are not always nested in M, because each M centres the interval on a different estimator; that's why both "first" and "stable" breakdowns are reported.
- **Placebos:** spot-checked by hand (the real 12-month jump for state A public share is 6.8033; the fake-date December 2016 estimate is 2.345).

## 5. Overall reading
**Estimated findings:**
- There is a distinct rise in Telangana's public share relative to Andhra Pradesh right at July 2017, mirrored by a fall in the private share. In the delivery-weighted district model, that rise is larger than every gap change at other dates.
- The rise is partly robust in the short run (first quarter), but **not robust over the longer run.** The effect is concentrated in the first year and fades by 2019. The long-run averages cannot be separated from a continuation of the 2016–17 trend.
- The public C-section rate shows a similar pattern, plus a pre-policy rise in January 2017.

**Statistical vs economic significance:**
- Most round-2 t-statistics overstate certainty. The credible evidence is the placebo-based p-values (0.04–0.10 for the district-weighted public share) and the HonestDiD breakdowns.
- A first-year shift of about 4–5 pp towards public hospitals would be economically large, if it is causal.

**Methodological recommendations (not results):**
1. **Treat October–December 2016 as a reporting disruption.** Run the event study and HonestDiD with that quarter excluded or merged, so the relative-magnitude benchmark isn't set by the reorganisation swing.
2. **Check when KCR Kit was announced.** The January 2017 rise in the C-section rate and the rise from January to May 2017 in the public share could be anticipation.
3. **Add Karnataka and Maharashtra as controls, and run synthetic DiD.** A different or reweighted comparison may show smaller pre-trends. Andhra Pradesh alone gives one comparison and very few placebo windows.
4. **Report results in the thesis by horizon:** short-run (first quarter or first year) separately from the whole post-period, because their robustness differs.
