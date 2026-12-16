# Round 2: April 2016 baseline and event study (7 Nov 2026)

Round-1 files (`DiD/*.py`, `DiD/data`, `DiD/results`, `DiD/README.md`) were **not changed** (checked by SHA-256). Everything in this round is in this folder.

## How to run (the `did` conda environment)
```
cd DiD/round2_apr2016
python r2_01_build_panels.py
python r2_02_baseline.py
python r2_03_event_study.py
python r2_04_figures.py
```

| File | Contents |
|---|---|
| `r2_01_build_panels.py` | Panels for two windows: `apr2016` (baseline) and `apr2015` (longer). Weights and approach-A districts are chosen within each window. |
| `r2_02_baseline.py` | Baseline DiD for both windows, using the round-1 estimation functions unchanged. |
| `r2_03_event_study.py` | Quarterly event study and joint pre-trend tests. |
| `r2_04_figures.py` | All charts. |
| `data/` | Panels per window, plus `checks_build.md` (group, timing and structure checks, all passed). |
| `results/r2_baseline_table.md`, `r2_baseline_results.csv/.xlsx` | Baseline DiD, both windows. |
| `results/r2_event_study_table.md`, `r2_event_study.csv/.xlsx` | Event-study coefficients. |
| `results/r2_pretrend_tests.csv` | Joint pre-trend tests. |
| `results/r2_gap_series.csv` | Monthly Telangana-minus-Andhra gaps. |
| `figures/` | `es_*` event studies, `gap_*` monthly gaps, `levels_*` state series. |

## 1. Design (as agreed)
- **Comparison:** Telangana (10 original districts) vs Andhra Pradesh (13 districts).
- **Baseline window:** pre-period **April 2016 – May 2017** (14 months), post-period July 2017 – February 2020 (32 months). June 2017 and March 2020 are excluded.
- **Longer window** (pre-period from April 2015):
  - the **main estimate** for outcomes the 2015-16 under-reporting does not affect: public C-section rate, private C-section rate, private delivery counts;
  - **robustness** for all other outcomes.
- **Headline estimates:** state-level approach **B** (all districts, complete months) and the **district-level model weighted by pre-period deliveries**. Approach A (same districts every month) and the unweighted district model are shown alongside.
- **Inference:** Newey–West on the monthly Telangana-minus-Andhra gap (time-series inference). District models take their SE and t from the state-level two-step series. District-clustered errors are not used.

## 2. Event-study specification
State level, with $k$ the quarter relative to the policy:

$$Y_{st} = \alpha_s + \lambda_t + \sum_{k \neq 0} \beta_k\,(Treated_s \times \mathbf 1[\text{bin}_t = k]) + \varepsilon_{st}$$

- **Bins:** quarterly. **Reference ($k$ = 0) = April–May 2017**, the last pre-policy period. Pre-period: April–June 2016 … January–March 2017 (plus 2015-16 in the longer window). Post-period: July–September 2017 … January–February 2020 (11 bins).
- **Interpretation:** each $\beta_k$ is how much bigger the Telangana-minus-Andhra gap is in quarter $k$ than in April–May 2017. The district version uses the same bins with district and month fixed effects.
- **No monthly event study:** with two states and one observation per month, a monthly regression has no leftover variation, so it can produce no standard errors. The monthly gap is plotted instead (`gap_*.png`).
- **Joint pre-trend test:** F test, using the Newey–West covariance, that all pre-period $\beta_k$ = 0.

## 3. Checks (all passed)
- **Panels:** groups, timing (June 2017 and March 2020 out, post-period starts July 2017 with 32 months), uniqueness and completeness.
- **Faithful reuse:** the longer window reproduces round 1 exactly (public share 6.63 for A, 10.43 for B, 10.27 for district weighted).
- **State-level event study:**
  - every coefficient equals the TWFE regression with Treated × bin dummies;
  - an independent recomputation (average gap in the bin minus the reference average) matches all 428 coefficients exactly.
- **District-level event study:** pyfixest and statsmodels agree to within 1e-13.
- **Consistency:** the DiD estimate equals the observation-weighted average of post-period minus pre-period event-study coefficients (state B 5.403725, A 3.831563, identical to the baseline).

## 4. Baseline results (April 2016 window)
Coefficient in pp, with (Newey–West SE) and [t]. Full table: `results/r2_baseline_table.md`.

| Outcome | Telangana pre mean | **State B** | **District, weighted** | State A | District, unweighted |
|---|---|---|---|---|---|
| Public delivery share | 45.81 | **5.40** (0.78) [6.91] | **6.54** (1.09) [5.99] | 3.83 (1.39) [2.76] | 8.09 (1.23) [6.60] |
| Private delivery share | 53.31 | **−5.33** (0.71) [−7.49] | **−6.64** (1.03) [−6.45] | −3.94 (1.29) [−3.04] | −8.06 (1.13) [−7.12] |
| Home delivery share | 0.88 | −0.08 (0.12) [−0.67] | 0.10 (0.13) [0.81] | 0.11 [0.75] | −0.03 [−0.22] |
| Institutional share | 99.12 | 0.08 [0.67] | −0.10 [−0.81] | −0.11 [−0.75] | 0.03 [0.22] |
| Public share of institutional | 46.21 | **5.36** (0.75) [7.13] | **6.65** (1.07) [6.23] | 3.89 (1.35) [2.88] | 8.19 (1.20) [6.84] |
| Public C-section rate | 36.25 | **4.47** (0.91) [4.93] | **3.81** (0.89) [4.30] | 4.47 [4.93] | 3.81 [4.07] |
| Private C-section rate | 70.48 | not estimated | 1.28 (1.73) [0.74] | 2.95 (3.08) [0.96] | −1.46 (1.60) [−0.91] |

