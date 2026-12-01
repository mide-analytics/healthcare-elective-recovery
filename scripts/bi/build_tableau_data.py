"""Build the Tableau extract tables (tableau/data/tb_*.csv) from data/processed.

Every table is monthly (or a small snapshot) so the packaged workbook stays light. Monthly tables carry 'Py ...'
columns = the same row's value twelve months earlier, so the KPI tiles can compare the latest month in view with the
same month last year even when the Month range filter excludes last year.
SYNTHETIC DATA - Calderbrook Teaching Hospitals NHS Trust is fictional.
"""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import config as C  # noqa: E402

P = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "tableau", "data")
os.makedirs(OUT, exist_ok=True)


def rd(name, **kw):
    return pd.read_csv(os.path.join(P, name + ".csv"), **kw)


dd = rd("dim_date", parse_dates=["date", "month_start"])
site = rd("dim_site")
fn = rd("dim_function")
imd = rd("dim_imd_quintile")
SITE_NAME = dict(zip(site.site_id, site.site_short))
MONTHS = sorted(dd.month_start.unique())
FY = dict(zip(dd.month_start, dd.financial_year))


def add_py(df, keys, cols):
    """Append 'Py <col>' = value of the same key 12 months earlier (complete grids, so missing = no data)."""
    prev = df[keys + ["Month"] + cols].copy()
    prev["Month"] = prev["Month"] + pd.DateOffset(months=12)
    prev = prev.rename(columns={c: "Py " + c for c in cols})
    out = df.merge(prev, on=keys + ["Month"], how="left")
    first = MONTHS[0] + pd.DateOffset(months=12)
    for c in cols:   # first 12 months: no comparison (blank), later months: 0 where the grid had no activity
        out.loc[out.Month >= first, "Py " + c] = out.loc[out.Month >= first, "Py " + c].fillna(0)
    return out


def grid(**dims):
    idx = pd.MultiIndex.from_product(list(dims.values()), names=list(dims.keys()))
    return idx.to_frame(index=False)


def fy(m):
    m = pd.Timestamp(m)
    y = m.year if m.month >= 4 else m.year - 1
    return f"{y}/{str(y + 1)[2:]}"


def finish(df, name):
    df = df.copy()
    df["Financial Year"] = df.Month.map(fy)
    df["Month"] = df.Month.dt.strftime("%Y-%m-%d")
    for c in df.columns:
        if df[c].dtype.kind == "f":
            df[c] = df[c].round(4)
            if np.allclose(df[c].dropna() % 1, 0):
                df[c] = df[c].astype("Int64")
    df.to_csv(os.path.join(OUT, name + ".csv"), index=False)
    print(f"{name:22s} {len(df):7,d} rows  {len(df.columns):3d} cols")
    return df



FN = dict(zip(fn.treatment_function, fn.function_short))
FUNCS = fn.function_short.tolist()
SITES_ALL = site.site_short.tolist()
LAST = MONTHS[-1]
FY_LAST = fy(LAST)


def month_col(df, col="month_start"):
    df = df.rename(columns={col: "Month"})
    df["Month"] = pd.to_datetime(df["Month"]).values.astype("datetime64[M]")
    return df


def fill_grid(agg, keys, **dims):
    g = grid(Month=MONTHS, **dims)
    out = g.merge(agg, on=["Month"] + list(dims), how="left")
    num = [c for c in out.columns if c not in ["Month"] + list(dims)]
    out[num] = out[num].fillna(0)
    return out


# ------------------------------------------------------------------ RTT waiting list (month x site x function x wait group)
ww = rd("dim_wait_week")
rtt = month_col(rd("fact_rtt_waiting")).merge(ww[["weeks_waited", "wait_group", "wait_group_order"]], on="weeks_waited")
rtt["Site"] = rtt.site_id.map(SITE_NAME)
rtt["Treatment Function"] = rtt.treatment_function.map(FN)
rtt["w18"] = np.where(rtt.weeks_waited < 18, rtt.pathways, 0)
rtt["o52"] = np.where(rtt.weeks_waited >= 52, rtt.pathways, 0)
rtt["o65"] = np.where(rtt.weeks_waited >= 65, rtt.pathways, 0)


