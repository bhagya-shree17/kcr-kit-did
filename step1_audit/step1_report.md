# Step 1: Data inventory and preliminary audit

Scope: HMIS district-month data, April 2014 to March 2020, for Telangana (treated) and Andhra Pradesh, Karnataka and Maharashtra (controls). Variables: `public_deliveries`, `private_deliveries`, `public_cs`, `private_cs`, `home_deliveries`.

Audited dataset: `final/<state>_2014_20.csv`, with districts exactly as reported in the HMIS files (Telangana has 31 districts from 2015-16). No regressions were run, no treatment effects were built, and no value was changed or filled. Missing values stay missing and are never set to zero.

All tables are in `step1_audit/step1_audit.xlsx` (one sheet each) and as CSVs in the same folder. They were produced by `step1_audit.py`.

---

## 1. Raw data organised by state

Each raw file was copied into `data_by_state/<State>/` as `<fy>_<original name>`:
- 24 files (4 states × 6 years).
- Every copy is byte-identical to its original (SHA-256 checked twice, with two different tools).
- The copies are read-only.
- The original year folders are untouched. The build scripts still read from them.

| State | Role | Files | Format |
|---|---|---|---|
| Telangana | treated | 6 | 5 HTML saved as .xls; 2017-18 is a real .xlsx |
| Andhra Pradesh | control | 6 | 6 HTML saved as .xls |
| Karnataka | control | 6 | 6 HTML saved as .xls |
| Maharashtra | control | 6 | 6 HTML saved as .xls |

**HMIS format:**
- 2014-15 to 2016-17: one value per month.
- 2017-18 to 2019-20: the revised format, with Total, Public, Private, Urban and Rural for each month.

The item mapping for each format is documented in `first_block/audit/label_map.csv` and `last_block/audit/label_map.csv`. File names, sizes and hashes are in the sheet **raw_files**.

## 2. Data inventory

Districts with at least one value, with districts in the file in brackets where different:

| State | 2014-15 | 2015-16 | 2016-17 | 2017-18 | 2018-19 | 2019-20 | District-months | Months |
|---|---|---|---|---|---|---|---|---|
| Telangana | 10 | 10 (31) | 31 | 31 | 31 | 31 | 1,980 | 72 |
| Andhra Pradesh | 13 | 13 | 13 | 13 | 13 | 13 | 936 | 72 |
| Karnataka | 30 | 30 | 30 | 30 | 30 | 30 | 2,160 | 72 |
| Maharashtra | 35 | 35 | 35 | 35 | 35 | 35 | 2,520 | 72 |

The sheet **inventory** gives, per state and year: the file, its format, district counts, the first and last month, and the percentage of district-months reporting each variable.

## 3. Structure checks

| Question | Answer |
|---|---|
| One observation = one district in one month? | Yes. No duplicate state–district–month rows in any state. |
| All four states represented? | Yes, each with all 72 months (2014-04 to 2020-03). |
| Months consistently formatted? | Yes. Every month is `YYYY-MM`, and every `fy` matches its month. |
| District names consistent across files? | Yes for Andhra Pradesh and Karnataka. Maharashtra has one spelling change: Ahmednagar (2014-17) / Ahmadnagar (2017-20), joined under one `district_key`. Telangana changes from 10 to 31 districts because of the October 2016 reorganisation. The new districts appear in capital letters, the original ten in title case. Full list: sheet **district_names**. |
| Duplicate district-month observations? | None. |
| All five variables available in every state? | Yes. The five items are found once per district in every one of the 24 files, with matching item codes and labels. |
| Months or districts with no observations? | No month is empty in any state. 252 Telangana district-months have no value for any variable: the 21 new districts in 2015-16, which are listed in the file but have no data that year. Every other row has at least one value. |

## 4. Missing values and zeros

Missing means the cell is empty. Zero means HMIS reported 0. They are counted separately.

