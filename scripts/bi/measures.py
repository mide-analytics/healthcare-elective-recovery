"""Single source of truth for every DAX measure in the Calderbrook elective-recovery semantic model.

Each entry: (display_folder, name, DAX expression, format_string or None, description).
Used by build_semantic_model.py (TMDL _Measures table) and exported to powerbi/Model.dax.
KPI tiles use the 'latest month in view' convention of NHS board reports: the last month inside the current date
filter, compared with the same month a year earlier (helpers lm() / py() below). Waiting lists are month-end stocks, so
their base measures take the last month in the filter context instead of summing months.
SYNTHETIC DATA - fictional trust.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C  # noqa: E402
from palette import (NHS_GREEN, NHS_RED, NHS_WARM_YELLOW, NHS_MID_GREY, NHS_BLUE, GREY_BAR, NHS_DARK_BLUE, WHITE, TEXT,  # noqa: E402
                     NHS_DARK_GREY, TINT_BLUE)

PCT1 = "0.0%"
INT = "#,0"
DEC1 = "#,0.0"
DEC2 = "#,0.00"
M = []
SCEN_DEFAULT = 20
MAR27 = "DATE ( 2027, 3, 1 )"


def m(folder, name, dax, fmt=None, desc=""):
    M.append((folder, name, dax.strip("\n"), fmt, desc))


def lm(expr):
    return f"""
VAR e = EOMONTH ( MAX ( dim_date[date] ), 0 )
VAR s = EOMONTH ( e, -1 ) + 1
RETURN CALCULATE ( {expr}, REMOVEFILTERS ( dim_date ), dim_date[date] >= s, dim_date[date] <= e )"""


def py(expr):
    return f"""
VAR e = EOMONTH ( MAX ( dim_date[date] ), -12 )
VAR s = EOMONTH ( e, -1 ) + 1
RETURN CALCULATE ( {expr}, REMOVEFILTERS ( dim_date ), dim_date[date] >= s, dim_date[date] <= e )"""


def kpi(folder, name, base, fmt, kind, higher_is_better, unit=""):
    """Latest-month KPI + same month last year + delta label (arrow, pts/%/units) + better/worse colour."""
    m(folder, f"{name} (LM)", lm(f"[{base}]"), fmt, f"{base} in the latest month in view")
    m(folder, f"{name} (PY)", py(f"[{base}]"), fmt, f"{base} in the same month a year earlier")
    if kind == "pts":
        dlt, dfmt, suf = f"( [{name} (LM)] - [{name} (PY)] ) * 100", "0.0", " pts"
    elif kind == "pct":
        dlt, dfmt, suf = f"DIVIDE ( [{name} (LM)] - [{name} (PY)], [{name} (PY)] )", "0.0%", ""
    else:
        dlt, dfmt, suf = f"[{name} (LM)] - [{name} (PY)]", "#,0.0" if unit != " " else "#,0.00", unit
    m(folder, f"{name} Delta", f"IF ( ISBLANK ( [{name} (PY)] ) || ISBLANK ( [{name} (LM)] ), BLANK (), {dlt} )", None)
    good = ">= 0" if higher_is_better else "<= 0"
    m(folder, f"{name} Delta Label", f"""
VAR x = [{name} Delta]
RETURN IF ( ISBLANK ( x ), "no comparison", IF ( x >= 0, "\u25b2 ", "\u25bc " ) & FORMAT ( ABS ( x ), "{dfmt}" ) & "{suf} vs " & [PY Month Label] )""")
    m(folder, f"{name} Delta Colour", f"""
VAR x = [{name} Delta]
RETURN IF ( ISBLANK ( x ), "{NHS_MID_GREY}", IF ( x {good}, "{NHS_GREEN}", "{NHS_RED}" ) )""")


def stock(table, col, extra=""):
    """Month-end stock: value at the last month in the current filter context."""
    flt = f", {extra}" if extra else ""
    return f"""
VAR mx = CALCULATE ( MAX ( {table}[month_start] ) )
RETURN CALCULATE ( SUM ( {table}[{col}] ), {table}[month_start] = mx{flt} )"""


def pctl(q):
    W = "fact_rtt_waiting"
    return f"""