def trust_pctl(df, q):
    out = {}
    for m, g in df.groupby("Month"):
        s = g.groupby("weeks_waited").pathways.sum().sort_index()
        c = s.cumsum()
        tgt = q * s.sum()
        idx = int((c >= tgt).idxmax())
        lo = c.get(idx - 1, 0) if idx > 0 else 0
        out[m] = round(idx + (tgt - lo) / (c[idx] - lo) - 0.5, 2)
    return out


MED, P92 = trust_pctl(rtt, 0.5), trust_pctl(rtt, 0.92)
agg = rtt.groupby(["Month", "Site", "Treatment Function", "wait_group"]).agg(
    Pathways=("pathways", "sum"), W18=("w18", "sum"), O52=("o52", "sum"), O65=("o65", "sum")).reset_index()
agg = agg.rename(columns={"wait_group": "Wait Group", "W18": "Within 18 Weeks", "O52": "Over 52 Weeks", "O65": "Over 65 Weeks"})
groups = ww.drop_duplicates("wait_group").sort_values("wait_group_order")
tr = fill_grid(agg, None, Site=["Royal Infirmary", "Ellerby General"], **{"Treatment Function": FUNCS},
               **{"Wait Group": groups.wait_group.tolist()})
tr = add_py(tr, ["Site", "Treatment Function", "Wait Group"], ["Pathways", "Within 18 Weeks", "Over 52 Weeks", "Over 65 Weeks"])
tr["Wait Group Order"] = tr["Wait Group"].map(dict(zip(groups.wait_group, groups.wait_group_order)))
tr["Wait Colour Group"] = np.where(tr["Wait Group Order"] <= 3, "Within 18 weeks", np.where(tr["Wait Group Order"] >= 7, "52+ weeks", "18 to 51 weeks"))
tr["Trust Median Weeks"] = tr.Month.map(MED)
tr["Trust P92 Weeks"] = tr.Month.map(P92)
tr["Py Trust Median Weeks"] = (tr.Month - pd.DateOffset(months=12)).map(MED)
tr["Py Trust P92 Weeks"] = (tr.Month - pd.DateOffset(months=12)).map(P92)
lf = tr[tr.Month == LAST].groupby("Treatment Function")[["Within 18 Weeks", "Pathways"]].sum()
lowf = (lf["Within 18 Weeks"] / lf.Pathways).idxmin()
tr["Function Highlight"] = np.where(tr["Treatment Function"] == lowf, "Lowest", "Other functions")
tr["Record"] = "Waiting list"
# trust 18-week trend vs trajectory (overview)
traj = rd("ref_trajectory", parse_dates=["month_start"]).rename(columns={"month_start": "Month"})
t1 = tr.groupby("Month")[["Within 18 Weeks", "Pathways"]].sum().reset_index()
TRAJ_LBL = "Trajectory (65% Mar-26, 70% Mar-27)"
parts = [pd.DataFrame({"Month": t1.Month, "Series": "Within 18 weeks", "Num": t1["Within 18 Weeks"], "Den": t1.Pathways}),
         pd.DataFrame({"Month": traj.Month, "Series": TRAJ_LBL, "Num": traj.rtt_18w_trajectory * 1000, "Den": 1000})]
finish(pd.concat(parts, ignore_index=True), "tb_rtt_trend")

