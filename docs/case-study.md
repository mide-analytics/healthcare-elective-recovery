# Case study: elective care and waiting-list recovery (NHS, synthetic)

**The ask.** A fictional teaching trust, Calderbrook Teaching Hospitals NHS Trust, missed 65% within 18 weeks in March 2026
(63.2%) and must reach 70% by March 2027 with under 1% of patients waiting a year. The elective care board wanted
one dashboard covering the waiting list, theatres, outpatients, diagnostics and cancer, with scenarios, in Power BI and Tableau.

**What I built**
* A Python pipeline with a weekly RTT cohort model (every pathway's weeks waited by site and treatment function), case-level
  theatre lists (19,602 after cleaning), outpatient, DM01 and cancer data, calibrated to NHS England statistics (RTT, DM01, CWT).
* Realistic data quality problems, then a cleaning step with a published DQ report.
* A star schema with 240 DAX measures (month-end stock logic, median and 92nd-percentile waits in DAX, a what-if slicer)
  and a 12-extract Tableau workbook with the same definitions.
* Six NHS-branded pages: Overview, Waiting List & RTT, Theatres & Day Case, Outpatients, Diagnostics & Cancer, Scenarios & Equity.

**What it shows** (synthetic data)
* Oct 2026: 64.9% within 18 weeks, 1,043 waiting 52+ weeks (1.6%); median wait 11.0 weeks.
* The surgical hub runs at 88% capped utilisation vs 72% at Ellerby General.
* The CDC's 7-day opening cut 6+ week diagnostic waits from 20% to 12.5%.
* 20 extra theatre sessions a week lift modelled March 2027 18-week performance from 64.9% to 66.5%.
* The most deprived fifth of patients are 27% of the list but 35% of year-long waits.

**Skills:** Python (pandas, NumPy, matplotlib, Pillow), simulation and calibration, data quality, dimensional modelling,
DAX, Power Query, Power BI PBIR / TMDL, Tableau (LODs, filter actions, dashboard design), NHS elective performance standards.
