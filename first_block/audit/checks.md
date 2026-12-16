# First block (2014-15 to 2016-17) checks

| # | Check | Status |
|---|---|---|
| 1 | All 12 files parsed fully | PASS |
| 2 | No duplicate state-district_key-month rows | PASS |
| 3 | 12 months per district per fy; expected row counts | PASS |
| 4 | 12 months sum to the file's annual Total (NA treated as missing) | PASS |
| 5 | 3.1.5 = 3.1.1+...+3.1.4 and 2.1.1.c = 2.1.1.a + 2.1.1.b | PASS |
| 6 | public_cs <= public_deliveries and private_cs <= private_deliveries | EXCEPTIONS REPORTED (5) |
| 7 | No negative values | PASS |
| 8 | Telangana reference values | PASS |
| 9 | Shares in 0..1, share sum <= 1, cs rates above 1 reported | PASS (cs rates above 1 reported: 5) |
| 10 | Constructed columns recomputed from saved CSVs | PASS |
| 11 | treatment, post, fy, time_index | PASS |
| 12 | Identical column names, order and types | PASS |
| 13 | 20 random cells re-read from raw files independently | PASS |

## Details

### 1. All 12 files parsed fully

**PASS**

Every file: format detected from first bytes, decoded strictly with its declared charset, every `<tr>` in the raw text parsed into a row, every `<table>` closed, file ends with `</html>`, no row of unexpected width, every row after the header is either a data row or a blank caption row, every district has each of the 11 items (5 output + 6 check items) exactly once with matching code and label, and the SAS title names the expected state and year.

| file | format | enc | sheets | `<tr>` in raw | rows parsed | data rows | caption rows | districts | excluded | non-integer cells (other items) | titles |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2014-2015/Telangana2.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 4522 | 4522 | 4520 | 1 | 10 | 0 | 0 | title state=Telangana; title year=2014-2015 |
| 2015-2016/Telangana.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 14200 | 14200 | 14198 | 1 | 31 | 0 | 0 | title state=Telangana; title year=2015-2016 |
| 2016-2017/Telangana.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 14200 | 14200 | 14198 | 1 | 31 | 0 | 0 | title state=Telangana; title year=2016-2017 |
| 2014-2015/Andhra Pradesh.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 5878 | 5878 | 5876 | 1 | 13 | 0 | 0 | title state=Andhra Pradesh; title year=2014-2015 |
| 2015-2016/Andhra Pradesh.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 5956 | 5956 | 5954 | 1 | 13 | 0 | 0 | title state=Andhra Pradesh; title year=2015-2016 |
| 2016-2017/Andhra Pradesh.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 5956 | 5956 | 5954 | 1 | 13 | 0 | 0 | title state=Andhra Pradesh; title year=2016-2017 |
| 2014-2015/Karnataka.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 13562 | 13562 | 13560 | 1 | 30 | 0 | 0 | title state=Karnataka; title year=2014-2015 |
| 2015-2016/Karnataka.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 13742 | 13742 | 13740 | 1 | 30 | 0 | 0 | title state=Karnataka; title year=2015-2016 |
| 2016-2017/Karnataka.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 13742 | 13742 | 13740 | 1 | 30 | 0 | 0 | title state=Karnataka; title year=2016-2017 |
| 2014-2015/Maharashtra.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 15822 | 15822 | 15820 | 1 | 35 | 0 | 0 | title state=Maharashtra; title year=2014-2015 |
| 2015-2016/Maharashtra.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 16032 | 16032 | 16030 | 1 | 35 | 0 | 0 | title state=Maharashtra; title year=2015-2016 |
| 2016-2017/Maharashtra.xls | html | windows-1252 | Sheet1: HMIS table: header row 1, April at column 5 | 16032 | 16032 | 16030 | 1 | 35 | 0 | 0 | title state=Maharashtra; title year=2016-2017 |


### 2. No duplicate state-district_key-month rows

**PASS**

0 duplicate (state, district_key, month) keys across all four files.

### 3. 12 months per district per fy; expected row counts

**PASS**

| state | rows | expected | difference | districts 2014-15 | 2015-16 | 2016-17 |
|---|---|---|---|---|---|---|
| Telangana | 864 | 864 | +0 | 10 | 31 | 31 |
| Andhra Pradesh | 468 | 468 | +0 | 13 | 13 | 13 |
| Karnataka | 1080 | 1080 | +0 | 30 | 30 | 30 |
| Maharashtra | 1260 | 1260 | +0 | 35 | 35 | 35 |

District-fy groups without exactly the 12 months: 0. Rows outside 2014-04..2017-03: 0.

Note: Telangana's 2014-15 file has 10 districts; its 2015-16 and 2016-17 files have 31. Districts are not mapped or merged, so district_keys are unbalanced across years (e.g. WARANGAL appears only in 2014-15, WARANGAL URBAN / WARANGAL RURAL only in 2015-16 and 2016-17).

### 4. 12 months sum to the file's annual Total (NA treated as missing)

**PASS**

0 mismatches (listed in exceptions.csv; values not changed).

### 5. 3.1.5 = 3.1.1+...+3.1.4 and 2.1.1.c = 2.1.1.a + 2.1.1.b

**PASS**

0 mismatches (listed in exceptions.csv; values not changed).

