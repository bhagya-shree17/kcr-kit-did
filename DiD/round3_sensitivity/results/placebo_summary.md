# Placebo-date tests (Telangana vs Andhra Pradesh)

## A. Fake policy dates inside the pre-period (pre-period data only)

| window | outcome | spec | fake dates | significant at 5% (Newey-West) | largest |fake b| (pp) | real b (pp) [t] |
|---|---|---|---|---|---|---|
| apr2016 | public_share | A_balanced_districts | 7 | 4 of 7 | 3.37 | 3.83 [2.76] |
| apr2016 | public_share | B_complete_months | 2 | 0 of 2 | 1.52 | 5.40 [6.91] |
| apr2016 | public_share | district_weighted | 7 | 4 of 7 | 3.45 | 6.54 [5.96] |
| apr2016 | private_share | A_balanced_districts | 7 | 4 of 7 | 2.82 | -3.94 [-3.04] |
| apr2016 | private_share | B_complete_months | 2 | 0 of 2 | 1.22 | -5.33 [-7.49] |
| apr2016 | private_share | district_weighted | 7 | 2 of 7 | 3.01 | -6.64 [-6.43] |
| apr2016 | public_share_of_institutional | A_balanced_districts | 7 | 4 of 7 | 3.14 | 3.89 [2.88] |
| apr2016 | public_share_of_institutional | B_complete_months | 2 | 0 of 2 | 1.37 | 5.36 [7.13] |
| apr2016 | public_share_of_institutional | district_weighted | 7 | 3 of 7 | 3.28 | 6.65 [6.20] |
| apr2016 | public_cs_rate | A_balanced_districts | 7 | 4 of 7 | 3.08 | 4.47 [4.93] |
| apr2016 | public_cs_rate | B_complete_months | 7 | 4 of 7 | 3.08 | 4.47 [4.93] |
| apr2016 | public_cs_rate | district_weighted | 7 | 5 of 7 | 3.07 | 3.81 [4.30] |
| apr2015 | public_cs_rate | A_balanced_districts | 19 | 7 of 19 | 2.28 | 4.28 [5.65] |
| apr2015 | public_cs_rate | B_complete_months | 19 | 7 of 19 | 2.28 | 4.28 [5.65] |
| apr2015 | public_cs_rate | district_weighted | 19 | 7 of 19 | 2.25 | 3.62 [5.02] |

## B. How unusual is the June 2017 jump? (equal windows before/after; no Newey-West)

| window | outcome | spec | L (months) | real jump (pp) | placebo jumps | as large or larger | permutation p (smallest possible) | largest placebo |
|---|---|---|---|---|---|---|---|---|
| apr2015 | public_cs_rate | A_balanced_districts | 6 | 3.28 | 36 (15 pre) | 4 | 0.135 (0.027) | 5.13 |
| apr2015 | public_cs_rate | A_balanced_districts | 12 | 4.89 | 12 (3 pre) | 0 | 0.077 (0.077) | 2.14 |
| apr2015 | public_cs_rate | B_complete_months | 6 | 3.28 | 36 (15 pre) | 4 | 0.135 (0.027) | 5.13 |
| apr2015 | public_cs_rate | B_complete_months | 12 | 4.89 | 12 (3 pre) | 0 | 0.077 (0.077) | 2.14 |
| apr2015 | public_cs_rate | district_weighted | 6 | 2.49 | 36 (15 pre) | 9 | 0.270 (0.027) | 4.89 |
| apr2015 | public_cs_rate | district_weighted | 12 | 3.74 | 12 (3 pre) | 0 | 0.077 (0.077) | 2.25 |
| apr2016 | private_share | A_balanced_districts | 6 | -4.10 | 24 (3 pre) | 6 | 0.280 (0.040) | 6.90 |
| apr2016 | private_share | A_balanced_districts | 12 | -6.75 | 9 (0 pre) | 1 | 0.200 (0.100) | 7.13 |
| apr2016 | private_share | B_complete_months | 12 | -6.44 | 7 (0 pre) | 0 | 0.125 (0.125) | 3.75 |
| apr2016 | private_share | district_weighted | 6 | -5.20 | 24 (3 pre) | 0 | 0.040 (0.040) | 4.50 |
| apr2016 | private_share | district_weighted | 12 | -7.84 | 9 (0 pre) | 0 | 0.100 (0.100) | 3.92 |
| apr2016 | public_cs_rate | A_balanced_districts | 6 | 3.28 | 24 (3 pre) | 4 | 0.200 (0.040) | 5.13 |
| apr2016 | public_cs_rate | A_balanced_districts | 12 | 4.89 | 9 (0 pre) | 0 | 0.100 (0.100) | 2.14 |
| apr2016 | public_cs_rate | B_complete_months | 6 | 3.28 | 24 (3 pre) | 4 | 0.200 (0.040) | 5.13 |
| apr2016 | public_cs_rate | B_complete_months | 12 | 4.89 | 9 (0 pre) | 0 | 0.100 (0.100) | 2.14 |
| apr2016 | public_cs_rate | district_weighted | 6 | 2.45 | 24 (3 pre) | 7 | 0.320 (0.040) | 5.03 |
| apr2016 | public_cs_rate | district_weighted | 12 | 3.81 | 9 (0 pre) | 0 | 0.100 (0.100) | 2.30 |
| apr2016 | public_share | A_balanced_districts | 6 | 3.97 | 24 (3 pre) | 7 | 0.320 (0.040) | 6.91 |
| apr2016 | public_share | A_balanced_districts | 12 | 6.80 | 9 (0 pre) | 2 | 0.300 (0.100) | 7.37 |
| apr2016 | public_share | B_complete_months | 12 | 6.60 | 7 (0 pre) | 0 | 0.125 (0.125) | 3.97 |
| apr2016 | public_share | district_weighted | 6 | 5.07 | 24 (3 pre) | 0 | 0.040 (0.040) | 4.64 |
| apr2016 | public_share | district_weighted | 12 | 7.89 | 9 (0 pre) | 0 | 0.100 (0.100) | 4.16 |
| apr2016 | public_share_of_institutional | A_balanced_districts | 6 | 4.03 | 24 (3 pre) | 6 | 0.280 (0.040) | 6.91 |
| apr2016 | public_share_of_institutional | A_balanced_districts | 12 | 6.80 | 9 (0 pre) | 1 | 0.200 (0.100) | 7.28 |
| apr2016 | public_share_of_institutional | B_complete_months | 12 | 6.54 | 7 (0 pre) | 0 | 0.125 (0.125) | 3.89 |
| apr2016 | public_share_of_institutional | district_weighted | 6 | 5.13 | 24 (3 pre) | 0 | 0.040 (0.040) | 4.60 |
| apr2016 | public_share_of_institutional | district_weighted | 12 | 7.91 | 9 (0 pre) | 0 | 0.100 (0.100) | 4.05 |