| State | Variable | Missing | Missing % | Zero | Zero % |
|---|---|---|---|---|---|
| Telangana | public_deliveries | 252 | 12.7 | 0 | 0.0 |
| | private_deliveries | 588 | 29.7 | 0 | 0.0 |
| | public_cs | 252 | 12.7 | 33 | 1.7 |
| | private_cs | 678 | 34.2 | 3 | 0.2 |
| | home_deliveries | 421 | 21.3 | 782 | 39.5 |
| Andhra Pradesh | public_deliveries | 0 | 0.0 | 0 | 0.0 |
| | private_deliveries | 79 | 8.4 | 0 | 0.0 |
| | public_cs | 1 | 0.1 | 0 | 0.0 |
| | private_cs | 152 | 16.2 | 3 | 0.3 |
| | home_deliveries | 0 | 0.0 | 113 | 12.1 |
| Karnataka | public_deliveries | 0 | 0.0 | 0 | 0.0 |
| | private_deliveries | 0 | 0.0 | 1 | 0.0 |
| | public_cs | 0 | 0.0 | 0 | 0.0 |
| | private_cs | 0 | 0.0 | 3 | 0.1 |
| | home_deliveries | 0 | 0.0 | 427 | 19.8 |
| Maharashtra | public_deliveries | 0 | 0.0 | 0 | 0.0 |
| | private_deliveries | 3 | 0.1 | 0 | 0.0 |
| | public_cs | 0 | 0.0 | 31 | 1.2 |
| | private_cs | 8 | 0.3 | 71 | 2.8 |
| | home_deliveries | 14 | 0.6 | 336 | 13.3 |

The by-year breakdown is in sheet **missing_report**.

**Where the missing values are:**
- **Telangana 2015-16:** the 21 new districts have no data at all (252 district-months for every variable).
- **Telangana 2016-17 private data:** missing for the 21 new districts. Their private cases were recorded under the original-name districts until March 2017.
- **2014-15 private data, in both Telangana and Andhra Pradesh:** whole districts report nothing for the year.
  - Telangana: Adilabad, Hyderabad, Karim Nagar and Mahbubnagar, plus parts of Medak and Ranga Reddy.
  - Andhra Pradesh: 7 of 13 districts (Anantapur, Chittoor, East Godavari, Kurnool, Prakasam, Srikakulam, plus Krishna for 6 months); West Godavari's private C-sections are missing until March 2016.
  - This is the first year after the two states were separated (June 2014).
- **Hyderabad:** no private C-sections before April 2017 (36 months). Home deliveries are missing before August 2017, for 9 months in 2018, and from February 2019 to the end. Hyderabad is Telangana's largest private-sector district.
- **Home deliveries in Medak, Sangareddy and Siddipet:** repeated multi-month gaps in every year.
- **Control states with district-level gaps:** Guntur private C-sections are missing from December 2017 to the end (28 months), and Nellore private C-sections are missing from June 2017 to March 2018. Maharashtra has only small gaps (Brihan Mumbai home deliveries in 2015-17, Parbhani private C-sections in late 2017).

The full start/stop/gap list is in sheet **reporting_changes**. Split-related episodes are tagged and treated as not to be investigated, as instructed.

**Zeros:**
- Most zeros are in home deliveries (782 in Telangana, 427 in Karnataka, 336 in Maharashtra, 113 in Andhra Pradesh). Districts with near-universal institutional delivery plausibly report zero.
- Komaram Bheem reports 0 public C-sections in 32 months. It is a district with very low levels, so this is plausibly true.
- 70 zeros are suspicious: the district's median over all months is 20 or more. These are listed in sheet **zeros** and summarised in section 6.

### 4a. Home deliveries filled with district averages (decision of 6 November 2026)

**Rule.** A missing `home_deliveries` value in `final/` and `analysis/` is filled with the same district's average of reported home deliveries in the same financial year. If the district reported none that year, the average of all its reported months is used. Averages are rounded to a whole number (halves up). Rows with no value for any variable (the 21 new Telangana districts in 2015-16) are not filled. Filled cells have `home_deliveries_imputed = 1`. Every filled cell is listed in sheet **home_imputation**, with the months averaged.