# RTT clock flows (month x site x function x flow)
fl = month_col(rd("fact_rtt_flows"))
fl["Site"] = fl.site_id.map(SITE_NAME)
fl["Treatment Function"] = fl.treatment_function.map(FN)
fl["stops"] = fl.stops_admitted + fl.stops_nonadmitted
fa = fl.groupby(["Month", "Site", "Treatment Function"])[["clock_starts", "stops", "validation_removals"]].sum().reset_index()
fx = pd.concat([fa.assign(Flow="Clock starts", Pathways=fa.clock_starts), fa.assign(Flow="Clock stops", Pathways=fa.stops)])
fx = fx[["Month", "Site", "Treatment Function", "Flow", "Pathways"]].rename(columns={"Pathways": "Flow Pathways"})
fx["Record"] = "Clock flow"
fx["Function Highlight"] = np.where(fx["Treatment Function"] == lowf, "Lowest", "Other functions")
# one data source for the RTT page, so every quick filter reaches every chart: waiting-list rows + clock-flow rows (Record)
rtt_all = pd.concat([tr, fx], ignore_index=True)
lead = ["Month", "Record", "Site", "Treatment Function", "Wait Group", "Flow"]
finish(rtt_all[lead + [c for c in rtt_all.columns if c not in lead]], "tb_rtt")

# ------------------------------------------------------------------ theatres (month x site x function)
ts = rd("fact_theatre_session", parse_dates=["session_date"])
ts["Month"] = ts.session_date.values.astype("datetime64[M]")
ts["Site"] = ts.site_id.map(SITE_NAME)
ts["Treatment Function"] = ts.treatment_function.map(FN)
ts["vplan"] = np.where(ts.touch_valid == 1, ts.planned_minutes, 0)
ts["vtouch"] = np.where(ts.touch_valid == 1, ts.capped_touch_min, 0)
ts["late"] = ts.late_start_min.fillna(0)
ta = ts.groupby(["Month", "Site", "Treatment Function"]).agg(
    Sessions=("session_id", "size"), VP=("vplan", "sum"), VT=("vtouch", "sum"), Done=("cases_done", "sum"),
    Booked=("cases_booked", "sum"), Canc=("cancellations", "sum"), Late=("late", "sum")).reset_index()
ta = ta.rename(columns={"VP": "Valid Planned Minutes", "VT": "Capped Touch Minutes", "Done": "Cases Done", "Booked": "Cases Booked",
                        "Canc": "Cancelled Cases", "Late": "Late Start Minutes"})
sfn = sorted(ta["Treatment Function"].unique(), key=FUNCS.index)
th = fill_grid(ta, None, Site=["Royal Infirmary", "Ellerby General", "Thornsett Hub"], **{"Treatment Function": sfn})
th = th[(th.groupby(["Site", "Treatment Function"]).Sessions.transform("sum") > 0)]
thn = ["Sessions", "Valid Planned Minutes", "Capped Touch Minutes", "Cases Done", "Cases Booked", "Cancelled Cases", "Late Start Minutes"]
th = add_py(th, ["Site", "Treatment Function"], thn)
y = th[th.Month.map(fy) == FY_LAST].groupby("Treatment Function")[["Cases Done", "Sessions"]].sum()
hi = (y["Cases Done"] / y.Sessions).idxmax()
th["Record"] = "Theatre list"

cn = rd("fact_theatre_cancellation", parse_dates=["session_date"])
cn["Month"] = cn.session_date.values.astype("datetime64[M]")
cn["Site"] = cn.site_id.map(SITE_NAME)
cn["Treatment Function"] = cn.treatment_function.map(FN)
ca = cn.groupby(["Month", "Site", "Treatment Function", "reason"]).size().rename("Cancellations").reset_index().rename(columns={"reason": "Reason"})
top_reason = cn[cn.Month.map(fy) == FY_LAST].reason.value_counts().idxmax()
ca["Reason Highlight"] = np.where(ca.Reason == top_reason, "Largest", "Other reasons")
ca["Record"] = "Cancellation"

# elective activity (month x site x function x procedure)
pr = rd("dim_procedure")
ea = month_col(rd("fact_elective_activity")).merge(pr[["procedure", "procedure_short", "bads_day_case_ambition"]], on="procedure")
ea["Site"] = ea.site_id.map(SITE_NAME)
ea["Treatment Function"] = ea.treatment_function.map(FN)
ea["dc"] = np.where(ea.patient_class == "Day case", ea.spells, 0)
eg = ea.groupby(["Month", "Site", "Treatment Function", "procedure_short", "bads_basket"]).agg(
    Spells=("spells", "sum"), DC=("dc", "sum")).reset_index().rename(columns={"procedure_short": "Procedure", "DC": "Day Case Spells"})