VAR mx = CALCULATE ( MAX ( {W}[month_start] ) )
VAR tot = CALCULATE ( SUM ( {W}[pathways] ), {W}[month_start] = mx )
VAR t = ADDCOLUMNS ( CALCULATETABLE ( VALUES ( {W}[weeks_waited] ), {W}[month_start] = mx ), "@cum",
          VAR wk = {W}[weeks_waited] RETURN CALCULATE ( SUM ( {W}[pathways] ), {W}[month_start] = mx, {W}[weeks_waited] <= wk ) )
VAR wq = MINX ( FILTER ( t, [@cum] >= tot * {q} ), {W}[weeks_waited] )
VAR c1 = MINX ( FILTER ( t, {W}[weeks_waited] = wq ), [@cum] )
VAR c0 = c1 - CALCULATE ( SUM ( {W}[pathways] ), {W}[month_start] = mx, {W}[weeks_waited] = wq )
RETURN IF ( tot > 0, wq + DIVIDE ( tot * {q} - c0, c1 - c0 ) - 0.5 )"""


# ---------------------------------------------------------------- 0 Context
F = "0 Context"
m(F, "Latest Month Label", 'FORMAT ( EOMONTH ( MAX ( dim_date[date] ), 0 ), "mmm yyyy" )', None, "Last month inside the date filter")
m(F, "PY Month Label", 'FORMAT ( EOMONTH ( MAX ( dim_date[date] ), -12 ), "mmm yy" )')
m(F, "Months in View", "DISTINCTCOUNT ( dim_date[month_start] )", INT)
m(F, "Data As At", '"Data to " & FORMAT ( MAX ( dim_date[date] ), "d mmm yyyy" ) & "  |  latest month " & [Latest Month Label]')

# ---------------------------------------------------------------- 1 Waiting list & RTT
F = "1 Waiting list & RTT"
W = "fact_rtt_waiting"
m(F, "RTT Pathways", stock(W, "pathways"), INT, "Incomplete RTT pathways at month end (last month in view)")
m(F, "RTT Within 18 Weeks", stock(W, "pathways", f"{W}[weeks_waited] < 18"), INT)
m(F, "RTT 18w %", "DIVIDE ( [RTT Within 18 Weeks], [RTT Pathways] )", PCT1, "Share of incomplete pathways waiting under 18 weeks")
m(F, "RTT Over 52 Weeks", stock(W, "pathways", f"{W}[weeks_waited] >= 52"), INT)
m(F, "RTT Over 65 Weeks", stock(W, "pathways", f"{W}[weeks_waited] >= 65"), INT)
m(F, "RTT 52w Share", "DIVIDE ( [RTT Over 52 Weeks], [RTT Pathways] )", PCT1)
m(F, "RTT Median Wait (weeks)", pctl(0.5), DEC1, "Median weeks waited, interpolated within the week")
m(F, "RTT 92nd Percentile (weeks)", pctl(0.92), DEC1, "92nd percentile weeks waited (18 weeks at the 92% standard)")
m(F, "RTT 18w Trajectory", "AVERAGE ( ref_trajectory[rtt_18w_trajectory] )", PCT1, "Trust trajectory: 65% by March 2026, 70% by March 2027")
m(F, "Clock Starts", "SUM ( fact_rtt_flows[clock_starts] )", INT, "New RTT pathways (referrals accepted)")
m(F, "Clock Stops", "SUM ( fact_rtt_flows[stops_admitted] ) + SUM ( fact_rtt_flows[stops_nonadmitted] )", INT, "Pathways completed (treated or discharged)")
m(F, "Validation Removals", "SUM ( fact_rtt_flows[validation_removals] )", INT, "Pathways closed by waiting-list validation")
kpi(F, "RTT 18w", "RTT 18w %", PCT1, "pts", True)
kpi(F, "RTT List", "RTT Pathways", INT, "pct", False)
kpi(F, "RTT 52w", "RTT Over 52 Weeks", INT, "pct", False)
kpi(F, "RTT 65w", "RTT Over 65 Weeks", INT, "pct", False)
kpi(F, "RTT 52w Share", "RTT 52w Share", PCT1, "pts", False)
kpi(F, "RTT Median", "RTT Median Wait (weeks)", DEC1, "abs", False, " wks")
kpi(F, "RTT P92", "RTT 92nd Percentile (weeks)", DEC1, "abs", False, " wks")

# ---------------------------------------------------------------- 2 Theatres & day case
F = "2 Theatres & day case"
S = "fact_theatre_session"
m(F, "Theatre Sessions", f"COUNTROWS ( {S} )", INT, "Elective theatre lists run")
m(F, "Capped Utilisation %", f"DIVIDE ( CALCULATE ( SUM ( {S}[capped_touch_min] ), {S}[touch_valid] = 1 ), "
  f"CALCULATE ( SUM ( {S}[planned_minutes] ), {S}[touch_valid] = 1 ) )", PCT1,
  "Touch time capped at the planned session length / planned minutes (GIRFT / Model Hospital definition)")
m(F, "Cases Done", f"SUM ( {S}[cases_done] )", INT)
m(F, "Cases per List", "DIVIDE ( [Cases Done], [Theatre Sessions] )", DEC2)
m(F, "On the Day Cancellation Rate", f"DIVIDE ( SUM ( {S}[cancellations] ), SUM ( {S}[cases_booked] ) )", PCT1)
m(F, "Mean Late Start (min)", f"AVERAGE ( {S}[late_start_min] )", DEC1)
m(F, "Cancellations", "COUNTROWS ( fact_theatre_cancellation )", INT)
m(F, "Cancellation Share", "DIVIDE ( [Cancellations], CALCULATE ( [Cancellations], ALLSELECTED ( fact_theatre_cancellation[reason] ) ) )", PCT1)
A_ = "fact_elective_activity"
m(F, "Elective Spells", f"SUM ( {A_}[spells] )", INT)
m(F, "Day Case Rate (BADS)", f'DIVIDE ( CALCULATE ( SUM ( {A_}[spells] ), {A_}[bads_basket] = 1, {A_}[patient_class] = "Day case" ), '
  f"CALCULATE ( SUM ( {A_}[spells] ), {A_}[bads_basket] = 1 ) )", PCT1, "Day cases / all elective spells for BADS basket procedures")
m(F, "Day Case Rate", f'DIVIDE ( CALCULATE ( SUM ( {A_}[spells] ), {A_}[patient_class] = "Day case" ), SUM ( {A_}[spells] ) )', PCT1)
m(F, "Elective Value (GBP)", f"SUM ( {A_}[value_gbp] )", "\u00a3#,0")
m(F, "Utilisation Target", "0.85", PCT1)
m(F, "Day Case Gap to Ambition (pts)", "VAR r = [Day Case Rate (BADS)] RETURN IF ( NOT ISBLANK ( r ), "
  "( SELECTEDVALUE ( dim_procedure[bads_day_case_ambition] ) - r ) * 100 )", DEC1,
  "BADS day-case ambition minus actual day-case rate, percentage points (per procedure)")
kpi(F, "Util", "Capped Utilisation %", PCT1, "pts", True)
kpi(F, "Cases per List", "Cases per List", DEC2, "abs", True, " ")
kpi(F, "Day Case", "Day Case Rate (BADS)", PCT1, "pts", True)
kpi(F, "Canc Rate", "On the Day Cancellation Rate", PCT1, "pts", False)
kpi(F, "Late Start", "Mean Late Start (min)", DEC1, "abs", False, " min")
kpi(F, "Spells", "Elective Spells", INT, "pct", True)

# ---------------------------------------------------------------- 3 Outpatients
F = "3 Outpatients"
O = "fact_outpatient"
m(F, "OP Booked", f"SUM ( {O}[booked] )", INT)
m(F, "OP Attended", f"SUM ( {O}[attended] )", INT)
m(F, "OP DNA", f"SUM ( {O}[dna] )", INT)
m(F, "DNA Rate", "DIVIDE ( [OP DNA], [OP Booked] )", PCT1, "Appointments not attended / appointments booked")
m(F, "First Attendances", f'CALCULATE ( [OP Attended], {O}[appointment_type] = "First" )', INT)
m(F, "Follow-up Attendances", f'CALCULATE ( [OP Attended], {O}[appointment_type] = "Follow-up" )', INT)
m(F, "Follow-up Ratio", "DIVIDE ( [Follow-up Attendances], [First Attendances] )", DEC2, "Follow-up attendances per first attendance")
m(F, "PIFU Rate", f"DIVIDE ( SUM ( {O}[moved_to_pifu] ), [OP Attended] )", PCT1, "Attendances where the patient was moved to patient-initiated follow-up")
m(F, "Virtual Share", f'DIVIDE ( CALCULATE ( [OP Attended], {O}[mode] = "Virtual" ), [OP Attended] )', PCT1)
m(F, "DNA Rate Q1", "CALCULATE ( [DNA Rate], dim_imd_quintile[core20] = 1 )", PCT1, "DNA rate for the most deprived IMD quintile")
m(F, "PIFU Target", "0.05", PCT1)
kpi(F, "First", "First Attendances", INT, "pct", True)
kpi(F, "FU Ratio", "Follow-up Ratio", DEC2, "abs", False, " ")
kpi(F, "DNA", "DNA Rate", PCT1, "pts", False)
kpi(F, "PIFU", "PIFU Rate", PCT1, "pts", True)
kpi(F, "Virtual", "Virtual Share", PCT1, "pts", True)
kpi(F, "DNA Q1", "DNA Rate Q1", PCT1, "pts", False)

# ---------------------------------------------------------------- 4 Diagnostics & cancer
F = "4 Diagnostics & cancer"
D = "fact_diagnostics"
m(F, "DM01 Waiting", stock(D, "waiting_list"), INT, "Patients waiting for a DM01 test at month end")
m(F, "DM01 Waiting 6+", stock(D, "waiting_6plus"), INT)
m(F, "DM01 6+ %", "DIVIDE ( [DM01 Waiting 6+], [DM01 Waiting] )", PCT1, "Share waiting six weeks or more (DM01)")
m(F, "Tests Performed", f"SUM ( {D}[tests_performed] )", INT)
m(F, "CDC Tests", f'CALCULATE ( [Tests Performed], dim_site[site_id] = "HCD" )', INT, "Tests at Hebley Community Diagnostic Centre")
m(F, "DM01 Target", "AVERAGE ( ref_trajectory[dm01_target] )", PCT1)
CW = "fact_cancer"
m(F, "FDS %", f"DIVIDE ( SUM ( {CW}[fds_within_28] ), SUM ( {CW}[fds_told] ) )", PCT1, "Told diagnosis or ruled out within 28 days")
m(F, "31-Day %", f"DIVIDE ( SUM ( {CW}[within_31] ), SUM ( {CW}[treated_31] ) )", PCT1)
m(F, "62-Day %", f"DIVIDE ( SUM ( {CW}[within_62] ), SUM ( {CW}[treated_62] ) )", PCT1)
m(F, "62-Day Trajectory", "AVERAGE ( ref_trajectory[cwt_62d_trajectory] )", PCT1, "75% by March 2026, 80% by March 2027")
kpi(F, "DM01 6w", "DM01 6+ %", PCT1, "pts", False)
kpi(F, "DM01 List", "DM01 Waiting", INT, "pct", False)
kpi(F, "CDC Tests", "CDC Tests", INT, "pct", True)
kpi(F, "FDS", "FDS %", PCT1, "pts", True)
kpi(F, "CWT31", "31-Day %", PCT1, "pts", True)
kpi(F, "CWT62", "62-Day %", PCT1, "pts", True)

# ---------------------------------------------------------------- 5 Scenarios & equity
F = "5 Scenarios & equity"
WI = "fact_whatif"
m(F, "Extra Sessions Value", f"SELECTEDVALUE ( 'Extra Sessions'[Extra Sessions], {SCEN_DEFAULT} )", INT,
  "What-if: additional elective theatre sessions a week (with matching outpatient capacity)")
for nm, k in (("scenario", "[Extra Sessions Value]"), ("no change", "0")):
    m(F, f"WI 18w Mar-27 ({nm})", f"VAR k = {k} RETURN CALCULATE ( DIVIDE ( SUM ( {WI}[within_18] ), SUM ( {WI}[pathways] ) ), "
      f"{WI}[extra_sessions] = k, {WI}[month_start] = {MAR27} )", PCT1)
    m(F, f"WI 52w Mar-27 ({nm})", f"VAR k = {k} RETURN CALCULATE ( SUM ( {WI}[over_52] ), {WI}[extra_sessions] = k, {WI}[month_start] = {MAR27} )", INT)
    m(F, f"WI List Mar-27 ({nm})", f"VAR k = {k} RETURN CALCULATE ( SUM ( {WI}[pathways] ), {WI}[extra_sessions] = k, {WI}[month_start] = {MAR27} )", INT)
    m(F, f"WI Path 18w ({nm})", f"VAR k = {k} RETURN CALCULATE ( DIVIDE ( SUM ( {WI}[within_18] ), SUM ( {WI}[pathways] ) ), {WI}[extra_sessions] = k )", PCT1)
for nm, kind, hib in (("WI 18w", "pts", True), ("WI 52w", "pct", False), ("WI List", "pct", False)):
    s_, a_ = f"[{nm} Mar-27 (scenario)]", f"[{nm} Mar-27 (no change)]"
    d = f"( {s_} - {a_} ) * 100" if kind == "pts" else f"DIVIDE ( {s_} - {a_}, {a_} )"
    fm, suf = ("0.0", " pts") if kind == "pts" else ("0%", "")
    m(F, f"{nm} Change Label", f"""
