# Round 4: Synthetic difference-in-differences (7 Nov 2026)

Earlier rounds are untouched. Panels are built from `analysis/analysis_panel_2014_20.csv`.

## How to run
```
cd DiD/round4_sdid
python r4_01_build_panel.py   # balanced panels
Rscript r4_02_sdid.R                                                     # about 16 minutes
python r4_03_figures.py
```
- **Software:** `synthdid` 0.0.9, the authors' R package from GitHub (not on CRAN), in the project-local library `rlib/`.
- **Validated** on the package's California Proposition 99 example: SDID −15.60, synthetic control −19.62, DiD −27.35, matching the published values.

| File | Contents |
|---|---|
| `data/panel_<window>_<outcome>_<districts|aggregate>.csv` | Balanced panels. |
| `data/coverage.csv` | Districts kept and dropped per outcome. |
| `results/sdid_results.csv` | One row per window × outcome × treated representation × donor pool. Includes SDID, synthetic control, DiD, placebo SE, first-quarter and first-year averages, pre-period fit, and the largest donor and time weights. |
| `results/sdid_effect_curves.csv` | Effect for every post-policy month. |
| `results/sdid_unit_weights.csv` | All donor weights. |
| `results/sdid_paths.csv` | Telangana and synthetic paths, for the charts. |
| `results/sdid_placebo_checks.csv` | State placebos and the time placebo. |
| `figures/sdid_paths_*.png` | Telangana vs synthetic over time. |
| `figures/sdid_effects_*.png` | Monthly effects by donor pool. |

## Design
- **Method:** synthetic DiD chooses **donor weights** so the weighted control districts move in parallel with Telangana before June 2017, and **time weights** that emphasise the pre-policy months most like the post-period. It then takes a DiD on the weighted data.
- **Treated:** the Telangana original districts with complete data. Two versions:
  - **districts:** each district is a treated unit, averaged equally (the unweighted district estimand);
  - **aggregate:** one delivery-weighted Telangana unit (close to the state-level estimand).
- **Donor pools:**
  - all three control states (78 districts; 76 for the delivery shares, where Nellore and Nandurbar have gaps);
  - Andhra Pradesh, Karnataka or Maharashtra alone.
- **Windows:**
  - **baseline:** pre-period April 2016 – May 2017 (14 months), post-period July 2017 – February 2020 (32 months), June 2017 excluded;
  - **April 2015 start:** for the C-section rates only.
- **Balanced panel, no filling:**
  - delivery shares use 7 Telangana districts (Khammam, Mahbubnagar and Medak have gaps);
  - the public C-section rate uses all 10;
  - the private C-section rate uses only 3 (not informative).
- **Inference:** placebo standard errors (200 replications). Control districts are repeatedly given Telangana's treatment.
  - This treats districts as exchangeable, so it **ignores Telangana-wide shocks**; read it as a lower bound on uncertainty.
  - For the aggregate version, the placebos are single districts, which are far noisier than an aggregate. Their standard errors (about 3–6 pp) are not informative.
- **Extra checks** (districts, all donors):
  - **state placebos:** each control state's districts treated as if they were Telangana;
  - **time placebo:** pre-period data only, fake start December 2016.

## Checks (all passed)
- **Package validated** against its published example.
- **Synthetic DiD by hand** from the package's own donor and time weights, using the formula (treated post-mean − time-weighted treated pre-mean) − (same for the weighted donors):

| Specification | Package | By hand |
|---|---|---|
| Public share, districts | 3.365299 | 3.365299 |
| Public C-section rate | 1.086727 | 1.086727 |
| Public share, aggregate | 1.244053 | 1.244053 |

- **Effect curve:** the monthly effects average to the reported estimate in all 64 specifications (largest difference 2e-14).
- **Balanced panels:** every unit has every month, with no missing values.

## Results (baseline window)
Estimates in pp; placebo SE in brackets for the district version.

| Outcome | Donors | SDID, districts (all post) [SE] | SDID, districts, first year | SDID, aggregate (all post) | SDID, aggregate, first year | Synthetic control (districts) | DiD (districts, same package) |
|---|---|---|---|---|---|---|---|
| Public share | all 3 | 3.37 [2.09] | 6.21 | 1.24 | 4.10 | 5.12 | 7.48 |
| Public share | Andhra | 6.40 [2.98] | 9.28 | 4.08 | 6.92 | 6.13 | 7.22 |
| Public share | Karnataka | 3.85 [2.20] | 8.19 | 1.07 | 5.33 | 7.08 | 5.52 |
| Public share | Maharashtra | 4.05 [2.51] | 5.36 | 2.18 | 3.46 | 7.03 | 9.30 |
| Private share | all 3 | −3.33 [2.17] | −6.25 | −1.20 | −4.12 | −3.67 | −7.01 |
| Private share | Andhra | −6.17 [3.17] | −8.96 | −3.93 | −6.68 | −6.21 | −7.20 |
| Public C-section rate | all 3 | 1.09 [1.09] | 1.44 | 0.95 | 1.49 | 0.83 | 2.21 |
| Public C-section rate | Andhra | 2.59 [1.64] | 2.91 | 2.84 | 3.30 | 2.89 | 3.81 |
| Home share | all 3 / Andhra | 0.15 [0.19] / 0.55 [0.56] | — | 0.14 / 0.59 | — | — | — |

**Diagnostics:**
- **Pre-period fit:** root-mean-square gap of 1.2–2.9 pp.
- **Donor weights are spread out:** the effective number of donors is about 50 of 76 for all donors, so synthetic DiD reweights only mildly.
- **Time weights are concentrated on April–May 2017** (0.43–0.49 on April 2017 for most donor pools), the months right before the policy. By then Telangana's pre-policy rise had already happened, so synthetic DiD compares the post-period with an already-raised baseline. That makes it **conservative**: estimates are smaller than the plain DiD.

**Extra checks (public share, districts, all donors):**

| Check | Estimate |
|---|---|
| Telangana (real) | +3.37 |
| Andhra treated as if it were Telangana | −1.57 |
| Karnataka treated as if it were Telangana | **+2.09** |
| Maharashtra treated as if it were Telangana | −1.12 |
| Fake December 2016 start (pre-period only) | **+2.55** |

For the public C-section rate: state placebos −1.12, +0.38, +0.72; time placebo **+2.09**, larger than Telangana's real +1.09.

## Reading
**Estimated findings:**
- **Public share, first year:** synthetic DiD confirms a **positive shift towards public hospitals in the first year after July 2017**: +5 to +9 pp at district level and +3.5 to +7 pp delivery-weighted, for every donor pool, mirrored in the private share. The paths chart shows Telangana about 7–8 pp above its synthetic comparison through 2017–18, back to the synthetic level by 2019.
- **Public share, whole period:** averaging over July 2017 – February 2020 gives smaller and less certain effects: +1.1 to +6.4 pp, placebo t about 1.6–2.2 at district level.
- **Not clearly exceptional:** a fake December 2016 start and Karnataka as a pseudo-treated state both give +2 to +2.6 pp.
- **Public C-section rate:** not robust. Synthetic DiD gives +0.9 to +2.8 pp (DiD with Andhra gave +4.5), never clearly different from zero, and the fake December 2016 date gives more than the real one. The rise in Telangana's public C-section rate began before the scheme.
- **Home share:** no effect.

**Methodological notes:**
- With one treated state, no unit-level placebo standard error captures Telangana-wide shocks. These standard errors and the round-3 permutation p-values are the best available, and both are limited.
- The private C-section rate rests on 3 Telangana districts and isn't interpretable.
