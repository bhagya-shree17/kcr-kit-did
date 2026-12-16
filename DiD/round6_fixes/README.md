# Round 6: fixes after the critical review (7 Nov 2026)

Earlier rounds are untouched: rounds 2–5 and `final_check` were checked by SHA-256. In round 1 only `results/baseline_results.xlsx` changed, re-saved by Excel at 04:46 while open. Its CSV is unchanged.

## What was fixed
| Fix | What | Files |
|---|---|---|
| **2. Fill short private gaps** | 21 missing private-delivery values filled with the same district's mean in the same financial year, **on the same side of June 2017** (at least 3 reported months, rounded half up). Covers Khammam (6 months), Medak (5), Mahbubnagar (7), Nellore (1) and Nandurbar (2). Every share outcome is now complete, so all 10 Telangana districts are used everywhere. Private C-sections are not filled. | `r6_01_build_filled.py`, `data/panel_filled.csv`, `data/private_fills.csv`, `data/fill_summary.md` |
| **4. HonestDiD re-benchmark** | Event study also run with October 2016 – March 2017 merged into one bin, so the reorganisation quarter no longer sets the "largest pre-period change". | `r6_02_did_es.py`, `r6_03_honestdid.R` (round-3 script, same settings) |
| **1. Randomization inference** | Headline p-values from (a) time: the June 2017 jump against same-length changes at other dates; (b) units: 1,000 draws of 10 districts of one control state as pseudo-treated. Newey–West kept only as a labelled column (`*_UNRELIABLE`). | `r6_04_randomization.py`, `results/ri_results.csv`, `results/ri_draws.csv` |
| Synthetic DiD on the filled panel | All 10 Telangana districts, 78 donors (round-4 script, same settings). | `r6_05a_sdid_panels.py`, `r6_05_sdid.R` |
| **10–12. Document** | Charts added, inference labelled, private C-section rate moved to an appendix. | `summary/make_summary_v2.py`, `summary/KCR_Kit_DiD_summary_v2.tex/.pdf` |

## How to run
Use the `did` environment for Python. R uses the libraries installed in rounds 3 and 4.
```
cd DiD/round6_fixes
python r6_01_build_filled.py
python r6_02_did_es.py
Rscript r6_03_honestdid.R          # about 8 min per specification; 12 specifications
python r6_04_randomization.py
python r6_05a_sdid_panels.py
Rscript r6_05_sdid.R
python r6_06_figures.py
python r6_07_check.py              # 7 independent checks
```

## Results (Telangana vs Andhra Pradesh unless stated; pp)
**Public share:**

| Estimator | Estimate | Randomization p |
|---|---|---|
| State | **+4.81** | 0.129 (units), 0.08–0.10 (time) |
| District weighted | **+6.62** | **0.026** (units), 0.04–0.10 (time) |
| All three states as control: state | +6.15 | 0.062 |
| All three states as control: district weighted | +7.64 | **0.016** |

- **Private share:** mirror image, −4.9 (state) and −6.75 (district weighted; p = 0.015).
- **Home share:** about 0.
- **Public C-section rate:** +4.47 / +3.81 (p 0.056–0.095 vs Andhra; 0.067–0.166 vs all three states). It rose before the scheme, so it is not robust.

**Event study (filled panel):**
- January–March 2017 is now close to 0 at state level.
- The 2016 quarters are 1.4–5.3 pp below the reference period, so pre-trends remain.
- Merging October 2016 – March 2017 gives that bin −1.9 (state) and −3.4 (district weighted).

**HonestDiD (Mbar, relative magnitudes), quarterly → merged bins:**

| Public share | First quarter | First year | Whole post-period |
|---|---|---|---|
| State | 0.7 → **1.0** | 0.4 → 0.6 | 0.1 → 0.2 |
| District weighted | 0.6 → 0.6 | 0.4 → 0.4 | 0.2 → 0.2 |

The short-run effect survives violations as large as the largest pre-period swing (merged bins, state); the whole-period average does not.

**Synthetic DiD (districts, all donors):**
- Public share **+5.09** (placebo SE 1.65; first year +6.40), up from +3.37 in round 4 once Khammam, Medak and Mahbubnagar are included.
- Andhra as donors: +7.78.
- Control states treated as if they were Telangana: −2.16 / +2.21 / −1.12. Fake December 2016 start: +2.35.

## Checks (`results/r6_checks.md`): 7 of 7 passed
- **F1:** the fill rule re-derived; no reported value changed.
- **F2:** DiD recomputed with my own least squares (1.5e-12).
- **F3:** consistency with round 5's fill variant. The only difference is Nellore's mean of 2730.5, rounded half up here and half to even in round 5; with round-5 rounding the match is exact.
- **F4:** event study = bin-mean differences.
- **F5:** randomization p-values recomputed, and the fast regression equals pyfixest on new random draws.
- **F6:** HonestDiD targets, intervals and endpoint warnings.
- **F7:** synthetic DiD by hand from the weights (32 estimates).