| Count (state B) | Telangana pre mean | Level per month | Log |
|---|---|---|---|
| Public deliveries | 24,286 | **+2,107** (723) [2.91] | 0.082 [2.93] |
| Private deliveries | 18,846 | −3,019 (723) [−4.18] | −0.108 [−4.19] |
| Total deliveries | 35,349 | −252 (831) [−0.30] | −0.002 [−0.15] |

**Longer window, main estimates** (outcomes unaffected by 2015-16):
- Public C-section rate: **4.28** (0.76) [5.65] at state level; 3.62 [5.02] district weighted.
- Private C-section rate: 0.01 [0.01] district weighted; 3.27 [1.26] state A.
- Private deliveries: −3,350 a month [−3.88] in state B, but **+75 [0.07] in state A**. This depends on which districts are included and should not be relied on.

## 5. Event-study results: what they show
Charts: `figures/es_public_share_apr2016.png`, `figures/gap_public_share.png`, `figures/gap_public_cs_rate.png`.

**Public delivery share** (baseline window, coefficients relative to April–May 2017):

| Period | State B | State A | District, weighted |
|---|---|---|---|
| Apr–Jun 2016 | −1.9 | −3.5 | −3.0 |
| Jul–Sep 2016 | −1.4 | −3.2 | −2.4 |
| Oct–Dec 2016 | no data | −4.8 | −6.2 |
| Jan–Mar 2017 | no data | −1.1 | −1.2 |
| Jul–Sep 2017 | +4.0 | +3.1 | +3.6 |
| Jan–Mar 2018 | +6.9 | +4.7 | +6.1 |
| Apr–Jun 2018 | +6.9 | +6.5 | +7.0 |
| Jan–Mar 2019 | +2.6 | −0.2 | +4.3 |
| Apr–Jun 2019 | no data | −6.0 | −1.2 |
| Jan–Feb 2020 | +0.8 | −2.0 | +3.3 |

Joint pre-trend test rejects in every specification: state B F(2,20) = 9.6, p = 0.001; state A F(4,30) = 43.1; district weighted F(4,30) = 18.8, both p < 0.001.

**Public C-section rate:**

| Period | Coefficient (state A = B) |
|---|---|
| Apr–Jun 2016 to Oct–Dec 2016 | −2.6 to −3.5 |
| Jan–Mar 2017 | −0.1 |
| Jul–Sep 2017 to Apr–Jun 2019 | +2.2 to +4.9 |
| Jul–Sep 2019 to Jan–Feb 2020 | −1.1 to +0.9 |

The joint pre-trend test rejects (F(4,30) = 136, p < 0.001).

### Estimated findings
1. **Parallel trends fail in the pre-period** for every outcome and specification. In the public share, the gap is 1–6 pp below its April–May 2017 level throughout 2016. Not rejecting would not have proven parallel trends; rejecting is a real warning.
2. **There is a visible shift at June 2017.** The monthly gap rises from about 4 to 10 pp (state B) and from about 1 to 7 pp (state A) when the policy starts, and stays high through 2018. That is broadly consistent with the 4–7 pp baseline DiD.
3. **The pre-policy level is not stable.** Two Telangana-specific events sit inside the pre-period:
   - the **October 2016 district reorganisation**, when the gap dips;
   - a **rise in January–May 2017**, which is very clear in the public C-section rate: it jumps about 3–4 pp in January 2017, five months before the scheme.
4. **The effect fades in 2019.** The public-share gap falls back to roughly its pre-policy level by April–June 2019 in state A (−6.0) and district weighted (−1.2). The public C-section-rate gap falls after mid-2019. State B has no data for April–September 2019. The data alone can't say whether this reflects the scheme weakening, a change in Andhra Pradesh, or reporting.
5. **Home and institutional shares:** no change.

### How to read the statistical significance
- Most coefficients have very large t-statistics (some above 20, up to 113). These come from a smooth monthly series, 3 months per bin, and a Newey–West correction with 30 residual degrees of freedom. With **one treated and one control state**, that standard error captures month-to-month noise in the gap, **not** the uncertainty about whether Andhra is the right counterfactual.
- **Those t-statistics overstate certainty.** The rejected pre-trend tests are evidence that the bigger risk is bias, not noise.
- **Economic significance:** a 4–7 pp shift towards public hospitals (on a pre-level of about 46%), mirrored in the private share with no change in total deliveries, would be large and policy-relevant. A public C-section rate about 4 pp higher (from about 36%) is also sizeable. Both are conditional on the identification concerns above.

## 6. Methodological recommendations (not results)
1. **HonestDiD sensitivity (Rambachan and Roth, 2023).** With pre-trends rejected, report how large a departure from parallel trends the post-period estimates survive, allowing post-period departures up to $M$ times the largest pre-period change. This is the most important next step.
2. **Placebo-date inference.** Assign fake policy dates within April 2016 – May 2017 and the post-period, to get the distribution of "effects" from timing alone. This calibrates the overstated Newey–West t-statistics.
3. **Check when KCR Kit was announced.** If it was announced before June 2017, the January–May 2017 rise may be anticipation. The treatment date would then move earlier, and the reference period should be before the announcement.
4. **A different reference period** (for example the April 2016 – March 2017 average, or January–March 2017) as robustness. April–May 2017 is only 2 months, and it may already be affected.
5. **Investigate the 2019 fade.** Check Andhra's series (any scheme or reporting change in 2019), and Telangana's district coverage in April–September 2019 (Mahbubnagar's private data are missing then).
6. **Karnataka and Maharashtra as controls, and synthetic DiD.** These show whether the pre-trend is specific to the Telangana-vs-Andhra comparison.
