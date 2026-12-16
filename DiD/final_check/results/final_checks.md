# Final statistical check

12 of 12 checks passed.

| ID | Check | Result | Detail |
|---|---|---|---|
| D1 | raw files unchanged and state copies identical | PASS | 24 files, 0 differ |
| D2 | final/ and analysis/ structure | PASS | final rows 7596, filled home 183, analysis rows 6336 (Telangana 720); problems [] |
| D3 | Telangana 10-district grouping re-derived independently | PASS | 3600 cells, 0 mismatches |
| S1 | state-level DiD point estimates recomputed from scratch (round-2 baseline) | PASS | 8 estimates, largest difference 3.55e-15 pp |
| S3 | Newey-West SEs, own implementation vs saved (state level) | PASS | 8 SEs, largest difference 2.66e-15 |
| S2 | district TWFE recomputed with own weighted least squares (dummy matrices) | PASS | 8 coefficients, largest difference 7.09e-13 pp; two-step NW SE largest difference 8.88e-16 |
| S4 | share identities: public + private + home = 0; institutional = -home | PASS | largest violation 3.69e-15 pp (round-2 baseline, all four models) |
| S5 | event-study coefficients and DiD identity recomputed | PASS | 88 coefficients, largest difference 5.60e-14; identity gap 3.55e-15 |
| S6 | cross-round consistency (round 1 = round-2 Apr 2015 window; round-5 baseline = round 2) | PASS | 48 round-1 estimates, largest difference 1.02e-14; round-5 baseline largest difference 8.88e-16 |
| H1 | HonestDiD targets, original CIs and identified-set bound | PASS | 30 targets; largest estimate diff 5.3e-15, CI diff 9.1e-09; bound violations none |
| P1 | placebo permutation p-values recomputed | PASS | 27 p-values, largest difference 0.0e+00 |
| R1 | synthetic DiD recomputed by hand from package weights (all specs) | PASS | 64 estimates; largest difference vs saved 3.0e-14; effect-curve mean difference 2.1e-14 |
