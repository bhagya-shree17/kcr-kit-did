# HonestDiD sensitivity summary (Telangana vs Andhra Pradesh)

Estimate = average of the event-study coefficients over the target period, relative to Apr-May 2017 (pp). Original CI assumes parallel trends. Breakdown = how large a violation of parallel trends is needed before the robust 95% CI includes zero:
- **Relative magnitudes (Mbar):** post-period violations up to Mbar x the largest quarter-to-quarter change in the pre-period gap. Mbar = 1 means 'as bad as the worst pre-period quarter'.
- **Smoothness (M):** the trend in the gap may bend by up to M pp per quarter; M = 0 = the pre-period linear trend continues. 'first / stable' (see r3_05_summary.py).

| Outcome | Model | Window | Target period | Estimate | Original 95% CI | Breakdown Mbar (rel. magnitudes) | Breakdown M, smoothness (first / stable) |
|---|---|---|---|---|---|---|---|
| Public delivery share | State A | Apr 2016 | Jul-Sep 2017 | 3.05 | [2.26, 3.83] | 0.6 | 1.2 / 1.2 |
| Public delivery share | State A | Apr 2016 | Jul 2017 - Jun 2018 | 4.12 | [3.68, 4.55] | 0.4 | 0.2 / 0.2 |
| Public delivery share | State A | Apr 2016 | Jul 2017 - Feb 2020 | 1.04 | [0.66, 1.42] | 0.1 | 0.2 / 0.2 |
| Public delivery share | District weighted | Apr 2016 | Jul-Sep 2017 | 3.56 | [2.43, 4.69] | 0.5 | 0.4 / 0.9 |
| Public delivery share | District weighted | Apr 2016 | Jul 2017 - Jun 2018 | 5.05 | [4.27, 5.83] | 0.4 | 0.2 / 0.2 |
| Public delivery share | District weighted | Apr 2016 | Jul 2017 - Feb 2020 | 3.74 | [2.98, 4.51] | 0.1 | 0 / 0 |
| Private delivery share | State A | Apr 2016 | Jul-Sep 2017 | -3.18 | [-3.95, -2.42] | 0.75 | 1.4 / 1.4 |
| Private delivery share | State A | Apr 2016 | Jul 2017 - Jun 2018 | -4.38 | [-4.83, -3.93] | 0.5 | 0.2 / 0.2 |
| Private delivery share | State A | Apr 2016 | Jul 2017 - Feb 2020 | -1.53 | [-1.92, -1.15] | 0.1 | 0.1 / 0.1 |
| Private delivery share | District weighted | Apr 2016 | Jul-Sep 2017 | -3.69 | [-4.83, -2.56] | 0.6 | 0.5 / 0.9 |
| Private delivery share | District weighted | Apr 2016 | Jul 2017 - Jun 2018 | -5.20 | [-6.02, -4.38] | 0.4 | 0.25 / 0.25 |
| Private delivery share | District weighted | Apr 2016 | Jul 2017 - Feb 2020 | -4.11 | [-4.92, -3.31] | 0.2 | 0 / 0 |
| Public share of institutional | State A | Apr 2016 | Jul-Sep 2017 | 3.12 | [2.34, 3.90] | 0.7 | 1.3 / 1.3 |
| Public share of institutional | State A | Apr 2016 | Jul 2017 - Jun 2018 | 4.26 | [3.82, 4.71] | 0.4 | 0.2 / 0.2 |
| Public share of institutional | State A | Apr 2016 | Jul 2017 - Feb 2020 | 1.28 | [0.90, 1.66] | 0.1 | 0.2 / 0.2 |
| Public share of institutional | District weighted | Apr 2016 | Jul-Sep 2017 | 3.63 | [2.48, 4.78] | 0.6 | 0.5 / 0.9 |
| Public share of institutional | District weighted | Apr 2016 | Jul 2017 - Jun 2018 | 5.15 | [4.33, 5.97] | 0.4 | 0.2 / 0.2 |
| Public share of institutional | District weighted | Apr 2016 | Jul 2017 - Feb 2020 | 3.97 | [3.17, 4.77] | 0.2 | 0 / 0 |
| Public C-section rate | State A | Apr 2016 | Jul-Sep 2017 | 2.21 | [1.59, 2.82] | 0.6 | 1.6 / 1.6 |
| Public C-section rate | State A | Apr 2016 | Jul 2017 - Jun 2018 | 3.01 | [2.55, 3.46] | 0.4 | 0 / 0 |
| Public C-section rate | State A | Apr 2016 | Jul 2017 - Feb 2020 | 2.37 | [2.11, 2.62] | 0.2 | 0.2 / 0.2 |
| Public C-section rate | District weighted | Apr 2016 | Jul-Sep 2017 | 1.86 | [1.24, 2.48] | 0.4 | 1.8 / 1.8 |
| Public C-section rate | District weighted | Apr 2016 | Jul 2017 - Jun 2018 | 2.41 | [1.90, 2.92] | 0.25 | 0 / 0.6 |
| Public C-section rate | District weighted | Apr 2016 | Jul 2017 - Feb 2020 | 2.11 | [1.78, 2.44] | 0.1 | 0.2 / 0.2 |
| Public C-section rate | State A | Apr 2015 | Jul-Sep 2017 | 2.21 | [1.59, 2.82] | 0.6 | 1.6 / 1.6 |
| Public C-section rate | State A | Apr 2015 | Jul 2017 - Jun 2018 | 3.01 | [2.55, 3.46] | 0.4 | 0.1 / 0.1 |
| Public C-section rate | State A | Apr 2015 | Jul 2017 - Feb 2020 | 2.37 | [2.11, 2.62] | 0.2 | 0.2 / 0.2 |
| Public C-section rate | District weighted | Apr 2015 | Jul-Sep 2017 | 1.99 | [1.45, 2.54] | 0.5 | 1.8 / 1.8 |
| Public C-section rate | District weighted | Apr 2015 | Jul 2017 - Jun 2018 | 2.24 | [1.74, 2.75] | 0.25 | 0.1 / 0.5 |
| Public C-section rate | District weighted | Apr 2015 | Jul 2017 - Feb 2020 | 1.95 | [1.65, 2.24] | 0.1 | 0.2 / 0.2 |
