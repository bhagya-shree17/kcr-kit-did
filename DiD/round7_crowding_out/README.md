# Round 7: crowding out (12 Nov 2026)

Added after the instructor suggested discussing crowding out in the term paper. Nothing from earlier rounds was changed. This round reads only `round6_fixes/data/panel_filled.csv`.

## Question
When KCR Kit raised public deliveries in Telangana, where did the extra public deliveries come from?
- **Private hospitals:** crowding out of private provision.
- **Home births:** new institutional births.
- **Births that were not recorded before:** new recorded deliveries.

Shares cannot separate these, because the public, private and home shares always add up to 100. Counts can, because total recorded deliveries are free to change.

## Method (`r7_01_crowding_out.py`)
- **Outcome:** each month's deliveries as a percentage of the unit's own mean monthly *total* deliveries before the scheme (April 2016 – May 2017). Computed separately for public, private, home and total deliveries. Public + private + home = total exactly, so the four DiD estimates add up.
- **Same design as the headline:** April 2016 – February 2020 window, June 2017 excluded, post-period from July 2017, compared with Andhra Pradesh and with all three states.
- **State-level and district-weighted TWFE give the same number here.** The weights are the same pre-period totals used to scale the outcome, and the panel is balanced, so weighted TWFE equals the DiD of the aggregate index.
- **Crowding-out ratio** = −Δprivate / Δpublic. A ratio of 1 means every extra public delivery came out of the private sector.
- **Inference:** unit randomization as in round 6 (1,000 draws, same seed).

## Results (Telangana vs Andhra Pradesh; % of Telangana's pre-period monthly total, 50,838 deliveries)

| | Effect | Deliveries per month | Randomization p |
|---|---|---|---|
| Public | +4.18 | about +2,120 | 0.002 |
| Private | −5.86 | about −2,980 | 0.231 |
| Home | +0.06 | about +30 | 1.000 |
| Total | −1.62 | about −820 | 0.701 |
| **Crowding-out ratio** | **1.40** | | |

- Against all three states: public +4.67 (p 0.001), private −7.08 (p 0.208), total −2.83 (p 0.527); crowding-out ratio 1.51.
- By year (vs Andhra): crowding-out was largest in the first year. Private −9.0, public +4.0 and total −5.3 in July 2017 – March 2018. Total +1.8 in April 2019 – February 2020.

**Reading:**
- The rise in public deliveries is very unlikely to be chance.
- It did **not** come from home births, and it did **not** add recorded deliveries: the total did not rise.
- The point estimate says private deliveries fell by at least as much as public deliveries rose, i.e. **full crowding out of private deliveries**.
- The private and total count changes are noisy (p ≈ 0.2 and 0.7), so the ratio is imprecise. A ratio of 1 cannot be ruled out, and the data do not support a ratio above 1 with any confidence.
- A total that did not rise also argues against the idea that the public increase is only better *recording* of public births. Better recording would have raised total recorded deliveries.

## Checks (`r7_02_check.py`, `results/r7_checks.csv`): 5 of 5 passed
- **C1:** state DiD recomputed from raw counts.
- **C2:** district-weighted estimate recomputed by WLS with explicit dummies.
- **C3:** the four effects add up exactly.
- **C4:** randomization p-values recomputed from the saved draws.
- **C5:** consistent with the round-6 share results.

## Files
- `results/r7_crowding_out.csv`
- `results/r7_by_year.csv`
- `results/r7_ri.csv`
- `results/r7_ri_draws.csv`
- `results/r7_checks.csv`
