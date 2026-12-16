# Last block (2017-18 to 2019-20) checks

| # | Check | Status |
|---|---|---|
| 1 | All 12 files parsed fully | PASS |
| 2 | April..March plus Total, each with the five measure columns | PASS |
| 3 | No duplicate state-district_key-month rows | PASS |
| 4 | 12 months per district per fy; expected row counts | PASS |
| 5 | 2.2 and 3.1: Total = Public + Private and Total = Urban + Rural | PASS |
| 6 | 12 months sum to the annual Total (2.2/3.1 Public and Private; 2.1.1.a/b Total) | PASS |
| 7 | public_cs <= public_deliveries and private_cs <= private_deliveries | EXCEPTIONS REPORTED (4) |
| 8 | No negative values | PASS |
| 9 | Telangana reference values | PASS |
| 10 | Shares in 0..1, share sum <= 1, cs rates above 1 reported | PASS (cs rates above 1 reported: 4) |
| 11 | Constructed columns recomputed from saved CSVs | PASS |
| 12 | treatment, post, time_index, fy | PASS |
| 13 | Columns, order, types and missing text match first_block schema | PASS |
| 14 | Merge readiness | PASS |
| 15 | 20 random cells re-read independently | PASS |

## Details

### 1. All 12 files parsed fully

**PASS**

Each file streamed once: format from first bytes; HTML decoded strictly with its declared charset, every `<tr>` in the raw bytes parsed into a row, every `<table>` closed, file ends with `</html>`; xlsx zip CRCs tested and every `<row>` read. Every row after the header is a data row or a blank caption/footnote row; every district has 2.2, 3.1, 2.1.1.a and 2.1.1.b exactly once with matching code and label; the report title names the expected state and year.

| file | format | sheets | rows read | `<tr>` raw / parsed | tables open/close | ends `</html>` | data rows | caption/footnote rows | districts | non-integer cells (other items) | titles |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2017-2018/Telangana.xlsx | zip_xlsx | Sheet1 | 16626 | n/a (xlsx, zip CRC tested) | dimension A1:BQ16626 | n/a | 16616 | 3 | 31 | 0 | state=Telangana; year=2017-2018 |
| 2017-2018/Andhra Pradesh.xls | html | Sheet1 | 6971 | 6971 / 6971 | 1/1 | True | 6968 | 1 | 13 | 0 | year=2017-2018 |
| 2017-2018/Karnataka.xls | html | Sheet1 | 16083 | 16083 / 16083 | 1/1 | True | 16080 | 1 | 30 | 0 | year=2017-2018 |
| 2017-2018/Maharashtra.xls | html | Sheet1 | 18763 | 18763 / 18763 | 1/1 | True | 18760 | 1 | 35 | 0 | year=2017-2018 |
| 2018-2019/Telangana.xls | html | Sheet1 | 16619 | 16619 / 16619 | 1/1 | True | 16616 | 1 | 31 | 0 | year=2018-2019 |
| 2018-2019/Andhra Pradesh.xls | html | Sheet1 | 6971 | 6971 / 6971 | 1/1 | True | 6968 | 1 | 13 | 0 | year=2018-2019 |
| 2018-2019/Karnataka.xls | html | Sheet1 | 16083 | 16083 / 16083 | 1/1 | True | 16080 | 1 | 30 | 0 | year=2018-2019 |
| 2018-2019/Maharashtra.xls | html | Sheet1 | 18763 | 18763 / 18763 | 1/1 | True | 18760 | 1 | 35 | 0 | year=2018-2019 |
| 2019-2020/Telangana.xls | html | Sheet1 | 16619 | 16619 / 16619 | 1/1 | True | 16616 | 1 | 31 | 0 | year=2019-2020 |
| 2019-2020/Andhra Pradesh.xls | html | Sheet1 | 6971 | 6971 / 6971 | 1/1 | True | 6968 | 1 | 13 | 0 | year=2019-2020 |
| 2019-2020/Karnataka.xls | html | Sheet1 | 16083 | 16083 / 16083 | 1/1 | True | 16080 | 1 | 30 | 0 | year=2019-2020 |
| 2019-2020/Maharashtra.xls | html | Sheet1 | 18763 | 18763 / 18763 | 1/1 | True | 18760 | 1 | 35 | 0 | year=2019-2020 |

