# Robustness checks: Telangana vs Andhra Pradesh (baseline: pre Apr 2016 - May 2017, post Jul 2017 - Feb 2020)

Coefficient in percentage points, with [Newey-West t]. Baseline reproduces round 2 exactly. Round 3 showed these t-statistics are too optimistic; compare coefficients with the baseline row.

## public_share

| Check | Variant | State B | District weighted | State A |
|---|---|---|---|---|
| 0 baseline | baseline | 5.40 [6.91] | 6.54 [5.99] | 3.83 [2.76] |
| R1 June 2017 in post | june_in_post | 5.34 [6.93] | 6.50 [5.97] | 3.83 [2.80] |
| R2 alternative dates | start_jan2017 | 5.49 [7.13] | 7.12 [6.73] | 4.73 [4.21] |
| R2 alternative dates | drop_octdec2016 | 5.40 [6.91] | 5.60 [6.40] | 3.27 [2.41] |
| R3 control group | controls_KA | 4.27 [3.65] | 5.20 [4.83] | 3.05 [2.13] |
| R3 control group | controls_MH | 9.39 [3.29] | 9.41 [4.78] | 6.98 [3.02] |
| R3 control group | controls_all3 | 7.23 [4.05] | 7.64 [5.81] | 5.27 [3.23] |
| R4 missing data / districts | drop_filled_home | n.e. | 10.08 [5.80] | 10.47 [4.03] |
| R4 missing data / districts | fill_private_gaps | 4.81 [4.64] | 6.62 [6.94] | 4.81 [4.64] |
| R4 missing data / districts | drop_hyderabad | 7.64 [6.48] | 9.34 [6.09] | 6.73 [3.31] |
| R6 shorter post-period | post_to_mar2019 | 6.03 [8.63] | 7.92 [7.69] | 7.91 [6.47] |
| R7 longer pre-period | window_apr2015 | 10.43 [5.82] | 10.27 [6.29] | 6.63 [3.81] |
| R4 leave one Telangana district out | district W: range over 10 districts | 4.69 (without MAHBUBNAGAR) to 9.34 (without HYDERABAD) | | |
| R4 leave one Telangana district out | state A: range over 10 districts | 2.22 (without KARIM NAGAR) to 6.73 (without HYDERABAD) | | |

## private_share

| Check | Variant | State B | District weighted | State A |
|---|---|---|---|---|
| 0 baseline | baseline | -5.33 [-7.49] | -6.64 [-6.45] | -3.94 [-3.04] |
| R1 June 2017 in post | june_in_post | -5.25 [-7.53] | -6.59 [-6.41] | -3.93 [-3.08] |
| R2 alternative dates | start_jan2017 | -5.23 [-7.03] | -6.99 [-6.43] | -4.58 [-4.16] |
| R2 alternative dates | drop_octdec2016 | -5.33 [-7.49] | -5.71 [-7.25] | -3.40 [-2.72] |
| R3 control group | controls_KA | -3.67 [-3.26] | -4.74 [-4.50] | -2.59 [-1.85] |
| R3 control group | controls_MH | -8.69 [-3.17] | -8.83 [-4.76] | -6.38 [-2.91] |
| R3 control group | controls_all3 | -6.70 [-3.98] | -7.24 [-5.99] | -4.85 [-3.17] |
| R4 missing data / districts | drop_filled_home | n.e. | -9.93 [-6.12] | -10.05 [-4.20] |
| R4 missing data / districts | fill_private_gaps | -4.90 [-5.15] | -6.75 [-7.52] | -4.90 [-5.15] |
| R4 missing data / districts | drop_hyderabad | -7.41 [-6.95] | -9.30 [-6.41] | -6.64 [-3.49] |
| R6 shorter post-period | post_to_mar2019 | -5.89 [-9.12] | -7.91 [-7.94] | -7.73 [-6.94] |
| R7 longer pre-period | window_apr2015 | -10.34 [-5.86] | -10.39 [-6.50] | -6.71 [-4.01] |

## public_cs_rate

| Check | Variant | State B | District weighted | State A |
|---|---|---|---|---|
| 0 baseline | baseline | 4.47 [4.93] | 3.81 [4.30] | 4.47 [4.93] |
| R1 June 2017 in post | june_in_post | 4.47 [4.98] | 3.82 [4.38] | 4.47 [4.98] |
| R2 alternative dates | start_jan2017 | 5.24 [8.44] | 4.65 [8.07] | 5.24 [8.44] |
| R2 alternative dates | drop_octdec2016 | 4.09 [4.53] | 3.48 [3.88] | 4.09 [4.53] |
| R3 control group | controls_KA | 2.70 [3.60] | 2.10 [2.21] | 2.70 [3.60] |
| R3 control group | controls_MH | 2.30 [2.80] | 1.81 [1.76] | 2.30 [2.80] |
| R3 control group | controls_all3 | 2.79 [3.72] | 2.25 [2.35] | 2.79 [3.72] |
| R4 missing data / districts | drop_filled_home | 4.47 [4.93] | 3.81 [4.30] | 4.47 [4.93] |
| R4 missing data / districts | fill_private_gaps | 4.47 [4.93] | 3.81 [4.30] | 4.47 [4.93] |
| R4 missing data / districts | drop_hyderabad | 5.02 [5.03] | 4.21 [4.34] | 5.02 [5.03] |
| R6 shorter post-period | post_to_mar2019 | 5.29 [6.84] | 4.59 [5.91] | 5.29 [6.84] |
| R7 longer pre-period | window_apr2015 | 4.28 [5.65] | 3.62 [5.02] | 4.28 [5.65] |
| R4 leave one Telangana district out | district W: range over 10 districts | 3.32 (without MAHBUBNAGAR) to 4.21 (without HYDERABAD) | | |
| R4 leave one Telangana district out | state A: range over 10 districts | 3.94 (without KARIM NAGAR) to 5.02 (without HYDERABAD) | | |

## Alternative outcome definitions (baseline sample)

| Outcome | State B | District weighted | State A |
|---|---|---|---|
| public_share_of_institutional | 5.36 [7.13] | 6.65 [6.23] | 3.89 [2.88] |
| public_cs_per_100_deliveries | 4.64 [8.12] | 4.63 [5.46] | 3.47 [3.70] |
| log_public_to_private | 21.59 [7.18] | 27.46 [5.27] | 15.63 [2.88] |
