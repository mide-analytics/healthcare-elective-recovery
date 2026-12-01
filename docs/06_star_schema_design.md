# 06 Star schema design

Power BI model (`powerbi/Model.dax`, `powerbi/queries/*.pq`): 23 tables (21 CSV tables, the disconnected
`Extra Sessions` what-if table and `_Measures`), 32 single-direction many-to-one relationships, 240 measures.

| Facts | Grain | Dimensions |
|---|---|---|
| `fact_rtt_waiting` | Month end x site x function x week waited | date (month start), site, treatment function, wait week |
| `fact_rtt_flows` | Month x site x function | date, site, treatment function |
| `fact_rtt_equity` | Month end x function x IMD x age | date, treatment function, IMD quintile, age band |
| `fact_theatre_session` | Theatre list | date (session), site, treatment function |
| `fact_theatre_cancellation` | Cancelled case | date, site, treatment function |
| `fact_elective_activity` | Month x site x function x procedure x class | date, site, treatment function, procedure |
| `fact_outpatient` | Month x site x function x type x mode x IMD | date, site, treatment function, IMD quintile |
| `fact_diagnostics` | Month end x site x test | date, site, test |
| `fact_cancer` | Month x tumour group | date, tumour group |
| `fact_whatif` | Extra sessions x month (Apr-26 to Mar-27) x function | treatment function; `Extra Sessions` (disconnected, 0-40 step 5, default 20) |

Reference tables: `ref_targets` (10 scorecard KPIs with target and polarity), `ref_trajectory` (monthly RTT and 62-day
trajectories, FDS and DM01 targets).

**Stock vs flow.** Waiting lists (RTT, equity, DM01) are month-end snapshots, so their measures take the last month in the
filter context instead of adding months; activity (clock starts, sessions, attendances, tests) is summed. The median and
92nd percentile waits are calculated in DAX from the cumulative distribution over weeks waited, interpolated within the week.

`dim_date` carries the NHS financial year (April-March) hierarchy **Financial Year > Quarter > Month > Day**, with sort-by
columns so months sort April first, wait groups sort by weeks and functions by size. KPI tiles compare the latest month in
view with the same month a year earlier.

Tableau uses 12 pre-aggregated extracts in `tableau/data/` (built by `scripts/bi/build_tableau_data.py`) with the same
definitions; last-year values are precomputed as `Py ...` columns, so the workbook needs no table calculations or
parameters. The RTT and theatre pages each read one extract that stacks record types (`Record` = waiting list / clock flow,
theatre list / elective activity / cancellation), so every quick filter reaches every chart on those pages.