**This audit still describes reported values.** The missing counts in the table above, the zeros, the unusual observations and the reporting changes all treat filled values as missing, because they are not HMIS reports. Sheet **missing_report** shows both: `missing_as_reported`, `filled_by_home_imputation` and `missing_after_filling`.

| State | Home deliveries missing (reported → after filling) | Total deliveries missing (reported → after filling) |
|---|---|---|
| Telangana | 421 → 252 (169 filled) | 720 → 588 (36.4% → 29.7%) |
| Maharashtra | 14 → 0 (14 filled) | 17 → 3 |
| Andhra Pradesh, Karnataka | none missing | unchanged (79 and 0) |

**Where the filled values are.** Of Telangana's 169 filled values:
- 97 use the same-year average.
- 72 use the district's average over other years, because it reported no home deliveries that year: Hyderabad in 2014-15, 2015-16, 2016-17 and 2019-20, and Medak in 2014-15 and 2019-20.
- Hyderabad's filled values rest on only 9 reported months (about 8 home deliveries a month), so treat them as rough.
- Filled values range from 0 to 87 a month, small next to institutional deliveries.

**What remains missing.** The remaining missing totals in Telangana are caused by missing private deliveries, not home deliveries. In the 10-district analysis panel, Telangana total deliveries are now missing only in 66 district-months of 2014-15, 11 of 2016-17 and 7 of 2019-20.

## 5. Is missingness concentrated around June 2017?

**No.** In April–September 2017 every variable is reported for every Telangana district, except home deliveries (6.5% missing, against 22.8% in other months). The other states show the same pattern.

| State | Variable | Missing % Apr–Sep 2017 | Missing % other months | Apr–May 2017 | Jun–Jul 2017 |
|---|---|---|---|---|---|
| Telangana | public_deliveries | 0.0 | 14.0 | 0.0 | 0.0 |
| Telangana | private_deliveries | 0.0 | 32.8 | 0.0 | 0.0 |
| Telangana | public_cs | 0.0 | 14.0 | 0.0 | 0.0 |
| Telangana | private_cs | 0.0 | 37.8 | 0.0 | 0.0 |
| Telangana | home_deliveries | 6.5 | 22.8 | 9.7 | 9.7 |
| Andhra Pradesh | private_cs | 7.7 | 17.0 | 0.0 | 7.7 |
| Maharashtra | private_cs | 0.5 | 0.3 | 0.0 | 1.4 |

Rows with no missing values at all are omitted. Month-by-month counts for October 2016 to March 2018 are in sheet **missing_june2017**.

**Caveat for later steps:** the problem is not missingness around June 2017 but before it. Telangana's private series are complete for all 31 districts only from April 2017, so there are just two complete pre-policy months (April and May 2017). Before that, private data are complete only when the new districts are added back into the original 10 (see `analysis/`), and 2014-15 is incomplete either way.

## 6. Unusual observations requiring investigation

**How flags were made:**
- **District level:** each value is compared with the median of the same district's values in the 6 months before and after (at least 6 values needed).
  - A spike or drop is flagged if the value is at least 2 times or at most half that median, and the gap is at least 100 deliveries, 50 C-sections or 30 home deliveries.
  - A zero is flagged if the district's median is 20 or more.
  - Months where C-sections exceed deliveries are flagged separately.
- **State level:** the state total over the same districts reporting in all 13 months compared differs from the ±6-month median by at least 25% (and at least 5 times the district floor). This keeps changes in which districts report from creating a flag.
- **Clusters:** months where at least 3 districts (and at least 10% of reporting districts) are flagged for the same variable.
- **Split-related flags:** Telangana flags within one month of April 2016 or April 2017 (excluding Hyderabad) are tagged and marked *investigate = no*, as instructed. 23 district-level and 4 state-level flags are tagged this way.

