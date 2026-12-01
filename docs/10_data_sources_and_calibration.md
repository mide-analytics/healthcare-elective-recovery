# 10 Data sources and calibration

**All data in this project is synthetic.** Calderbrook Teaching Hospitals NHS Trust (Calderbrook Royal Infirmary,
Ellerby General Hospital, Thornsett Surgical Hub and Hebley Community Diagnostic Centre), Kirkmoor & Calder Integrated
Care Board and West Moors Cancer Alliance are fictional. No real patient, trust or NHS data is used.
`scripts/generate_data.py` simulates a weekly RTT cohort model (every pathway's weeks waited, by site and treatment
function), theatre lists case by case, elective activity, outpatients, DM01 diagnostics and cancer waiting times. Its
parameters were tuned so the trust-level results sit close to the published national figures; `scripts/eda_validate.py`
checks the result and writes `reports/calibration.md`.

## Sources


| Publication | Used for | Link |
|---|---|---|
| Consultant-led Referral to Treatment (RTT) Waiting Times, Sep 2026 statistical press notice (published 12 Nov 2026) | Waiting list size, % within 18 weeks, 52+ / 65+ week waits, median and 92nd percentile waits | https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/Sep26-RTT-SPN-publication-PDF-391K-ojyW5x.pdf |
| RTT waiting times (statistical work area) | Definitions, treatment function codes, monthly data | https://www.england.nhs.uk/statistics/statistical-work-areas/rtt-waiting-times/ |
| Diagnostic Waiting Times and Activity (DM01), Sep 2026 report | % waiting 6+ weeks, by test (CT, urodynamics ...) | https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/DWTA-September-2026-Report_BT5O0T.pdf |
| Diagnostics waiting times and activity (statistical work area) | DM01 test list and definitions | https://www.england.nhs.uk/statistics/statistical-work-areas/diagnostics-waiting-times-and-activity/ |
| Cancer Waiting Times statistical release, Sep 2026 (provider based, provisional) | 28-day Faster Diagnosis Standard, 31-day and 62-day combined standards | https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/Cancer-Waiting-Times-Statistical-Release-September-2026-Provider-based-Provisional.pdf |
| Cancer waiting times (statistical work area) | Standards and tumour groups | https://www.england.nhs.uk/statistics/statistical-work-areas/cancer-waiting-times/ |
| Medium term planning framework 2026/27 to 2028/29 | RTT 18 weeks 70% nationally by March 2027 and 92% by March 2029; 52-week waits under 1%; FDS 80%; 62-day 80%; DM01 ambition | https://www.england.nhs.uk/long-read/medium-term-planning-framework-delivering-change-together-2026-27-to-2028-29/ |
| GIRFT / Model Hospital theatre and day-case metrics, British Association of Day Surgery (BADS) directory | Capped theatre utilisation (85% ambition), BADS day-case basket and ambitions | (indicative, see note below) |
| NHS identity guidelines: colours | Dashboard palette (NHS Blue #005EB8, NHS Dark Blue #003087, Pale Grey #E8EDEE ...) | https://www.england.nhs.uk/nhsidentity/identity-guidelines/colours/ |


## Calibration result

| Metric | Calderbrook (synthetic) | England reference | Reference |
|---|---:|---:|---|
| RTT within 18 weeks (latest) | 64.9% | 65.8% | RTT Sep 2026: 65.8% of 7.4m pathways |
| RTT over 52 weeks, share (latest) | 1.6% | 1.6% | RTT Sep 2026: 116,353 of 7.4m |
| RTT median wait, weeks (latest) | 11.0 | 12.2 | RTT Sep 2026: median 12.2 weeks |
| RTT 92nd percentile wait, weeks (latest) | 37.1 | 37.7 | RTT Sep 2026: 92nd percentile 37.7 weeks |
| Diagnostics waiting 6+ weeks (latest) | 12.5% | 22.6% | DM01 Sep 2026: 22.6% (423,000 of 1.87m) |
| Cancer 28-day FDS (latest) | 79.8% | 76.2% | CWT Sep 2026: 76.2% |
| Cancer 31-day combined (latest) | 92.3% | 91.5% | CWT Sep 2026: 91.5% |
| Cancer 62-day combined (latest) | 73.0% | 70.7% | CWT Sep 2026: 70.7% |
| Capped theatre utilisation (FY26/27 YTD) | 80.8% | 79.0% | GIRFT / Model Hospital national median ~79% (indicative) |
| Outpatient DNA rate (FY26/27 YTD) | 6.3% | 6.4% | HES outpatients: ~6-7% of appointments not attended (indicative) |

The trust is set close to England on RTT (slightly better median, same long tail), better on diagnostics because of its
community diagnostic centre, and slightly better than England on cancer. **The theatre utilisation and DNA "England"
values are indicative** (GIRFT / Model Hospital and HES are not published as a single national monthly figure in the
sources above); treat them as plausible ranges rather than official statistics. Check the latest releases before quoting.

## Modelled relationships (what the simulator assumes)

* **RTT:** each week, new clock starts join the list; pathways leave at a rate that falls with the weeks already waited
  and rises with treatment capacity (more for long waiters, as trusts treat in turn). Capacity grows each year and with the
  Thornsett hub's GIRFT accreditation and Saturday lists (April 2025), and drops in August, at Christmas, in winter and during
  four modelled resident-doctor strike periods. Validation removes about 0.3% of the list a week, more during the
  Jan-Feb 2026 validation sprint (about 1,109 extra pathways).
* **Theatres:** each list has a planned length, late start, early finish, turnaround and cases; capped touch time is the
  operating time inside the planned session. The surgical hub runs fuller lists with fewer late starts and no bed cancellations.
* **Diagnostics:** Hebley CDC moved to 7-day, 12-hour opening in October 2025, which cut 6+ week waits for imaging and
  physiological tests.
* **Cancer:** FDS, 31-day and 62-day performance vary by tumour group (urology and gynaecology lowest, skin and breast highest).
* **Equity:** patients from the most deprived areas (IMD Q1) wait slightly longer; DNA rates rise
  with deprivation.
* **What-if (`fact_whatif`):** from November 2026 to March 2027 the RTT model is run forward with 0-40 extra theatre sessions
  a week (step 5), each adding treated pathways plus matching outpatient capacity. These are planning estimates, not forecasts.
