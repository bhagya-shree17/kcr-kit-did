# Final merge (2014-04 to 2020-03) checks

Missing values in the final files are empty cells (CSV: empty field; Excel: blank cell). The block files keep the text NA.

Missing home_deliveries are filled with the same district's average of reported months in the same financial year (all reported months if none that year), rounded half up; rows with no value for any variable are not filled. Filled cells have home_deliveries_imputed = 1 and are listed in home_imputation.csv.

| # | Check | Status |
|---|---|---|
| 1 | All 8 block CSVs present; both blocks ran all checks with none failed | PASS |
| 2 | Both blocks have the shared column list, in order | PASS |
| 3 | Rows = first block + last block; every cell equals its source (NA as empty) except filled home deliveries and the totals/shares calculated from them | PASS |
| 3b | Filled home deliveries re-derived independently from the block files | PASS |
| 4 | No duplicate keys; sorted by district_key and month; 2014-04..2020-03 complete; 12 months per district-fy | PASS |
| 5 | Constructed columns, treatment, post, fy, time_index and types re-verified on the final CSVs | PASS |
| 6 | Excel files read back: every cell equals the CSV; Missing summary matches | PASS |

## Details

### 1. All 8 block CSVs present; both blocks ran all checks with none failed

**PASS**

missing: none; first_block checks listed/stopped/failed: (13, False, 0); last_block: (15, False, 0)

### 2. Both blocks have the shared column list, in order

**PASS**

Headers equal hmis_common.COLUMNS.

### 3. Rows = first block + last block; every cell equals its source (NA as empty) except filled home deliveries and the totals/shares calculated from them

**PASS**

| state | 2014-17 rows | 2017-20 rows | final rows | home deliveries filled | rows/header ok |
|---|---|---|---|---|---|
| Telangana | 864 | 1116 | 1980 | 169 | yes |
| Andhra Pradesh | 468 | 468 | 936 | 0 | yes |
| Karnataka | 1080 | 1080 | 2160 | 0 | yes |
| Maharashtra | 1260 | 1260 | 2520 | 14 | yes |

Every filled cell was empty in the source; no cell contains the text NA.

### 3b. Filled home deliveries re-derived independently from the block files

**PASS**

183 filled values recomputed as round-half-up(sum / count) of the same district's reported home deliveries in the same financial year (all reported months if none that year): all match. Every home value still empty is in a row with no value for any variable.

### 4. No duplicate keys; sorted by district_key and month; 2014-04..2020-03 complete; 12 months per district-fy

**PASS**

duplicates 0; district-fy groups without 12 months 0; unsorted files []; all 72 months and time_index 1..72 present in every state: True.

### 5. Constructed columns, treatment, post, fy, time_index and types re-verified on the final CSVs

**PASS**

Constructed columns recalculated from the saved counts match exactly, including which cells are empty; identifier columns are never empty; treatment, post (0 before 2017-06, 1 from 2017-06), fy and time_index follow their rules; every non-empty cell parses as its type. The only district_key not equal to the plain rule is the approved alias Maharashtra AHMADNAGAR -> AHMEDNAGAR.

### 6. Excel files read back: every cell equals the CSV; Missing summary matches

**PASS**

288648 data cells compared across 4 state workbooks and all_states_2014_20.xlsx: text identical, numbers stored as numbers with identical values, missing values are absent cells (truly blank). The 'Missing summary' sheet holds ROWS / COUNTBLANK / percentage formulas for every column; their stored results equal the counts from the CSVs, and the workbook is set to recalculate on opening.

## Missing values per column (% of rows)

| column | Telangana | Andhra Pradesh | Karnataka | Maharashtra |
|---|---|---|---|---|
| state | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| district | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| district_key | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| fy | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| month | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| public_deliveries | 252 (12.7%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| private_deliveries | 588 (29.7%) | 79 (8.4%) | 0 (0.0%) | 3 (0.1%) |
| public_cs | 252 (12.7%) | 1 (0.1%) | 0 (0.0%) | 0 (0.0%) |
| private_cs | 678 (34.2%) | 152 (16.2%) | 0 (0.0%) | 8 (0.3%) |
| home_deliveries | 252 (12.7%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| total_deliveries | 588 (29.7%) | 79 (8.4%) | 0 (0.0%) | 3 (0.1%) |
| public_delivery_share | 588 (29.7%) | 79 (8.4%) | 0 (0.0%) | 3 (0.1%) |
| private_delivery_share | 588 (29.7%) | 79 (8.4%) | 0 (0.0%) | 3 (0.1%) |
| public_cs_rate | 252 (12.7%) | 1 (0.1%) | 0 (0.0%) | 0 (0.0%) |
| private_cs_rate | 679 (34.3%) | 152 (16.2%) | 1 (0.0%) | 9 (0.4%) |
| treatment | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| post | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| time_index | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| home_deliveries_imputed | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |

## District coverage

110 district_keys; 87 cover all 72 months, 23 cover fewer (no districts were mapped except the approved alias):

| state | district_key | months | first | last |
|---|---|---|---|---|
| Telangana | BHADRADRI KOTHAGUDEM | 60 | 2015-04 | 2020-03 |
| Telangana | JAGITIAL | 60 | 2015-04 | 2020-03 |
| Telangana | JANGOAN | 60 | 2015-04 | 2020-03 |
| Telangana | JAYASHANKAR BHUPALPALLY | 60 | 2015-04 | 2020-03 |
| Telangana | JOGULAMBA GADWAL | 60 | 2015-04 | 2020-03 |
| Telangana | KAMAREDDY | 60 | 2015-04 | 2020-03 |
| Telangana | KOMARAM BHEEM | 60 | 2015-04 | 2020-03 |
| Telangana | MAHABUBABAD | 60 | 2015-04 | 2020-03 |
| Telangana | MANCHERIAL | 60 | 2015-04 | 2020-03 |
| Telangana | MEDCHAL MALKAJGIRI | 60 | 2015-04 | 2020-03 |
| Telangana | NAGARKURNOOL | 60 | 2015-04 | 2020-03 |
| Telangana | NIRMAL | 60 | 2015-04 | 2020-03 |
| Telangana | PEDDAPALLI | 60 | 2015-04 | 2020-03 |
| Telangana | RAJANNA SIRCILLA | 60 | 2015-04 | 2020-03 |
| Telangana | SANGAREDDY | 60 | 2015-04 | 2020-03 |
| Telangana | SIDDIPET | 60 | 2015-04 | 2020-03 |
| Telangana | SURYAPET | 60 | 2015-04 | 2020-03 |
| Telangana | VIKARABAD | 60 | 2015-04 | 2020-03 |
| Telangana | WANAPARTHY | 60 | 2015-04 | 2020-03 |
| Telangana | WARANGAL | 12 | 2014-04 | 2015-03 |
| Telangana | WARANGAL RURAL | 60 | 2015-04 | 2020-03 |
| Telangana | WARANGAL URBAN | 60 | 2015-04 | 2020-03 |
| Telangana | YADADRI BHONAGIRI | 60 | 2015-04 | 2020-03 |
