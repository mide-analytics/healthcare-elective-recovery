"""Shared page catalogue for both tools: page names, banner text, KPI tiles, card titles/positions and narratives.

design.py draws the backgrounds from this, build_report.py (Power BI) and build_tableau.py (Tableau) place the live visuals
on top using the same rectangles, so the two dashboards read the same.  Card grid = 12 columns x 2 rows.
SYNTHETIC DATA - Calderbrook Teaching Hospitals NHS Trust is fictional.
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
F = json.load(open(os.path.join(ROOT, "reports", "findings.json")))


def pc(x, d=1):
    return f"{x * 100:.{d}f}%"


TRUST = "Calderbrook Teaching Hospitals NHS Trust"
EYEBROW = "CALDERBROOK TEACHING HOSPITALS NHS TRUST  \u00b7  PLANNED CARE & ELECTIVE RECOVERY"
FOOTER = ("Synthetic data calibrated to NHS England published statistics (RTT, DM01 diagnostics, cancer waiting times). "
          "Calderbrook Teaching Hospitals NHS Trust, Kirkmoor & Calder ICB and West Moors Cancer Alliance are fictional.")
SCEN_TAB = 20   # Tableau what-if tiles show this many extra sessions a week (Power BI: slicer, default 20)

# key, nav label, icon, banner title, banner subtitle
PAGES = [
    ("overview", "Overview", "home", "Elective recovery overview",
     "Referral to treatment, diagnostics and cancer across Royal Infirmary, Ellerby General, Thornsett Hub and Hebley CDC  \u00b7  latest month vs last year"),
    ("rtt", "RTT", "list", "Waiting list & RTT",
     "Incomplete pathways at month end by weeks waited, treatment function and site (RTT / WLMDS)"),
    ("theatres", "Theatres", "scalpel", "Theatres & day case",
     "Elective theatre lists: capped utilisation, cases per list, on-the-day cancellations and BADS day-case rates"),
    ("outpatients", "Outpatients", "stethoscope", "Outpatients",
     "First and follow-up attendances, did not attend, patient-initiated follow-up (PIFU) and virtual care"),
    ("diagnostics", "Diagnostics", "microscope", "Diagnostics & cancer",
     "DM01 six-week waits by test, Hebley community diagnostic centre activity and cancer waiting times standards"),
    ("scenarios", "Scenarios", "sliders", "Scenarios & equity",
     "What-if: extra theatre sessions a week to March 2027  \u00b7  waiting-list equity by deprivation and age"),
]
PAGE_NAMES = {"overview": "Overview", "rtt": "Waiting List & RTT", "theatres": "Theatres & Day Case", "outpatients": "Outpatients",
              "diagnostics": "Diagnostics & Cancer", "scenarios": "Scenarios & Equity"}

# KPI tiles: key, label (upper-case pill), icon, footnote
TILES = {
    "overview": [("ov_18w", "RTT WITHIN 18 WEEKS", "calendar", "Target 65% Mar-26 \u00b7 70% Mar-27"),
                 ("ov_list", "WAITING LIST", "list", "Incomplete pathways \u00b7 lower is better"),
                 ("ov_52", "WAITING 52+ WEEKS", "hourglass", "Under 1% of the list by Mar-27"),
                 ("ov_dm01", "DIAGNOSTICS 6+ WEEKS", "microscope", "DM01 \u00b7 national 14% in 2026/27"),
                 ("ov_fds", "CANCER 28-DAY FDS", "ribbon", "Faster Diagnosis Standard \u00b7 80%"),
                 ("ov_62", "CANCER 62-DAY", "ribbon", "Target 75% Mar-26 \u00b7 80% Mar-27")],
    "rtt": [("rt_list", "WAITING LIST", "list", "Incomplete pathways \u00b7 lower is better"),
            ("rt_18w", "WITHIN 18 WEEKS", "calendar", "Target 70% by March 2027"),
            ("rt_med", "MEDIAN WAIT", "clock", "Weeks \u00b7 lower is better"),
            ("rt_p92", "92ND PERCENTILE WAIT", "stopwatch", "Weeks \u00b7 18 at the 92% standard"),
            ("rt_52", "WAITING 52+ WEEKS", "hourglass", "Under 1% of the list by Mar-27"),
            ("rt_65", "WAITING 65+ WEEKS", "warning", "Zero ambition \u00b7 lower is better")],
    "theatres": [("th_util", "CAPPED UTILISATION", "gauge", "GIRFT ambition 85%"),
                 ("th_cases", "CASES PER LIST", "scalpel", "Elective lists \u00b7 higher is better"),
                 ("th_dc", "DAY-CASE RATE", "sun", "BADS basket \u00b7 ambition 85%"),
                 ("th_canc", "ON-THE-DAY CANCELLATIONS", "clipboardx", "Of booked cases \u00b7 lower is better"),
                 ("th_late", "LATE STARTS", "clock", "Mean minutes \u00b7 lower is better"),
                 ("th_spells", "ELECTIVE SPELLS", "bed", "In month \u00b7 day case + ordinary")],
    "outpatients": [("op_first", "FIRST APPOINTMENTS", "people", "Attended in month"),
                    ("op_fu", "FOLLOW-UP RATIO", "week", "Follow-ups per first \u00b7 lower is better"),
                    ("op_dna", "DID NOT ATTEND", "exit", "Local ambition 5%"),
                    ("op_pifu", "MOVED TO PIFU", "check", "Of attendances \u00b7 ambition 5%"),
                    ("op_virt", "VIRTUAL APPOINTMENTS", "monitor", "Of attendances \u00b7 ambition 25%"),
                    ("op_dnaq1", "DNA \u00b7 MOST DEPRIVED", "percent", "IMD quintile 1 \u00b7 lower is better")],
    "diagnostics": [("dg_6w", "DIAGNOSTICS 6+ WEEKS", "microscope", "DM01 \u00b7 national 14% in 2026/27"),
                    ("dg_list", "DIAGNOSTIC WAITING LIST", "list", "Patients waiting \u00b7 12 key tests"),
                    ("dg_cdc", "CDC TESTS", "hospital", "Hebley CDC \u00b7 in month"),
                    ("ca_fds", "CANCER 28-DAY FDS", "ribbon", "Faster Diagnosis Standard \u00b7 80%"),
                    ("ca_31", "CANCER 31-DAY", "ribbon", "Target 94% by March 2027"),
                    ("ca_62", "CANCER 62-DAY", "ribbon", "Target 80% by March 2027")],
    "scenarios": [("wi_18w", "18 WEEKS \u00b7 MAR-27", "sliders", "Scenario vs no extra sessions"),
                  ("wi_52", "52+ WEEKS \u00b7 MAR-27", "hourglass", "Scenario vs no extra sessions"),
                  ("wi_list", "WAITING LIST \u00b7 MAR-27", "list", "Scenario vs no extra sessions"),
                  ("eq_gap", "18-WEEK GAP \u00b7 DEPRIVATION", "scales", "Q5 minus Q1, pts \u00b7 lower is better"),
                  ("eq_52", "LONG WAITS \u00b7 MOST DEPRIVED", "people", "Share of 52+ week waits from Q1"),
                  ("eq_age", "18 WEEKS \u00b7 AGED 80+", "userclock", "Patients aged 80 and over")],
}
TILE_FOOT_TABLEAU = {"wi_18w": f"{SCEN_TAB} extra sessions a week vs none", "wi_52": f"{SCEN_TAB} extra sessions a week vs none",
                     "wi_list": f"{SCEN_TAB} extra sessions a week vs none"}

# cards: key, title, subtitle, (col, colspan, row, rowspan)
CARDS = {
    "overview": [("ov_trend", "18-week performance against trajectory", "Trust, month end  \u00b7  trajectory 65% Mar-26, 70% Mar-27", (0, 7, 0, 1)),
                 ("ov_score", "Elective, diagnostics & cancer scorecard", "Latest month in view vs 2026/27 targets", (7, 5, 0, 1)),
                 ("ov_list", "Waiting list size", "Incomplete pathways at month end  \u00b7  latest month highlighted", (0, 4, 1, 1)),
                 ("ov_cancer", "Cancer waiting times", "Trust, monthly  \u00b7  28-day FDS and 62-day", (4, 4, 1, 1)),
                 ("ov_story", "What the data says", "", (8, 4, 1, 1))],
    "rtt": [("rt_dist", "Waiting list by weeks waited", "Latest month in view  \u00b7  52+ weeks in red", (0, 5, 0, 1)),
            ("rt_flow", "Clock starts and clock stops", "Monthly  \u00b7  new pathways vs pathways completed", (5, 4, 0, 1)),
            ("rt_func", "18-week performance by treatment function", "Latest month in view  \u00b7  lowest highlighted", (9, 3, 0, 2)),
            ("rt_long", "Long waiters", "Pathways waiting 52+ weeks at month end", (0, 5, 1, 1)),
            ("rt_story", "What the data says", "", (5, 4, 1, 1))],
    "theatres": [("th_trend", "Capped theatre utilisation by site", "Monthly  \u00b7  GIRFT 85% ambition", (0, 5, 0, 1)),
                 ("th_canc", "On-the-day cancellations by reason", "Selected period  \u00b7  share of cancelled cases", (5, 4, 0, 1)),
                 ("th_dc", "Day-case rate by procedure", "BADS basket  \u00b7  largest gap to ambition highlighted", (9, 3, 0, 2)),
                 ("th_spec", "Cases per list by specialty", "Selected period, elective lists  \u00b7  highest highlighted", (0, 5, 1, 1)),
                 ("th_story", "What the data says", "", (5, 4, 1, 1))],
    "outpatients": [("op_trend", "Outpatient attendances", "Monthly  \u00b7  first and follow-up", (0, 5, 0, 1)),
                    ("op_imd", "DNA rate by deprivation", "Selected period  \u00b7  IMD quintile, most deprived highlighted", (5, 4, 0, 1)),
                    ("op_fu", "Follow-up ratio by treatment function", "Selected period  \u00b7  follow-ups per first, highest highlighted", (9, 3, 0, 2)),
                    ("op_pifu", "Patient-initiated follow-up", "Share of attendances moved to PIFU, monthly  \u00b7  ambition 5%", (0, 5, 1, 1)),
                    ("op_story", "What the data says", "", (5, 4, 1, 1))],
    "diagnostics": [("dg_trend", "Diagnostics waiting 6+ weeks", "Monthly  \u00b7  Hebley CDC 7-day opening Oct-25  \u00b7  national 14%", (0, 5, 0, 1)),
                    ("ca_trend", "Cancer standards", "Trust, monthly  \u00b7  FDS, 31-day and 62-day", (5, 4, 0, 1)),
                    ("dg_test", "Waiting 6+ weeks by test", "Latest month in view  \u00b7  worst highlighted", (9, 3, 0, 2)),
                    ("ca_tumour", "62-day performance by tumour group", "Selected period  \u00b7  lowest highlighted", (0, 5, 1, 1)),
                    ("dg_story", "What the data says", "", (5, 4, 1, 1))],
    "scenarios": [("wi_curve", "18 weeks at March 2027 by extra sessions", "Modelled  \u00b7  extra theatre sessions a week (with outpatient capacity)", (0, 5, 0, 1)),
                  ("wi_path", "Projected 18-week path to March 2027", "Actual to Oct-26, then modelled  \u00b7  no change vs scenario", (5, 4, 0, 1)),
                  ("wi_table", "Scenario summary, March 2027", "Modelled  \u00b7  selected scenario highlighted", (9, 3, 0, 2)),
                  ("eq_imd", "18-week performance by deprivation", "Latest month in view  \u00b7  IMD quintile", (0, 5, 1, 1)),
                  ("wi_story", "What the data says", "", (5, 4, 1, 1))],
}

RT, RL, RP = F["rtt"]["latest"], F["rtt"]["py"], F["rtt"]["mar26"]
TH, OP = F["theatre"]["2026/27 YTD"], F["op"]["2026/27 YTD"]
W0, W20, W40 = F["whatif"]["0"], F["whatif"][str(SCEN_TAB)], F["whatif"]["40"]
CL = F["cancer"]["latest"]
STORY = {
    "overview": [
        ("Where we are", f"{pc(RT['w18'])} of {RT['list']:,} pathways were within 18 weeks in {F['latest_month']} (England 65.8%). "
                         f"March 2026 reached {pc(RP['w18'])}, short of the 65% target."),
        ("Long waits falling", f"52+ week waits fell from {F['rtt']['apr24']['o52']:,} (Apr-24) to {RT['o52']:,}, "
                               f"{pc(RT['o52_share'])} of the list against the 1% March 2027 goal."),
        ("Diagnostics & cancer", f"DM01 6+ week waits are down to {pc(F['dm01']['latest'])} since Hebley CDC opened 7 days; "
                                 f"cancer 62-day is {pc(CL['d62'])} vs 80% by March 2027."),
    ],
    "rtt": [
        ("Shape of the list", f"Median wait {RT['median_weeks']:.0f} weeks; 92nd percentile {RT['p92_weeks']:.0f} weeks "
                              f"(England 37.7). The list shrank by {RL['list'] - RT['list']:,} pathways in a year."),
        ("Where the waits are", f"{F['rtt_worst_function']} is lowest at {pc(F['rtt_worst_value'], 0)} within 18 weeks; "
                                f"{F['o52_top_function']} holds {pc(F['o52_top_share'], 0)} of 52+ week waits."),
        ("Validation", f"The Jan-Feb 2026 validation sprint closed about {F['validation_sprint_removals']:,} extra pathways "
                       "that no longer needed treatment."),
    ],
    "theatres": [
        ("The hub works", f"Thornsett Surgical Hub runs at {pc(F['util_by_site_fy2627']['TSH'], 0)} capped utilisation vs "
                          f"{pc(F['util_by_site_fy2627']['CRI'], 0)} (Royal Infirmary) and {pc(F['util_by_site_fy2627']['EGH'], 0)} (Ellerby)."),
        ("Lost cases", f"{pc(TH['canc_rate'], 1)} of booked cases are cancelled on the day; at the acute sites "
                       f"{pc(F['canc_no_bed_share_acute'], 0)} are for no ward bed."),
        ("Day case", f"BADS day-case rate {pc(F['day_case']['2026/27 YTD'])} in 2026/27; {F['day_case_biggest_gap']} has the "
                     f"widest gap to ambition ({F['day_case_biggest_gap_pts']:.0f} pts)."),
    ],
    "outpatients": [
        ("Fewer follow-ups", f"Follow-ups per first fell from {F['op']['2024/25']['fu_ratio']:.2f} to {OP['fu_ratio']:.2f}; "
                             f"PIFU reached {pc(F['op_latest']['pifu'])} of attendances (ambition 5%)."),
        ("DNA and deprivation", f"Patients from the most deprived fifth miss {pc(F['dna_by_imd_fy2627']['Q1 most deprived'])} of "
                                f"appointments vs {pc(F['dna_by_imd_fy2627']['Q5 least deprived'])} in the least deprived."),
        ("Virtual", f"{pc(F['op_latest']['virtual'], 0)} of attendances are virtual, close to the 25% ambition; virtual DNA rates "
                    "are about a quarter lower."),
    ],
    "diagnostics": [
        ("CDC effect", f"DM01 6+ week waits fell from {pc(F['dm01']['pre_cdc_fy2526_h1'], 0)} (H1 2025/26) to {pc(F['dm01']['latest'])}; "
                       f"Hebley CDC now does {pc(F['cdc_share_tests_latest'], 0)} of tests."),
        ("Hardest tests", f"{F['dm01_worst_test']} ({pc(F['dm01_worst_value'], 0)}), sleep studies and endoscopy wait longest; "
                          f"CT waits least ({pc(F['dm01_by_test']['CT'])})."),
        ("Cancer", f"FDS {pc(CL['fds'])}, 31-day {pc(CL['d31'])}, 62-day {pc(CL['d62'])}. {F['cwt62_worst_tumour']} is lowest on "
                   f"62-day at {pc(F['cwt62_worst_value'], 0)} in 2026/27."),
    ],
    "scenarios": [
        ("No change", f"On current capacity 18-week performance is {pc(W0['w18'])} in March 2027, short of 70%, with "
                      f"{W0['o52']:,} waiting 52+ weeks ({pc(W0['o52_share'])})."),
        ("Extra sessions", f"{SCEN_TAB} extra theatre sessions a week lift it to {pc(W20['w18'])}; 40 reach {pc(W40['w18'])}. "
                           "Capacity alone does not close the gap: demand and validation matter too."),
        ("Equity", f"Q1 (most deprived) patients are {pc(F['q1_share_of_list'], 0)} of the list but {pc(F['o52_share_from_q1'], 0)} of "
                   f"52+ week waits; the 18-week gap to Q5 is {F['rtt_imd_gap_pts']:.0f} pts."),
    ],
}

# ---------------------------------------------------------------------------- layout (pixels)
LAYOUT = {
    "pbi": dict(W=1920, H=1080, rail=104, x0=124, x1=1896, banner=(16, 140), filters=(152, 214), tiles=(226, 376), grid=(392, 1042),
                gap=16, footer=1050, nav_y0=124, nav_h=100, emblem=56, title_px=36, sub_px=17, eyebrow_px=13,
                pill_px=12, tile_foot_px=12, card_title_px=17, card_sub_px=12.5, card_head=56, radius=14),
    "tab": dict(W=1600, H=1000, rail=96, x0=112, x1=1588, banner=(12, 108), filters=(118, 172), tiles=(182, 314), grid=(326, 966),
                gap=12, footer=972, nav_y0=104, nav_h=90, emblem=48, title_px=28, sub_px=14, eyebrow_px=11,
                pill_px=10.5, tile_foot_px=10.5, card_title_px=14.5, card_sub_px=11, card_head=46, radius=12),
}


def tile_rects(tool, n=6):
    L = LAYOUT[tool]
    w = (L["x1"] - L["x0"] - (n - 1) * L["gap"]) / n
    y0, y1 = L["tiles"]
    return [(round(L["x0"] + i * (w + L["gap"])), y0, round(L["x0"] + i * (w + L["gap"]) + w), y1) for i in range(n)]


def card_rect(tool, pos):
    L = LAYOUT[tool]
    c, cs, r, rs = pos
    gx, gy = L["gap"], L["gap"]
    cw = (L["x1"] - L["x0"] - 11 * gx) / 12
    y0, y1 = L["grid"]
    rh = (y1 - y0 - gy) / 2
    x = L["x0"] + c * (cw + gx)
    w = cs * cw + (cs - 1) * gx
    y = y0 + r * (rh + gy)
    h = rs * rh + (rs - 1) * gy
    return round(x), round(y), round(x + w), round(y + h)


def card_body(tool, pos, pad=10):
    """Area inside a card below its baked title/subtitle, for the live visual."""
    L = LAYOUT[tool]
    x0, y0, x1, y1 = card_rect(tool, pos)
    return x0 + pad, y0 + L["card_head"], x1 - pad, y1 - pad // 2 - 4


def tile_slots(tool, rect):
    """value box and delta box inside a KPI tile (pill + icon + footnote are baked into the background)."""
    x0, y0, x1, y1 = rect
    if tool == "pbi":
        return (x0 + 12, y0 + 46, x1 - 70, y0 + 100), (x0 + 12, y0 + 100, x1 - 8, y0 + 124)
    return (x0 + 8, y0 + 34, x1 - 52, y0 + 106), None


def nav_rects(tool):
    L = LAYOUT[tool]
    return [(0, L["nav_y0"] + i * L["nav_h"], L["rail"], L["nav_y0"] + (i + 1) * L["nav_h"]) for i in range(len(PAGES))]


def filter_rect(tool):
    L = LAYOUT[tool]
    return L["x0"], L["filters"][0], L["x1"], L["filters"][1]


# Tableau-specific card subtitles (Tableau highlights are static; what-if fixed scenario)
TAB_SUBTITLE = {
    "wi_path": f"Actual to Oct-26, then modelled  \u00b7  no change vs {SCEN_TAB} extra sessions a week",
    "wi_table": f"Modelled  \u00b7  {SCEN_TAB}-session scenario highlighted",
    "rt_func": "Latest month  \u00b7  lowest highlighted",
    "dg_test": "Latest month  \u00b7  worst highlighted",
}
