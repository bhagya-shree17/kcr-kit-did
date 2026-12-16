# Analysis panel (Telangana as 10 original districts) checks

Source: final/ (unchanged). Mapping: mapping/telangana_parent_districts.csv. Missing values are empty cells.

## Grouping rule

per original district, variable and month
(count columns only; shares/rates are recalculated from the grouped counts):
  * the "anchor" piece is the district that carries the original name
    (Warangal: WARANGAL in 2014-15, WARANGAL URBAN afterwards). If the anchor
    is empty, the grouped value is empty.
  * another piece that has NO value for that variable in any month of the
    financial year, in 2015-16 or 2016-17 only, is "not separately reported"
    (its cases were recorded under the original-name district) and is skipped.
  * any other empty piece is a real gap: the grouped value is empty.
  * otherwise the grouped value is the sum of the anchor and the reporting pieces.
Home deliveries: final/ already fills missing home deliveries with the district
average (home_deliveries_imputed = 1). A grouped district-month is flagged 1 if
any piece added into its home deliveries was filled. For the skip rule above,
"has no value" means no REPORTED value (filled values do not count).
Missing values are empty cells, as in final/.

| # | Check | Status |
|---|---|---|
| 1 | Mapping covers every Telangana district_key exactly once; 10 original districts; anchors present | PASS |
| 2 | Andhra Pradesh, Karnataka, Maharashtra rows identical to final/ | PASS |
| 3 | Telangana: 10 original districts x 72 months, no duplicates, sorted, 12 months per fy | PASS |
| 4 | Every grouped count equals the sum of its pieces; 2014-15 equals the original district values | PASS |
| 5 | Pieces skipped only in 2015-16/2016-17, only when they never report that variable in the year, never the anchor | PASS |
| 6 | Constructed columns, identifiers and types re-verified on the saved panel | PASS |
| 7 | Excel read back: every cell equals the CSV; Missing summary matches | PASS |

## Details

### 1. Mapping covers every Telangana district_key exactly once; 10 original districts; anchors present

**PASS**

32 district_keys mapped to 10 original districts: Adilabad, Hyderabad, Karim Nagar, Khammam, Mahbubnagar, Medak, Nalgonda, Nizamabad, Ranga Reddy, Warangal. Unmapped keys in data: none; mapped keys not in data: none.

### 2. Andhra Pradesh, Karnataka, Maharashtra rows identical to final/

**PASS**

Andhra Pradesh: 936 rows, Karnataka: 2160 rows, Maharashtra: 2520 rows, cell for cell.

### 3. Telangana: 10 original districts x 72 months, no duplicates, sorted, 12 months per fy

**PASS**

720 rows; districts: Adilabad, Hyderabad, Karim Nagar, Khammam, Mahbubnagar, Medak, Nalgonda, Nizamabad, Ranga Reddy, Warangal.

### 4. Every grouped count equals the sum of its pieces; 2014-15 equals the original district values

**PASS**

3600 district-month-column cells checked against the final/ Telangana file.

### 5. Pieces skipped only in 2015-16/2016-17, only when they never report that variable in the year, never the anchor

**PASS**

Skipped piece-months by year and column:

| fy | column | skipped |
|---|---|---|
| 2015-16 | home_deliveries | 252 |
| 2015-16 | private_cs | 252 |
| 2015-16 | private_deliveries | 252 |
| 2015-16 | public_cs | 252 |
| 2015-16 | public_deliveries | 252 |
| 2016-17 | private_cs | 252 |
| 2016-17 | private_deliveries | 252 |


### 6. Constructed columns, identifiers and types re-verified on the saved panel

**PASS**

6336 rows: shares and rates recalculated from the (grouped) counts match exactly, including empty cells; treatment, post, fy and time_index follow their rules; no duplicate keys.

### 7. Excel read back: every cell equals the CSV; Missing summary matches

**PASS**

120384 cells compared.

## Telangana (10 districts) missing values by year (of 120 district-months)

| fy | public_deliveries | private_deliveries | public_cs | private_cs | home_deliveries | total_deliveries | public_delivery_share | private_delivery_share | public_cs_rate | private_cs_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2014-15 | 0 | 66 | 0 | 65 | 0 | 66 | 66 | 66 | 0 | 66 |
| 2015-16 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 15 |
| 2016-17 | 0 | 11 | 0 | 24 | 0 | 11 | 11 | 11 | 0 | 24 |
| 2017-18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2018-19 | 0 | 0 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 22 |
| 2019-20 | 0 | 7 | 0 | 33 | 0 | 7 | 7 | 7 | 0 | 33 |
