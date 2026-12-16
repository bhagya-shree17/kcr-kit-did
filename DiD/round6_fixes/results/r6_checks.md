# Round-6 checks: 7 of 7 passed

| ID | Check | Result | Detail |
|---|---|---|---|
| F1 | fill rule re-derived; reported values untouched | PASS | 21 filled cells, 0 wrong; 0 reported values changed |
| F2 | filled-panel DiD recomputed (own aggregation and own WLS) | PASS | 12 estimates, largest difference 1.5e-12 pp |
| F3 | cross-round consistency (round 5 fill variant, after applying its half-to-even rounding; round-2 public C-section rate) | PASS | 1 filled mean ends in .5 (Nellore 2017-18: 2730.5 -> 2731 here, 2730 in round 5); with round-5 rounding the largest difference is 1.4e-13 pp; public C-section rate difference 0.0e+00 pp |
| F4 | event-study coefficients = bin-mean gap differences (both schemes) | PASS | 310 coefficients, largest difference 6.6e-14 |
| F5 | randomization p-values recomputed; fast TWFE = pyfixest on fresh draws | PASS | 12 p-values, largest difference 0.0e+00; fast vs pyfixest 2.2e-16 |
| F6 | HonestDiD (round 6) targets, original CIs, open endpoints above breakdowns | PASS | 36 targets; estimate diff 5.3e-15, CI diff 9.0e-09; open-endpoint rows at/below breakdown 0 |
| F7 | synthetic DiD (round 6) recomputed by hand from weights | PASS | 32 estimates, largest difference 1.6e-14 |