Item codes with surrounding apostrophes stripped (--allow-quoted-codes): 58424.


### 2. April..March plus Total, each with the five measure columns

**PASS**

In every file the month row holds April..March and Total in order and the row below holds, for each of the 13 groups, exactly: Total [(A+B) or (C+D)], Public [A], Private [B], Urban [C], Rural [D]. Columns were located from header text. For the xlsx file each month name is merged across exactly its five measure columns. Header rows per file are in format_report.csv.

### 3. No duplicate state-district_key-month rows

**PASS**

0 duplicate keys across the four files.

### 4. 12 months per district per fy; expected row counts

**PASS**

| state | rows | expected | difference | districts 2017-18 | 2018-19 | 2019-20 |
|---|---|---|---|---|---|---|
| Telangana | 1116 | 1116 | +0 | 31 | 31 | 31 |
| Andhra Pradesh | 468 | 468 | +0 | 13 | 13 | 13 |
| Karnataka | 1080 | 1080 | +0 | 30 | 30 | 30 |
| Maharashtra | 1260 | 1260 | +0 | 35 | 35 | 35 |

District-fy groups without exactly 12 months: 0. Rows outside 2017-04..2020-03: 0. March 2020 kept.

### 5. 2.2 and 3.1: Total = Public + Private and Total = Urban + Rural

**PASS**

Tested for all 12 months and the annual Total group, NA treated as missing. 0 mismatches (in exceptions.csv; values not changed).

### 6. 12 months sum to the annual Total (2.2/3.1 Public and Private; 2.1.1.a/b Total)

**PASS**

NA treated as missing. 0 mismatches (in exceptions.csv; values not changed).

### 7. public_cs <= public_deliveries and private_cs <= private_deliveries

**EXCEPTIONS REPORTED (4)**

4 district-months where C-sections exceed deliveries (values not changed). Telangana private_cs: 2, Telangana public_cs: 2

### 8. No negative values

**PASS**

Negative values in output count columns: 0. Negative raw values in the four items (all 13 groups x 5 measures, after -1 -> NA): 0.

### 9. Telangana reference values

**PASS**

Read back from telangana_2017_20.csv. Sums 2017-04..2018-03: Adilabad public_deliveries 11415; Adilabad private_deliveries 2018; Adilabad public_cs 3033; Adilabad private_cs 1269; Hyderabad public_deliveries 60990; Hyderabad private_deliveries 52982; Hyderabad public_cs 24437; Hyderabad private_cs 35551. Adilabad 2017-04 public_delivery_share=0.8274725274725274, private_delivery_share=0.16703296703296702, public_cs_rate=0.25630810092961487, private_cs_rate=0.45394736842105265. All listed values match exactly.

### 10. Shares in 0..1, share sum <= 1, cs rates above 1 reported

**PASS (cs rates above 1 reported: 4)**

Shares outside 0..1: 0. public+private > total (exact integer test): 0. Rows where the two stored floating-point shares add to more than 1.0 only through binary rounding: 0 (largest excess 0); not an error.

C-section rates above 1 (reported, not changed): 4 — Telangana private_cs_rate: 2, Telangana public_cs_rate: 2.

### 11. Constructed columns recomputed from saved CSVs

**PASS**

All constructed columns in all 3924 rows match the recalculation exactly as text, including NA positions (NA input or zero denominator gives NA).

### 12. treatment, post, time_index, fy

**PASS**

treatment is 1 only for Telangana; post is 0 for 2017-04 and 2017-05 and 1 from 2017-06; time_index runs 37..72 with every value present and matches month; every fy matches its month.

### 13. Columns, order, types and missing text match first_block schema

**PASS**

Headers of all four last-block and all four first-block CSVs equal the 18 names in first_block/audit/schema.csv in order; every value parses as the type listed there; missing text is NA.

### 14. Merge readiness

**PASS**

Months in both blocks: 0. first block time_index 1..36, last block 37..72. Unmatched district_keys between 2016-17 and 2017-18 (district_match.csv, not fixed): 0

### 15. 20 random cells re-read independently

**PASS**