VAR x = {d}
RETURN IF ( ISBLANK ( x ), BLANK (), IF ( x >= 0, "\u25b2 ", "\u25bc " ) & FORMAT ( ABS ( x ), "{fm}" ) & "{suf} vs no change at " & [Extra Sessions Value] & " sessions" )""")
    m(F, f"{nm} Change Colour", f'IF ( {d} {">=" if hib else "<="} 0, "{NHS_GREEN}", "{NHS_RED}" )')
m(F, "WI Curve 18w %", f"CALCULATE ( DIVIDE ( SUM ( {WI}[within_18] ), SUM ( {WI}[pathways] ) ), {WI}[month_start] = {MAR27} )", PCT1,
  "Modelled 18-week performance at March 2027 for each scenario")
m(F, "WI Curve 52w", f"CALCULATE ( SUM ( {WI}[over_52] ), {WI}[month_start] = {MAR27} )", INT)
m(F, "WI Curve List", f"CALCULATE ( SUM ( {WI}[pathways] ), {WI}[month_start] = {MAR27} )", INT)
m(F, "RTT 70% Target", "0.70", PCT1)
E = "fact_rtt_equity"
m(F, "EQ Pathways", stock(E, "pathways"), INT)
m(F, "EQ Within 18", stock(E, "within_18"), INT)
m(F, "EQ Over 52", stock(E, "over_52"), INT)
m(F, "EQ 18w %", "DIVIDE ( [EQ Within 18], [EQ Pathways] )", PCT1, "18-week performance (equity split by deprivation and age)")
m(F, "EQ 18w Q1", 'CALCULATE ( [EQ 18w %], dim_imd_quintile[imd_order] = 1 )', PCT1)
m(F, "EQ 18w Q5", 'CALCULATE ( [EQ 18w %], dim_imd_quintile[imd_order] = 5 )', PCT1)
m(F, "EQ 18w Gap (pts)", "( [EQ 18w Q5] - [EQ 18w Q1] ) * 100", DEC1, "Least minus most deprived quintile, percentage points")
m(F, "EQ 52w Share from Q1", "DIVIDE ( CALCULATE ( [EQ Over 52], dim_imd_quintile[imd_order] = 1 ), CALCULATE ( [EQ Over 52], REMOVEFILTERS ( dim_imd_quintile ) ) )", PCT1)
m(F, "EQ 18w Aged 80+", 'CALCULATE ( [EQ 18w %], dim_age_band[age_band] = "80+" )', PCT1)
kpi(F, "EQ Gap", "EQ 18w Gap (pts)", DEC1, "abs", False, " pts")
kpi(F, "EQ Q1 52w", "EQ 52w Share from Q1", PCT1, "pts", False)
kpi(F, "EQ 80+", "EQ 18w Aged 80+", PCT1, "pts", True)

# ---------------------------------------------------------------- 6 Scorecard
F = "6 Scorecard"
m(F, "Scorecard Actual Value", """
SWITCH ( SELECTEDVALUE ( ref_targets[kpi_order] ),
    1, [RTT 18w (LM)], 2, [RTT 52w Share (LM)], 3, [DM01 6w (LM)], 4, [FDS (LM)], 5, [CWT31 (LM)],
    6, [CWT62 (LM)], 7, [Util (LM)], 8, [Day Case (LM)], 9, [DNA (LM)], 10, [PIFU (LM)] )""", None)
m(F, "Scorecard Actual", 'VAR x = [Scorecard Actual Value] RETURN IF ( ISBLANK ( x ), BLANK (), FORMAT ( x, "0.0%" ) )')
m(F, "Scorecard Target", 'FORMAT ( SELECTEDVALUE ( ref_targets[target] ), "0%" )')
m(F, "Scorecard Gap", """
VAR x = [Scorecard Actual Value]
VAR t = SELECTEDVALUE ( ref_targets[target] )
VAR hib = SELECTEDVALUE ( ref_targets[polarity] ) = "Higher"
RETURN IF ( ISBLANK ( x ), BLANK (), IF ( hib, x - t, t - x ) * 100 )""", "+0.0;-0.0", "Better (+) or worse (-) than target, percentage points")
m(F, "Scorecard Status", """
VAR k = SELECTEDVALUE ( ref_targets[kpi_order] )
VAR g = [Scorecard Gap]
VAR tol = IF ( k = 2, 0.5, 3 )
RETURN IF ( ISBLANK ( g ), BLANK (), IF ( g >= 0, "On target", IF ( g >= -tol, "Close", "Off target" ) ) )""",
  None, "On target; Close = within 3 pts (0.5 pts for 52-week share); Off target")
m(F, "Scorecard Colour", f"""
SWITCH ( [Scorecard Status], "On target", "{NHS_GREEN}", "Close", "{NHS_WARM_YELLOW}", "Off target", "{NHS_RED}", "{WHITE}" )""")
m(F, "Scorecard Font Colour", f'IF ( [Scorecard Status] = "Close", "{TEXT}", "{WHITE}" )')

# ---------------------------------------------------------------- 7 Formatting helpers
F = "7 Formatting"


def hi_lo(name, measure, column, mode, desc=""):
    agg = "MINX" if mode == "min" else "MAXX"
    m(F, name, f"""
