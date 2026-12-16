# Build checks (DiD baseline panels)

- [PASS] all four states present in source: Andhra Pradesh, Karnataka, Maharashtra, Telangana
- [PASS] treated = 1 only for Telangana
- [PASS] source treatment column agrees
- [PASS] sample months: 58 months, 2015-04..2020-02
- [PASS] June 2017 excluded, March 2020 excluded
- [PASS] pre-period 2015-04..2017-05 (26 months)
- [PASS] post-period 2017-07..2020-02 (32 months)
- [PASS] post_jul differs from source post only in excluded June 2017
- [PASS] no duplicate district-months
- [PASS] district counts: {'Andhra Pradesh': 13, 'Telangana': 10}
- [PASS] every district has all 58 months
- [PASS] public_deliveries: non-negative where present: missing 0 of 1334 (TG 0, AP 0)
- [PASS] private_deliveries: non-negative where present: missing 19 of 1334 (TG 18, AP 1)
- [PASS] home_deliveries: non-negative where present: missing 0 of 1334 (TG 0, AP 0)
- [PASS] public_cs: non-negative where present: missing 0 of 1334 (TG 0, AP 0)
- [PASS] private_cs: non-negative where present: missing 150 of 1334 (TG 93, AP 57)

## State-level coverage by outcome and approach (Telangana / Andhra Pradesh)

| outcome | approach | months TG | months AP | districts used TG | districts used AP | share of pre-period deliveries covered TG | AP |
|---|---|---|---|---|---|---|---|
| public_share | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| public_share | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| private_share | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| private_share | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| home_share | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| home_share | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| institutional_share | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| institutional_share | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| public_share_of_institutional | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| public_share_of_institutional | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| public_cs_rate | A_balanced_districts | 58 | 58 | 10 | 13 | 100.0% | 100.0% |
| public_cs_rate | B_complete_months | 58 | 58 | 10 | 13 | 100.0% | 100.0% |
| private_cs_rate | A_balanced_districts | 58 | 58 | 3 | 8 | 24.2% | 63.3% |
| private_cs_rate | B_complete_months | 11 | 14 | 10 | 13 | 100.0% | 100.0% |
| count_public_deliveries | A_balanced_districts | 58 | 58 | 10 | 13 | 100.0% | 100.0% |
| count_public_deliveries | B_complete_months | 58 | 58 | 10 | 13 | 100.0% | 100.0% |
| count_private_deliveries | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| count_private_deliveries | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| count_home_deliveries | A_balanced_districts | 58 | 58 | 10 | 13 | 100.0% | 100.0% |
| count_home_deliveries | B_complete_months | 58 | 58 | 10 | 13 | 100.0% | 100.0% |
| count_inst | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| count_inst | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
| count_total | A_balanced_districts | 58 | 58 | 7 | 12 | 71.5% | 94.6% |
| count_total | B_complete_months | 45 | 57 | 10 | 13 | 100.0% | 100.0% |
