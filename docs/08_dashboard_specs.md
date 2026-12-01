# 08 Dashboard specification

Six pages, identical in Power BI (1920 x 1080) and Tableau (1600 x 1000). Each page: left navigation rail, NHS Blue banner,
filter strip, six KPI tiles (icon, value, change vs same month last year, footnote), four chart cards and a "What the data
says" card.

| Page | KPI tiles | Charts |
|---|---|---|
| **Overview** | RTT 18 weeks, waiting list, 52+ weeks, DM01 6+ weeks, cancer FDS, cancer 62-day | 18 weeks vs trajectory, elective / diagnostics / cancer scorecard, waiting list size, cancer standards |
| **Waiting List & RTT** | Waiting list, 18 weeks, median wait, 92nd percentile, 52+ weeks, 65+ weeks | List by weeks waited (52+ in red), clock starts vs stops, 18 weeks by treatment function, long waiters |
| **Theatres & Day Case** | Capped utilisation, cases per list, BADS day-case rate, on-the-day cancellations, late starts, elective spells | Utilisation by site vs 85%, cancellation reasons, day-case rate by procedure, cases per list by specialty |
| **Outpatients** | First attendances, follow-up ratio, DNA, PIFU, virtual, DNA most deprived | Firsts vs follow-ups, DNA by deprivation, follow-up ratio by function, PIFU trend |
| **Diagnostics & Cancer** | DM01 6+ weeks, diagnostic list, CDC tests, FDS, 31-day, 62-day | DM01 trend, cancer standards, 6+ weeks by test, 62-day by tumour group |
| **Scenarios & Equity** | 18 weeks, 52+ weeks and list at March 2027 (scenario vs no change), deprivation gap, long waits from Q1, 18 weeks aged 80+ | 18 weeks at Mar-27 by extra sessions, projected path, scenario table, 18 weeks by deprivation |

**Design rules:** NHS identity colours (NHS Blue #005EB8, Dark Blue #003087, Bright Blue #0072CE, Light Blue #41B6E6,
Aqua Green #00A499, Pale Grey #E8EDEE background, text #212B32). Red (#DA291C) only for breaches (52+ week waits,
off-target status) and worse-than-last-year changes; green (#009639) for better. One bar highlighted (latest month,
lowest / worst / highest category), others grey. Frutiger is the NHS font; the reports use Segoe UI as the fallback. No NHS
logo (the trust is fictional); icons are drawn in code (`scripts/bi/design.py`).

**Interaction:** Power BI: synced slicers (financial year, month, site, treatment function) plus IMD quintile on Outpatients
and test on Diagnostics; every visual cross-filters; Power BI navigation buttons and Reset filters. The Scenarios page has a
single-select **Extra sessions a week** slicer (default 20); the scenario visuals use their own month axis (Apr-26 to
Mar-27) and ignore the date slicers. Tableau: month range, site, treatment function, test and IMD quick filters on pages 2-6
(one data source per page; cancer and scenario sheets are trust-level and not filtered), filter actions on the main bar /
trend charts (click again to clear), page navigation by the dashboard tabs (the rail shows the page captions). The Tableau scenario tiles show the 20-session
scenario. See `tableau/interactivity_report.txt`.
