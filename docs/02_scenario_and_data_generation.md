# 02 Scenario and data generation

Run `python scripts/generate_data.py` (seed fixed in `scripts/config.py`, so results repeat). It simulates
1 April 2024 to 31 October 2026 (FY2024/25, FY2025/26 and months 1-7 of FY2026/27), after a 160-week warm-up of the RTT
model so the waiting list starts with a realistic tail.

| Raw extract (`data/raw/`) | Shape | Notes |
|---|---|---|
| `rtt_incomplete_weekly_bins` | Month-end x site x treatment function x week waited | WLMDS-style incomplete pathways |
| `rtt_clock_flows` | Month x site x function | Clock starts, admitted / non-admitted stops, validation removals |
| `rtt_equity_split` | Month-end x function x IMD quintile x age band | Pathways, within 18, over 52 weeks |
| `theatre_sessions` | One row per elective list | Planned minutes, late start, early finish, touch time, cases booked / done |
| `theatre_cancellations` | One row per on-the-day cancellation | Reason |
| `elective_activity` | Month x site x function x procedure x class | Day case / ordinary spells, value |
| `outpatient_activity` | Month x site x function x type x mode x IMD | Booked, attended, DNA, moved to PIFU |
| `diagnostics_dm01` | Month-end x site x test | Waiting list, 6+ and 13+ week waits, tests performed |
| `cancer_waiting_times` | Month x tumour group | FDS, 31-day and 62-day numerators / denominators |
| `whatif_projection` | Extra sessions x month x function | Modelled list to March 2027 |

**Events built into the timeline**
* Apr 2025: Thornsett Surgical Hub GIRFT accreditation and Saturday lists.
* Jul 2025: patient-initiated follow-up (PIFU) rolled out across nine specialties.
* Oct 2025: Hebley CDC moves to 7-day, 12-hour opening.
* Jan-Feb 2026: waiting-list validation sprint.
* Four periods of resident-doctor industrial action (elective capacity about 35% lower on those days).

**Data quality issues injected on purpose** (duplicate RTT and theatre rows, treatment-function names in mixed case,
missing touch times, negative late starts, DM01 test aliases) are fixed or flagged by `scripts/clean_transform.py`; see
[05 Data quality report](05_data_quality_report.md).