VAR t = [{measure}]
VAR x = {agg} ( ALLSELECTED ( {column} ), [{measure}] )
RETURN IF ( t = x, "{NHS_BLUE}", "{GREY_BAR}" )""", None, desc)


m(F, "Latest Month Colour", f"""
VAR mth = MAX ( dim_date[month_start] )
VAR lmx = CALCULATE ( MAX ( dim_date[month_start] ), ALLSELECTED ( dim_date ) )
RETURN IF ( mth = lmx, "{NHS_BLUE}", "{GREY_BAR}" )""", None, "Latest month in view NHS Blue, other months grey")
m(F, "Wait Group Colour", f"""
VAR g = MIN ( dim_wait_week[wait_group_order] )
RETURN IF ( g <= 3, "{NHS_BLUE}", IF ( g >= 7, "{NHS_RED}", "{GREY_BAR}" ) )""", None, "Within 18 weeks NHS Blue, 52+ weeks red (breach)")
hi_lo("Function 18w Colour", "RTT 18w %", "dim_function[function_short]", "min", "Lowest treatment function")
hi_lo("Procedure DC Colour", "Day Case Gap to Ambition (pts)", "dim_procedure[procedure_short]", "max",
      "Largest gap to the BADS day-case ambition")
hi_lo("Cases per List Colour", "Cases per List", "dim_function[function_short]", "max")
hi_lo("Cancellation Reason Colour", "Cancellations", "fact_theatre_cancellation[reason]", "max")
hi_lo("IMD DNA Colour", "DNA Rate", "dim_imd_quintile[imd_quintile]", "max")
hi_lo("FU Ratio Colour", "Follow-up Ratio", "dim_function[function_short]", "max")
hi_lo("Test 6w Colour", "DM01 6+ %", "dim_test[test]", "max")
hi_lo("Tumour 62 Colour", "62-Day %", "dim_tumour[tumour_group]", "min")
hi_lo("EQ IMD Colour", "EQ 18w %", "dim_imd_quintile[imd_quintile]", "min")
m(F, "WI Curve Colour", f"""
VAR k = MAX ( {WI}[extra_sessions] )
RETURN IF ( k = [Extra Sessions Value], "{NHS_BLUE}", IF ( k = 0, "{NHS_DARK_GREY}", "{GREY_BAR}" ) )""", None,
  "Selected scenario NHS Blue, no change dark grey, other scenarios grey")
m(F, "WI Row Colour", f'IF ( MAX ( {WI}[extra_sessions] ) = [Extra Sessions Value], "{TINT_BLUE}", "{WHITE}" )')
m(F, "Scorecard Gap Colour", f'IF ( [Scorecard Gap] >= 0, "{NHS_GREEN}", "{NHS_RED}" )')

if __name__ == "__main__":
    print(len(M), "measures")