### 6. public_cs <= public_deliveries and private_cs <= private_deliveries

**EXCEPTIONS REPORTED (5)**

5 district-months where C-sections exceed deliveries (values not changed). Karnataka private_cs: 4, Maharashtra private_cs: 1

### 7. No negative values

**PASS**

Negative values in output count columns: 0. Negative raw values in the 11 items (months and annual Total, after -1 -> NA): 0.

### 8. Telangana reference values

**PASS**

Read back from telangana_2014_17.csv. Adilabad 2014-04 public_cs_rate = 0.1382013201320132 (= 335/2424); 2014-09 = 0.13739376770538245 (= 388/2824). 2014-15 sums: public_deliveries 27724, public_cs 4505, home_deliveries 6595. All listed values match exactly.

### 9. Shares in 0..1, share sum <= 1, cs rates above 1 reported

**PASS (cs rates above 1 reported: 5)**

Shares outside 0..1: 0. public+private > total (exact integer test, equivalent to share sum > 1): 0. Rows where the two stored floating-point shares add to more than 1.0 only through binary rounding: 0 (largest excess 0); not an error, reported for transparency.

C-section rates above 1 (reported, not changed): 5 — Karnataka private_cs_rate: 4, Maharashtra private_cs_rate: 1.

### 10. Constructed columns recomputed from saved CSVs

**PASS**

All 8 constructed columns in all 3672 rows match the recalculation exactly as text, including NA positions.

### 11. treatment, post, fy, time_index

**PASS**

treatment is 1 only for Telangana; post is 0 in every row and equals the general rule (1 from 2017-06); fy matches month; time_index matches month. Formula test: 2014-04->1, 2015-01->10, 2017-03->36, 2017-04->37, 2017-06->39, 2020-03->72; post rule test: 2017-05->0, 2017-06->1.

### 12. Identical column names, order and types

**PASS**

All four headers equal the shared column list; every cell parses as its schema type (integer: digits only; float: decimal with a point; NA allowed).

### 13. 20 random cells re-read from raw files independently

**PASS**

Seed 20140401, 5 cells per state. The independent reader uses regular expressions and its own span grid instead of the HTML parser, span expander, value parser and item extractor used to build the files.

| state | district | month | column | code | CSV | raw (independent) | match |
|---|---|---|---|---|---|---|---|
| Andhra Pradesh | Nellore | 2015-04 | private_cs | 3.2 | 86 | 86 | yes |
| Andhra Pradesh | Chittoor | 2016-03 | public_cs | 3.1.5 | 515 | 515 | yes |
| Andhra Pradesh | Krishna | 2015-05 | private_deliveries | 2.3 | 4598 | 4598 | yes |
| Andhra Pradesh | Vishakapatnam | 2016-10 | public_cs | 3.1.5 | 865 | 865 | yes |
| Andhra Pradesh | Srikakulam | 2016-11 | public_cs | 3.1.5 | 554 | 554 | yes |
| Karnataka | Gadag | 2015-01 | public_cs | 3.1.5 | 92 | 92 | yes |
| Karnataka | Mysore | 2014-09 | public_deliveries | 2.2 | 2471 | 2471 | yes |
| Karnataka | Haveri | 2015-09 | public_deliveries | 2.2 | 1624 | 1624 | yes |
| Karnataka | Chikkaballapur | 2016-02 | public_cs | 3.1.5 | 234 | 234 | yes |
| Karnataka | Gadag | 2016-09 | public_deliveries | 2.2 | 1174 | 1174 | yes |
| Maharashtra | Bid | 2014-12 | public_cs | 3.1.5 | 164 | 164 | yes |
| Maharashtra | Osmanabad | 2015-08 | public_deliveries | 2.2 | 1947 | 1947 | yes |
| Maharashtra | Chandrapur | 2015-11 | public_deliveries | 2.2 | 2669 | 2669 | yes |
| Maharashtra | Bhandara | 2016-05 | private_deliveries | 2.3 | 205 | 205 | yes |
| Maharashtra | Akola | 2016-07 | public_deliveries | 2.2 | 1851 | 1851 | yes |
| Telangana | Karim Nagar | 2014-12 | private_cs | 3.2 | NA | NA | yes |
| Telangana | Mahbubnagar | 2015-08 | private_cs | 3.2 | 2372 | 2372 | yes |
| Telangana | Warangal Urban | 2015-05 | public_deliveries | 2.2 | 1548 | 1548 | yes |
| Telangana | JAYASHANKAR BHUPALPALLY | 2016-11 | public_cs | 3.1.5 | 56 | 56 | yes |
| Telangana | Warangal Urban | 2017-02 | private_deliveries | 2.3 | 1887 | 1887 | yes |


## Notes on rules applied

* Raw label text in label_map.csv is the cell text with surrounding whitespace removed (SAS pads cells with trailing spaces); the text itself is unchanged.
* Category match: rows whose category cell, trimmed, is TOTAL.
* Check items 3.1.1-3.1.4, 2.1.1.a and 2.1.1.b are matched with the same strict code+label rule as the output items; they are only used for check 5 and never used to compute output values.
* Floats are written as the shortest decimal that round-trips exactly (no rounding, no scientific notation).
* Non-district rows: none found in these 12 files (no state-total rows).
