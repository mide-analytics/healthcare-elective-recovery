# Elective care & waiting-list recovery (NHS, synthetic data)

Repository: [https://github.com/mide-analytics/healthcare-elective-recovery](https://github.com/mide-analytics/healthcare-elective-recovery)

An NHS board-style dashboard for a fictional teaching trust, **Calderbrook Teaching Hospitals NHS Trust**, built in
**Power BI** and **Tableau** from a Python pipeline. It covers elective recovery end to end: the RTT waiting list (18 weeks,
52 / 65-week waits, median and 92nd percentile), clock starts and stops, theatre productivity (capped utilisation, cases per
list, on-the-day cancellations, BADS day-case rates), outpatients (follow-up ratio, PIFU, DNA, virtual), DM01 diagnostics,
cancer waiting times, extra-capacity scenarios to March 2027 and equity by deprivation and age.

> **Synthetic data.** The trust, its hospitals, Kirkmoor & Calder ICB and West Moors Cancer Alliance are fictional. Volumes
> and performance are calibrated to published NHS England statistics ([sources](docs/10_data_sources_and_calibration.md)).
> No real patient data.

## Headlines (Oct 2026)

| Measure | Latest | Target |
|---|---:|---:|
| RTT within 18 weeks | 64.9% | 65% Mar-26, 70% Mar-27 |
| Waiting 52+ weeks | 1,043 (1.6%) | under 1% Mar-27 |
| Median / 92nd percentile wait | 11.0 / 37.1 weeks | |
| Diagnostics waiting 6+ weeks (DM01) | 12.5% | 14% (2026/27) |
| Cancer 28-day FDS / 62-day | 79.8% / 73.0% | 80% / 80% Mar-27 |
| Capped theatre utilisation (2026/27) | 80.8% | 85% |
| BADS day-case rate (2026/27) | 83.5% | 85% |

20 extra theatre sessions a week lift modelled 18-week performance in March 2027 from 64.9% to 66.5%.
See [insights](docs/09_insights_and_recommendations.md).

## Dashboard pages
1. **Overview**: six KPI tiles vs same month last year, 18 weeks vs trajectory, scorecard, list size, cancer standards.
2. **Waiting List & RTT**: list by weeks waited, clock starts vs stops, 18 weeks by treatment function, long waiters.
3. **Theatres & Day Case**: utilisation by site, cancellation reasons, BADS day-case rates, cases per list.
4. **Outpatients**: firsts vs follow-ups, DNA by deprivation, follow-up ratio by function, PIFU.
5. **Diagnostics & Cancer**: DM01 trend and by test, cancer standards and 62-day by tumour group.
6. **Scenarios & Equity**: extra-sessions scenarios to March 2027 and 18 weeks by deprivation and age.

NHS identity colours throughout (NHS Blue #005EB8 and Dark Blue #003087 on Pale Grey #E8EDEE); red is used only for breaches.

![18-week trend](reports/figures/fig1_rtt_18w_trend.png)

## What is in this repository
| Folder | Contents |
|---|---|
| `scripts/` | Python: data generation, cleaning, validation, and the generators for the Power BI project and Tableau workbook |
| `data/sample/` | 500-row sample of every model table |
| `docs/` | Case study, business problem, data dictionary, DQ report, star schema, KPI catalogue, dashboard spec, insights, sources |
| `reports/` | Findings, calibration and EDA figures |
| `powerbi/` | All DAX (`Model.dax`), Power Query (`queries/*.pq`), theme, README |
| `tableau/` | README, palettes (`nhs_Preferences.tps`), interactivity and label-density reports |

The Power BI project and Tableau workbook files themselves are not in this repository. Rebuild them locally with `scripts/run_all.sh` (`scripts/run_all.ps1` on Windows).

## Rebuild
```bash
python -m pip install -r requirements.txt
bash scripts/run_all.sh
```

Case study: [docs/case-study.md](docs/case-study.md). Windows setup: [docs/11_windows_setup.md](docs/11_windows_setup.md).