Seed 20170401, 5 cells per state. The independent reader tokenises the raw HTML / xlsx XML with regular expressions, places spans itself and parses values itself; it shares no reader, header, mapping or value code with the build.

| state | district | month | column | source | CSV | raw (independent) | match |
|---|---|---|---|---|---|---|---|
| Andhra Pradesh | Chittoor | 2018-08 | public_deliveries | 2.2 Public [A] | 2870 | 2870 | yes |
| Andhra Pradesh | East Godavari | 2020-01 | private_cs | 3.1 Private [B] | 1966 | 1966 | yes |
| Andhra Pradesh | Kurnool | 2018-06 | private_deliveries | 2.2 Private [B] | 2902 | 2902 | yes |
| Andhra Pradesh | West Godavari | 2018-01 | private_cs | 3.1 Private [B] | 1348 | 1348 | yes |
| Andhra Pradesh | West Godavari | 2018-12 | home_deliveries | 2.1.1.a Total [(A+B) or (C+D)] + 2.1.1.b Total [(A+B) or (C+D)] | 0 | 0 | yes |
| Karnataka | Belgaum | 2018-09 | public_cs | 3.1 Public [A] | 644 | 644 | yes |
| Karnataka | Bidar | 2019-10 | public_deliveries | 2.2 Public [A] | 1895 | 1895 | yes |
| Karnataka | Chitradurga | 2018-02 | private_cs | 3.1 Private [B] | 193 | 193 | yes |
| Karnataka | Dharwad | 2017-05 | home_deliveries | 2.1.1.a Total [(A+B) or (C+D)] + 2.1.1.b Total [(A+B) or (C+D)] | 0 | 0 | yes |
| Karnataka | Uttara Kannada | 2017-11 | private_cs | 3.1 Private [B] | 270 | 270 | yes |
| Maharashtra | Jalna | 2017-07 | private_cs | 3.1 Private [B] | 212 | 212 | yes |
| Maharashtra | Latur | 2020-03 | home_deliveries | 2.1.1.a Total [(A+B) or (C+D)] + 2.1.1.b Total [(A+B) or (C+D)] | 1 | 1 | yes |
| Maharashtra | Nanded | 2019-09 | private_deliveries | 2.2 Private [B] | 1606 | 1606 | yes |
| Maharashtra | Osmanabad | 2020-01 | home_deliveries | 2.1.1.a Total [(A+B) or (C+D)] + 2.1.1.b Total [(A+B) or (C+D)] | 2 | 2 | yes |
| Maharashtra | Yavatmal | 2019-04 | private_cs | 3.1 Private [B] | 142 | 142 | yes |
| Telangana | JOGULAMBA GADWAL | 2019-02 | private_cs | 3.1 Private [B] | 168 | 168 | yes |
| Telangana | Karim Nagar | 2017-07 | private_deliveries | 2.2 Private [B] | 939 | 939 | yes |
| Telangana | RAJANNA SIRCILLA | 2018-11 | home_deliveries | 2.1.1.a Total [(A+B) or (C+D)] + 2.1.1.b Total [(A+B) or (C+D)] | 1 | 1 | yes |
| Telangana | SIDDIPET | 2018-07 | private_deliveries | 2.2 Private [B] | 338 | 338 | yes |
| Telangana | WARANGAL RURAL | 2019-07 | private_deliveries | 2.2 Private [B] | 742 | 742 | yes |


## Notes on rules applied

* Shared rules (months, NA, district_key, constructed variables, column order, CSV writing) come from hmis_common.py, unchanged.
* district_key aliases (approved by the user): Maharashtra AHMADNAGAR -> AHMEDNAGAR. The district column keeps the file's spelling; see district_key_aliases.csv.
* home_deliveries = 2.1.1.a + 2.1.1.b from the Total [(A+B) or (C+D)] column; NA if either is NA.
* Urban [C] and Rural [D] are read only for check 5; never output.
* Codes stored as xlsx numbers (e.g. 2.2000000000000002) are read as their shortest text (2.2).
* --allow-quoted-codes was ON: codes written as '2.2' (2019-20 files) were matched as 2.2.
* raw_label in label_map.csv is the cell text with surrounding whitespace removed.
* Caption/footnote rows (no code, no category, no values) skipped: District; ████ Grey Box indicates that data for this item can not be cumulated.