eg["BADS"] = np.where(eg.bads_basket == 1, "BADS basket", "Other procedures")
eg = eg.drop(columns="bads_basket")
keys = eg[["Site", "Treatment Function", "Procedure", "BADS"]].drop_duplicates()
g = grid(Month=MONTHS).merge(keys, how="cross")
eg = g.merge(eg, on=["Month", "Site", "Treatment Function", "Procedure", "BADS"], how="left").fillna({"Spells": 0, "Day Case Spells": 0})
eg = add_py(eg, ["Site", "Treatment Function", "Procedure", "BADS"], ["Spells", "Day Case Spells"])
amb = dict(zip(pr.procedure_short, pr.bads_day_case_ambition))
eg["BADS Ambition"] = eg.Procedure.map(amb).where(eg.BADS == "BADS basket")
y = eg[(eg.Month.map(fy) == FY_LAST) & (eg.BADS == "BADS basket")].groupby("Procedure")[["Day Case Spells", "Spells"]].sum()
gap = y.index.map(amb) - y["Day Case Spells"] / y.Spells
eg["Procedure Highlight"] = np.where(eg.Procedure == gap.idxmax(), "Largest gap", "Other procedures")
eg["Record"] = "Elective activity"
# one data source for the Theatres page: theatre-list rows + elective-activity rows + cancellation rows (Record)
th_all = pd.concat([th, eg, ca], ignore_index=True)
th_all["Specialty Highlight"] = np.where(th_all["Treatment Function"] == hi, "Highest", "Other specialties")
lead = ["Month", "Record", "Site", "Treatment Function", "Procedure", "BADS", "Reason"]
finish(th_all[lead + [c for c in th_all.columns if c not in lead]], "tb_theatre")

# ------------------------------------------------------------------ outpatients (month x site x function x type x mode x IMD)
op = month_col(rd("fact_outpatient"))
op["Site"] = op.site_id.map(SITE_NAME)
op["Treatment Function"] = op.treatment_function.map(FN)
oa = op.groupby(["Month", "Site", "Treatment Function", "appointment_type", "mode", "imd_quintile"])[
    ["booked", "attended", "dna", "moved_to_pifu"]].sum().reset_index()
oa = oa.rename(columns={"appointment_type": "Appointment Type", "mode": "Mode", "imd_quintile": "IMD Quintile", "booked": "Booked",
                        "attended": "Attended", "dna": "DNA", "moved_to_pifu": "Moved to PIFU"})
okeys = ["Site", "Treatment Function", "Appointment Type", "Mode", "IMD Quintile"]
g = grid(Month=MONTHS).merge(oa[okeys].drop_duplicates(), how="cross")
oa = g.merge(oa, on=["Month"] + okeys, how="left").fillna(0)
oa = add_py(oa, okeys, ["Booked", "Attended", "DNA", "Moved to PIFU"])
y = oa[oa.Month.map(fy) == FY_LAST]
d = y.groupby("IMD Quintile")[["DNA", "Booked"]].sum()
oa["IMD Highlight"] = np.where(oa["IMD Quintile"] == (d.DNA / d.Booked).idxmax(), "Most deprived", "Other quintiles")
f = y.pivot_table(index="Treatment Function", columns="Appointment Type", values="Attended", aggfunc="sum")
oa["FU Highlight"] = np.where(oa["Treatment Function"] == (f["Follow-up"] / f["First"]).idxmax(), "Highest", "Other functions")
finish(oa, "tb_outpatients")

