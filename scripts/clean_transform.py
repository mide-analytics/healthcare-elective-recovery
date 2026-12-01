"""Clean the raw extracts (data/raw) into the star schema used by Power BI and Tableau (data/processed).

Every data-quality rule below is counted and written to docs/05_data_quality_report.md:
  RTT        duplicate submission rows | treatment function names in inconsistent case
  Theatres   duplicate session rows | touch time not recorded | late start entered as negative minutes
  DM01       test names submitted under local aliases
SYNTHETIC DATA - fictional trust.
"""
import os

import numpy as np
import pandas as pd

import config as C

os.makedirs(C.PROC, exist_ok=True)
R = lambda n: os.path.join(C.RAW, n + ".csv.gz")  # noqa: E731
DQ = []


def dq(source, rule, n, action):
    DQ.append((source, rule, int(n), action))


def out(df, name):
    df.to_csv(os.path.join(C.PROC, name + ".csv"), index=False)
    print(f"  {name}: {len(df):,} rows x {df.shape[1]}")


START, END = pd.Timestamp(C.START), pd.Timestamp(C.END)
FN = {f[0].upper(): f[0] for f in C.FUNCTIONS}

# ------------------------------------------------------------------ dimensions
d = pd.DataFrame({"date": pd.date_range(START, END)})
d["fy_start_year"] = np.where(d.date.dt.month >= 4, d.date.dt.year, d.date.dt.year - 1)
d["financial_year"] = d.fy_start_year.astype(str) + "/" + ((d.fy_start_year + 1) % 100).astype(str).str.zfill(2)
d["fy_month_num"] = (d.date.dt.month - 4) % 12 + 1
d["fy_quarter"] = "Q" + ((d.fy_month_num - 1) // 3 + 1).astype(str)
d["fy_year_quarter"] = d.financial_year + " " + d.fy_quarter
d["month_start"] = d.date.dt.to_period("M").dt.start_time
d["year_month"] = d.date.dt.strftime("%Y-%m")
d["month_label"] = d.date.dt.strftime("%b-%y")
d["month_name"] = d.date.dt.strftime("%b")
d["year"] = d.date.dt.year
d["day_of_week"] = d.date.dt.strftime("%a")
d["day_of_week_num"] = d.date.dt.dayofweek + 1
d["is_bank_holiday"] = d.date.isin(pd.to_datetime(C.BANK_HOLIDAYS)).astype(int)
d["is_weekend"] = (d.date.dt.dayofweek >= 5).astype(int)
d["is_working_day"] = ((d.is_weekend == 0) & (d.is_bank_holiday == 0)).astype(int)
ia = np.zeros(len(d), dtype=int)
for a, b in C.INDUSTRIAL_ACTION:
    ia |= ((d.date >= a) & (d.date <= b)).values
d["industrial_action"] = ia
d["month_index"] = (d.date.dt.year - START.year) * 12 + d.date.dt.month - START.month + 1
for c in ("date", "month_start"):
    d[c] = d[c].dt.date
out(d, "dim_date")

site = pd.DataFrame(C.SITES, columns=["site_id", "site_name", "site_short", "site_role", "latitude", "longitude", "elective_theatres"])
site["site_order"] = range(1, len(site) + 1)
out(site, "dim_site")
fn = pd.DataFrame([(f[0], f[1], f[2], int(f[5]), int(f[6])) for f in C.FUNCTIONS],
                  columns=["treatment_function", "function_short", "tfc_code", "surgical", "hub_eligible"])
fn["function_order"] = range(1, len(fn) + 1)
out(fn, "dim_function")
ww = pd.DataFrame({"weeks_waited": range(106)})
ww["wait_label"] = np.where(ww.weeks_waited == 105, "104+", ww.weeks_waited.astype(str))
lo = (ww.weeks_waited.clip(upper=104) // 4) * 4
ww["wait_4w_order"] = lo // 4 + 1
ww["wait_4w"] = np.where(ww.weeks_waited >= 104, "104+", lo.astype(str).str.zfill(2) + "-" + (lo + 3).astype(str).str.zfill(2))
ww["wait_band"] = pd.cut(ww.weeks_waited, [-1, 17, 51, 64, 999], labels=["Within 18 weeks", "18-52 weeks", "52-65 weeks", "Over 65 weeks"]).astype(str)
ww["wait_band_order"] = pd.cut(ww.weeks_waited, [-1, 17, 51, 64, 999], labels=[1, 2, 3, 4]).astype(int)
ww["within_18"] = (ww.weeks_waited < 18).astype(int)
GRP = [(0, 5, "<6w"), (6, 11, "6-11"), (12, 17, "12-17"), (18, 25, "18-25"), (26, 35, "26-35"), (36, 51, "36-51"), (52, 64, "52-64"),
       (65, 77, "65-77"), (78, 999, "78+")]
ww["wait_group"] = [next(lab for lo_, hi_, lab in GRP if lo_ <= x <= hi_) for x in ww.weeks_waited]
ww["wait_group_order"] = [next(i + 1 for i, (lo_, hi_, _) in enumerate(GRP) if lo_ <= x <= hi_) for x in ww.weeks_waited]
out(ww, "dim_wait_week")
out(pd.DataFrame({"imd_quintile": C.IMD_Q, "imd_order": range(1, 6), "core20": [1, 0, 0, 0, 0]}), "dim_imd_quintile")
out(pd.DataFrame({"age_band": C.AGE_BANDS, "age_order": range(1, 6)}), "dim_age_band")
out(pd.DataFrame([(t[0], t[1], int(t[4])) for t in C.DIAG_TESTS], columns=["test", "modality_group", "cdc_eligible"]).assign(test_order=range(1, len(C.DIAG_TESTS) + 1)), "dim_test")
out(pd.DataFrame({"tumour_group": [t[0] for t in C.TUMOURS], "tumour_order": range(1, len(C.TUMOURS) + 1)}), "dim_tumour")

# ------------------------------------------------------------------ RTT
rtt = pd.read_csv(R("rtt_incomplete_weekly_bins"))
bad = ~rtt.treatment_function.isin(FN.values())
dq("RTT", "Treatment function name in inconsistent case", bad.sum(), "Mapped to the TFC name list")
rtt["treatment_function"] = rtt.treatment_function.str.upper().map(FN)
n0 = len(rtt)
rtt = rtt.drop_duplicates()
dq("RTT", "Duplicate submission rows (same month, site, function, weeks waited)", n0 - len(rtt), "Removed")
rtt = rtt.groupby(["period", "site_code", "treatment_function", "weeks_waited"], as_index=False).pathways.sum()
out(rtt.rename(columns={"period": "month_start", "site_code": "site_id"}), "fact_rtt_waiting")
fl = pd.read_csv(R("rtt_clock_flows")).rename(columns={"month": "month_start", "site_code": "site_id"})
out(fl, "fact_rtt_flows")
eq = pd.read_csv(R("rtt_equity_split")).rename(columns={"month": "month_start"})
out(eq, "fact_rtt_equity")

# ------------------------------------------------------------------ theatres
s = pd.read_csv(R("theatre_sessions"))
n0 = len(s)
s = s.drop_duplicates("session_id")
dq("Theatres", "Duplicate session rows (same session_id)", n0 - len(s), "Removed")
neg = s.late_start_min < 0
dq("Theatres", "Late start recorded as negative minutes (time entered before the planned start)", neg.sum(), "Set to 0 (on-time start)")
s.loc[neg, "late_start_min"] = 0
miss = s.touch_time_min.isna() & (s.cases_done > 0)
dq("Theatres", "Touch time not recorded for a session with cases", miss.sum(), "Excluded from utilisation (touch_valid = 0); cases still counted")
s["touch_valid"] = (~miss).astype(int)
s["touch_time_min"] = s.touch_time_min.fillna(0)
s["capped_touch_min"] = np.minimum(s.touch_time_min, s.planned_minutes)
canc = pd.read_csv(R("theatre_cancellations"))
canc = canc[canc.session_id.isin(s.session_id)].drop_duplicates()
s = s.merge(canc.groupby("session_id").size().rename("cancellations"), on="session_id", how="left").fillna({"cancellations": 0})
s["cancellations"] = s.cancellations.astype(int)
s = s.rename(columns={"site_code": "site_id", "specialty": "treatment_function"})
out(s, "fact_theatre_session")
out(canc.rename(columns={"site_code": "site_id", "specialty": "treatment_function"}), "fact_theatre_cancellation")
act = pd.read_csv(R("elective_activity")).rename(columns={"month": "month_start", "site_code": "site_id", "specialty": "treatment_function"})
tariff = {p[0]: p[4] for p in C.PROCEDURES}
act["bads_basket"] = act.procedure.isin(tariff).astype(int)
act["value_gbp"] = act.spells * act.procedure.map(tariff).fillna(2600) * np.where(act.patient_class == "Day case", 1.0, 1.12)
act["value_gbp"] = act.value_gbp.round(0).astype(int)
proc = act.groupby(["procedure", "treatment_function"], as_index=False).bads_basket.max()
amb = {p[0]: p[3] for p in C.PROCEDURES}
proc["bads_day_case_ambition"] = proc.procedure.map(amb)
proc["tariff_gbp"] = proc.procedure.map(tariff).fillna(2600).astype(int)
SHORT = {"Laparoscopic cholecystectomy": "Lap cholecystectomy", "Laparoscopic hysterectomy": "Lap hysterectomy",
         "TURBT (bladder tumour)": "TURBT", "Dental extraction (GA)": "Dental extraction", "Inguinal hernia repair": "Inguinal hernia",
         "Carpal tunnel release": "Carpal tunnel"}
proc["procedure_short"] = proc.procedure.map(SHORT).fillna(proc.procedure)
proc["procedure_short"] = proc.procedure_short.str.replace(r"^Other (.*) procedure$", lambda m: "Other " + m.group(1).split()[0], regex=True)
proc = proc.sort_values(["bads_basket", "treatment_function", "procedure"], ascending=[False, True, True])
proc["procedure_order"] = range(1, len(proc) + 1)
out(proc, "dim_procedure")
out(act, "fact_elective_activity")

# ------------------------------------------------------------------ outpatients, diagnostics, cancer
op = pd.read_csv(R("outpatient_activity")).rename(columns={"month": "month_start", "site_code": "site_id"})
out(op, "fact_outpatient")
dg = pd.read_csv(R("diagnostics_dm01")).rename(columns={"month": "month_start", "site_code": "site_id"})
alias = {"NOUS": "Non-obstetric ultrasound", "ECHO": "Echocardiography", "Magnetic Resonance Imaging": "MRI"}
bad = dg.test.isin(alias)
dq("DM01", "Test submitted under a local alias (NOUS, ECHO, ...)", bad.sum(), "Mapped to the national DM01 test names")
dg["test"] = dg.test.replace(alias)
out(dg.drop(columns=["modality_group", "cdc_eligible"]), "fact_diagnostics")
cw = pd.read_csv(R("cancer_waiting_times")).rename(columns={"month": "month_start"})
out(cw, "fact_cancer")

# ------------------------------------------------------------------ what-if (actual Apr-Oct 2026 + projections Nov-26 to Mar-27)
wi = pd.read_csv(R("whatif_projection")).rename(columns={"month": "month_start", "extra_sessions_per_week": "extra_sessions"})
wi["is_projection"] = 1
act26 = rtt[rtt.period >= "2026-04-01"].copy()
act26["w18"] = np.where(act26.weeks_waited < 18, act26.pathways, 0)
act26["w52"] = np.where(act26.weeks_waited >= 52, act26.pathways, 0)
act26["w65"] = np.where(act26.weeks_waited >= 65, act26.pathways, 0)
a = act26.groupby(["period", "treatment_function"], as_index=False)[["pathways", "w18", "w52", "w65"]].sum()
a = a.rename(columns={"period": "month_start", "w18": "within_18", "w52": "over_52", "w65": "over_65"})
a = pd.concat([a.assign(extra_sessions=k) for k in sorted(wi.extra_sessions.unique())])
a["is_projection"] = 0
wi = pd.concat([a, wi], ignore_index=True)
wi["month_label"] = pd.to_datetime(wi.month_start).dt.strftime("%b-%y")
wi["month_order"] = pd.to_datetime(wi.month_start).dt.year * 12 + pd.to_datetime(wi.month_start).dt.month
out(wi[["extra_sessions", "month_start", "month_label", "month_order", "treatment_function", "is_projection", "pathways", "within_18",
        "over_52", "over_65"]], "fact_whatif")

# ------------------------------------------------------------------ references
T = C.TARGETS
traj = []
for mth in pd.date_range(START, END, freq="MS"):
    fy = mth.year if mth.month >= 4 else mth.year - 1
    k = (mth.month - 4) % 12
    s0, s1 = {2024: (0.585, 0.62), 2025: (0.605, T["rtt_18w_mar26"]), 2026: (0.64, T["rtt_18w_mar27"])}[fy]
    c0, c1 = {2024: (0.68, 0.70), 2025: (0.70, T["cwt_62d_mar26"]), 2026: (0.75, T["cwt_62d_mar27"])}[fy]
    traj.append((mth.date(), round(s0 + (s1 - s0) * k / 11, 4), round(c0 + (c1 - c0) * k / 11, 4), T["fds"], T["dm01_6w_2627"]))
out(pd.DataFrame(traj, columns=["month_start", "rtt_18w_trajectory", "cwt_62d_trajectory", "fds_target", "dm01_target"]), "ref_trajectory")
ref = [
    (1, "RTT within 18 weeks", "Higher", T["rtt_18w_mar27"], "65% by March 2026; 70% national for March 2027 (each trust +7 pts or 65%); 92% standard by March 2029"),
    (2, "RTT waits over 52 weeks (share)", "Lower", T["rtt_52w_share"], "Under 1% of the waiting list by March 2027"),
    (3, "Diagnostics waiting 6+ weeks (DM01)", "Lower", T["dm01_6w_2627"], "14% national 2026/27; 1% constitutional standard by March 2029"),
    (4, "Cancer 28-day Faster Diagnosis", "Higher", T["fds"], "80% (Medium Term Planning Framework)"),
    (5, "Cancer 31-day treatment", "Higher", T["cwt_31d"], "94% by March 2027; 96% standard"),
    (6, "Cancer 62-day treatment", "Higher", T["cwt_62d_mar27"], "75% by March 2026; 80% by March 2027; 85% standard"),
    (7, "Capped theatre utilisation", "Higher", T["theatre_util"], "GIRFT / Model Hospital 85% ambition"),
    (8, "Day-case rate (BADS basket)", "Higher", T["day_case"], "BADS / GIRFT 85% ambition across the basket"),
    (9, "Outpatient DNA rate", "Lower", T["dna_local"], "Local ambition (national average ~6-7%)"),
    (10, "Outpatients moved to PIFU", "Higher", T["pifu"], "5% of outpatient attendances (2023/24 planning guidance)"),
]
out(pd.DataFrame(ref, columns=["kpi_order", "kpi", "polarity", "target", "standard"]), "ref_targets")

# ------------------------------------------------------------------ data-quality report
L = ["# 05 Data quality report", "",
     "Generated by `scripts/clean_transform.py` from the raw extracts in `data/raw/`. The issues were injected on purpose by "
     "`scripts/generate_data.py` to mirror the recording problems seen in real WLMDS / RTT, theatre-system and DM01 returns.", "",
     "| Source | Rule | Rows affected | Action |", "|---|---|---:|---|"]
L += [f"| {s_} | {r} | {n:,} | {a_} |" for s_, r, n, a_ in DQ]
L += ["", f"Theatre sessions after cleaning: {len(s):,}. On-the-day cancellations: {len(canc):,}. "
          f"RTT month-end rows (site x function x week waited): {len(rtt):,}.", "",
      "Theatre utilisation uses `touch_valid = 1` sessions only, so a missing touch time lowers neither the numerator nor the "
      "denominator; it is chased with the theatre team rather than guessed."]
with open(os.path.join(C.DOCS, "05_data_quality_report.md"), "w") as fh:
    fh.write("\n".join(L) + "\n")
print("DQ rules:", len(DQ))