**Totals:** 590 observations are marked *investigate = yes*:
- 548 district-level spikes, drops or zeros.
- 9 cases of C-sections exceeding deliveries.
- 33 state-level flags.

Full list: sheet **unusual_observations**. Clusters: sheet **flag_clusters**.

### Issues ranked by importance for the analysis

1. **Andhra Pradesh and Telangana, February–March 2015: public deliveries and public C-sections fall by about 30% at state level.**
   - Andhra Pradesh: 16,621 in March 2015 against a typical 24,760. Telangana: 11,153 against 16,493, over the same districts.
   - It happens in both states in the same months, but not in Karnataka or Maharashtra. That points to reporting in the first post-bifurcation year rather than a real fall.
   - Telangana's lower level continues through 2015-16, partly because the new districts are empty that year.
2. **Maharashtra, September 2015 – March 2016: private C-sections and private deliveries are erratic.**
   - The state total of private C-sections is 15,440 in September 2015 (typical 9,800), then 7,191 in October and 5,525 in January 2016.
   - Up to 8 districts are flagged in a single month. Palghar reports 0 private C-sections from October 2015 to March 2016 (usual level about 390); Nanded, Gondiya and Bid also have zeros.
   - Maharashtra private C-sections are the most-flagged series overall (155 district flags in 27 districts).
3. **Karnataka, September–October 2014: private deliveries about +30% and private C-sections about +59% at state level.** This is a one-off spike over the same 30 districts.
4. **C-sections exceed deliveries (logically impossible), 9 cases:**
   - Telangana: Jagitial 2020-03 (private, 476 against 50), Komaram Bheem 2019-04 (private, 81 against 12), Yadadri Bhonagiri 2019-02 and 2019-11 (public).
   - Karnataka: Haveri 2016-02, Chamrajnagar 2016-10, Chikkaballapur 2014-06 and 2015-02.
   - Maharashtra: Ahmednagar 2017-03.
5. **Suspicious zeros (70 in sheet zeros; 25 of them also flagged against the ±6-month window), notably:**
   - Krishna (Andhra Pradesh) private C-sections, January–March 2020 (usual level about 2,140).
   - Parbhani (Maharashtra) private C-sections, April–October 2017, which spans the policy start in a control state.
   - Mahbubnagar (Telangana) home deliveries, most months from November 2017 to February 2020.
   - Warangal (Telangana) private C-sections, April 2014 (usual level about 1,340).
6. **Maharashtra home deliveries swing ±25–40% at state level in 2016-17, 2017 and mid-2019.** Small absolute numbers make this low priority.
7. **March 2020:** public C-sections fall in Andhra Pradesh (-26%) and private deliveries fall in 3 Karnataka districts. This is consistent with the COVID-19 lockdown starting late March 2020 and is probably real, not a data error.
8. **Maharashtra, September 2017: public deliveries +26% at state level (93,504 against a typical 74,420).** This is a control state in the months just after the policy start.

---

## Files

| File | Contents |
|---|---|
| `step1_audit.xlsx` | All tables, one sheet each |
| `inventory.csv` | One row per state × year: file, format, districts, months, reporting % per variable |
| `raw_files.csv` | Every raw file: original and copy path, detected format, size, SHA-256 |
| `district_names.csv` | Every district per state: spellings, years present, months with data, notes |
| `month_coverage.csv` | State × month: districts in data and districts reporting each variable, with month-to-month changes |
| `missing_report.csv` | State × variable (all years and by year): missing, zero, positive |
| `missing_june2017.csv`, `missing_june2017_summary.csv` | Missingness October 2016 – March 2018 by month, and April–September 2017 against other months |
| `zeros.csv` | Every zero (1,803) with the district's usual level and an assessment |
| `unusual_observations.csv` | District- and state-level flags with value, reference, ratio, type and split-related tag |
| `flag_clusters.csv` | Months where many districts are flagged at once |
| `reporting_changes.csv` | Every period where a district stops, starts or has a gap in reporting a variable |