# ------------------------------------------------------------------ diagnostics (month x site x test)
dg = month_col(rd("fact_diagnostics"))
dg["Site"] = dg.site_id.map(SITE_NAME)
da = dg.groupby(["Month", "Site", "test"])[["waiting_list", "waiting_6plus", "tests_performed"]].sum().reset_index()
da = da.rename(columns={"test": "Test", "waiting_list": "Waiting List", "waiting_6plus": "Waiting 6 Plus", "tests_performed": "Tests Performed"})
g = grid(Month=MONTHS).merge(da[["Site", "Test"]].drop_duplicates(), how="cross")
da = g.merge(da, on=["Month", "Site", "Test"], how="left").fillna(0)
da = add_py(da, ["Site", "Test"], ["Waiting List", "Waiting 6 Plus", "Tests Performed"])
l = da[da.Month == LAST].groupby("Test")[["Waiting 6 Plus", "Waiting List"]].sum()
da["Test Highlight"] = np.where(da.Test == (l["Waiting 6 Plus"] / l["Waiting List"]).idxmax(), "Worst", "Other tests")
finish(da, "tb_diagnostics")

# ------------------------------------------------------------------ cancer (month x tumour) + long trend
ce = month_col(rd("fact_cancer"))
ce = ce.rename(columns={"tumour_group": "Tumour Group", "fds_told": "FDS Told", "fds_within_28": "FDS Within 28", "treated_31": "Treated 31",
                        "within_31": "Within 31 Days", "treated_62": "Treated 62", "within_62": "Within 62 Days"})
cnum = ["FDS Told", "FDS Within 28", "Treated 31", "Within 31 Days", "Treated 62", "Within 62 Days"]
ce = add_py(ce, ["Tumour Group"], cnum)
y = ce[ce.Month.map(fy) == FY_LAST].groupby("Tumour Group")[["Within 62 Days", "Treated 62"]].sum()
ce["Tumour Highlight"] = np.where(ce["Tumour Group"] == (y["Within 62 Days"] / y["Treated 62"]).idxmin(), "Lowest", "Other tumour groups")
finish(ce, "tb_cancer")
cm = ce.groupby("Month")[cnum].sum().reset_index()
parts = [pd.DataFrame({"Month": cm.Month, "Series": "28-day FDS", "Num": cm["FDS Within 28"], "Den": cm["FDS Told"]}),
         pd.DataFrame({"Month": cm.Month, "Series": "31-day", "Num": cm["Within 31 Days"], "Den": cm["Treated 31"]}),
         pd.DataFrame({"Month": cm.Month, "Series": "62-day", "Num": cm["Within 62 Days"], "Den": cm["Treated 62"]}),
         pd.DataFrame({"Month": traj.Month, "Series": "62-day trajectory", "Num": traj.cwt_62d_trajectory * 1000, "Den": 1000})]
finish(pd.concat(parts, ignore_index=True), "tb_cancer_trend")

# ------------------------------------------------------------------ equity (month x function x IMD x age)
eq = month_col(rd("fact_rtt_equity"))
eq["Treatment Function"] = eq.treatment_function.map(FN)
qa = eq.groupby(["Month", "Treatment Function", "imd_quintile", "age_band"])[["pathways", "within_18", "over_52"]].sum().reset_index()
qa = qa.rename(columns={"imd_quintile": "IMD Quintile", "age_band": "Age Band", "pathways": "Pathways", "within_18": "Within 18 Weeks",
                        "over_52": "Over 52 Weeks"})
qk = ["Treatment Function", "IMD Quintile", "Age Band"]
g = grid(Month=MONTHS).merge(qa[qk].drop_duplicates(), how="cross")
qa = g.merge(qa, on=["Month"] + qk, how="left").fillna(0)
qa = add_py(qa, qk, ["Pathways", "Within 18 Weeks", "Over 52 Weeks"])
l = qa[qa.Month == LAST].groupby("IMD Quintile")[["Within 18 Weeks", "Pathways"]].sum()
qa["IMD Highlight"] = np.where(qa["IMD Quintile"] == (l["Within 18 Weeks"] / l.Pathways).idxmin(), "Most deprived", "Other quintiles")
finish(qa, "tb_equity")

# ------------------------------------------------------------------ what-if scenarios (March 2027 snapshot + path)
SC = C.WHATIF_TABLEAU if hasattr(C, "WHATIF_TABLEAU") else 20
wi = rd("fact_whatif", parse_dates=["month_start"])
m27 = wi[wi.month_start == wi.month_start.max()].groupby("extra_sessions")[["pathways", "within_18", "over_52", "over_65"]].sum().reset_index()
w = pd.DataFrame({"Extra Sessions": m27.extra_sessions,
                  "Scenario": m27.extra_sessions.map(lambda k: f"+{k} sessions a week" if k else "No extra sessions"),
                  "Scenario Type": np.where(m27.extra_sessions == 0, "No extra sessions", np.where(m27.extra_sessions == SC, "Shown scenario", "Other")),
                  "WI Within 18 Share": m27.within_18 / m27.pathways, "WI Over 52": m27.over_52, "WI List": m27.pathways,
                  "WI Over 52 Share": m27.over_52 / m27.pathways})
w["Month"] = wi.month_start.max()
finish(w, "tb_whatif")
rows = []
for _, r in w.iterrows():
    for i, (lab, col, kind) in enumerate([("18 weeks", "WI Within 18 Share", "p"), ("52+ weeks", "WI Over 52", "n"), ("Waiting list", "WI List", "n")]):
        v = r[col]
        rows.append({"Extra Sessions": r["Extra Sessions"], "Scenario Type": r["Scenario Type"], "Metric": lab, "Metric Order": i + 1,
                     "Value Label": f"{v * 100:.1f}%" if kind == "p" else f"{v:,.0f}", "Month": r.Month})
finish(pd.DataFrame(rows), "tb_whatif_long")
pth = wi[wi.extra_sessions.isin([0, SC])].groupby(["extra_sessions", "month_start"])[["within_18", "pathways"]].sum().reset_index()
pth = pd.DataFrame({"Month": pth.month_start, "Series": np.where(pth.extra_sessions == 0, "No extra sessions", f"{SC} extra sessions a week"),
                    "Num": pth.within_18, "Den": pth.pathways})
finish(pth, "tb_whatif_path")

# ------------------------------------------------------------------ scorecard snapshot (latest month, trust) - from Python so both tools agree
tg = rd("ref_targets")
R = tr[tr.Month == LAST]
D = da[da.Month == LAST]
CC = ce[ce.Month == LAST]
TH = th[th.Month == LAST]
EA = eg[(eg.Month == LAST) & (eg.BADS == "BADS basket")]
OP = oa[oa.Month == LAST]
act = {1: R["Within 18 Weeks"].sum() / R.Pathways.sum(), 2: R["Over 52 Weeks"].sum() / R.Pathways.sum(),
       3: D["Waiting 6 Plus"].sum() / D["Waiting List"].sum(), 4: CC["FDS Within 28"].sum() / CC["FDS Told"].sum(),
       5: CC["Within 31 Days"].sum() / CC["Treated 31"].sum(), 6: CC["Within 62 Days"].sum() / CC["Treated 62"].sum(),
       7: TH["Capped Touch Minutes"].sum() / TH["Valid Planned Minutes"].sum(), 8: EA["Day Case Spells"].sum() / EA.Spells.sum(),
       9: OP.DNA.sum() / OP.Booked.sum(), 10: OP["Moved to PIFU"].sum() / OP.Attended.sum()}
rows = []
for _, r in tg.iterrows():
    k = int(r.kpi_order)
    a, t = act[k], r.target
    gap = (a - t if r.polarity == "Higher" else t - a) * 100
    status = "On target" if gap >= 0 else ("Close" if gap >= -(0.5 if k == 2 else 3) else "Off target")   # same rule as DAX [Scorecard Status]
    rows.append({"KPI Order": k, "KPI": r.kpi, "Actual": f"{a * 100:.1f}%", "Target": f"{t * 100:.0f}%", "Status": status,
                 "Gap": round(gap, 1), "Month": LAST})
finish(pd.DataFrame(rows), "tb_scorecard")
