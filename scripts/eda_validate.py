"""Exploratory analysis and calibration checks against NHS England statistics for the elective-recovery dataset.

Outputs: reports/findings.json (every number quoted on the dashboards and in the docs), reports/figures/*.png,
reports/calibration.md.
SYNTHETIC DATA - fictional trust.
"""
import json
import os

import matplotlib
import numpy as np
import pandas as pd

import config as C

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

P = lambda n: os.path.join(C.PROC, n + ".csv")  # noqa: E731
FIG = os.path.join(C.REPORTS, "figures")
os.makedirs(FIG, exist_ok=True)
NHS_BLUE, DARK, LIGHT, GREY, RED, GREEN = "#005EB8", "#003087", "#41B6E6", "#768692", "#DA291C", "#009639"
F = {}


def r(x, d=4):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)


def fy_of(ts):
    ts = pd.to_datetime(ts)
    return np.where(ts.dt.month >= 4, ts.dt.year, ts.dt.year - 1)


FYL = {2024: "2024/25", 2025: "2025/26", 2026: "2026/27 YTD"}
LATEST = pd.Timestamp(C.END).to_period("M").to_timestamp()
PY = LATEST - pd.DateOffset(months=12)
F["latest_month"] = LATEST.strftime("%b %Y")

# ------------------------------------------------------------------ RTT
w = pd.read_csv(P("fact_rtt_waiting"), parse_dates=["month_start"])
g = w.groupby(["month_start", "weeks_waited"]).pathways.sum().unstack(fill_value=0)
tot = g.sum(axis=1)
cum = g.cumsum(axis=1).div(tot, axis=0)


def pctl(row, q):
    idx = np.argmax(row.values >= q)
    lo = row.values[idx - 1] if idx else 0.0
    return idx + (q - lo) / max(row.values[idx] - lo, 1e-9) - 0.5


rt = pd.DataFrame({"list": tot, "w18": g.loc[:, :17].sum(axis=1) / tot, "o52": g.loc[:, 52:].sum(axis=1), "o65": g.loc[:, 65:].sum(axis=1),
                   "o78": g.loc[:, 78:].sum(axis=1), "median": cum.apply(lambda x: pctl(x, .5), axis=1),
                   "p92": cum.apply(lambda x: pctl(x, .92), axis=1)})
rt["o52_share"] = rt.o52 / rt.list


def rtt_at(m):
    x = rt.loc[m]
    return {"list": int(x.list), "w18": r(x.w18), "o52": int(x.o52), "o52_share": r(x.o52_share), "o65": int(x.o65), "o78": int(x.o78),
            "median_weeks": r(x["median"], 1), "p92_weeks": r(x.p92, 1)}


F["rtt"] = {"latest": rtt_at(LATEST), "py": rtt_at(PY), "mar26": rtt_at(pd.Timestamp("2026-03-01")), "apr24": rtt_at(pd.Timestamp("2024-04-01"))}
lf = w[w.month_start == LATEST]
byf = lf.assign(w18=np.where(lf.weeks_waited < 18, lf.pathways, 0)).groupby("treatment_function")[["pathways", "w18"]].sum()
byf["pct"] = byf.w18 / byf.pathways
F["rtt_by_function"] = {k: r(v) for k, v in byf.pct.sort_values().items()}
F["rtt_worst_function"], F["rtt_worst_value"] = byf.pct.idxmin(), r(byf.pct.min())
F["rtt_best_function"], F["rtt_best_value"] = byf.pct.idxmax(), r(byf.pct.max())
o52f = lf[lf.weeks_waited >= 52].groupby("treatment_function").pathways.sum().sort_values(ascending=False)
F["o52_top_function"], F["o52_top_share"] = o52f.index[0], r(o52f.iloc[0] / o52f.sum())
bys = lf.assign(w18=np.where(lf.weeks_waited < 18, lf.pathways, 0)).groupby("site_id")[["pathways", "w18"]].sum()
F["rtt_by_site"] = {k: r(v) for k, v in (bys.w18 / bys.pathways).items()}
fl = pd.read_csv(P("fact_rtt_flows"), parse_dates=["month_start"])
fl["fy"] = fy_of(fl.month_start)
F["flows"] = {}
for fy, lab in FYL.items():
    x = fl[fl.fy == fy]
    n = x.month_start.nunique()
    F["flows"][lab] = {"starts_per_month": r(x.clock_starts.sum() / n, 0),
                       "stops_per_month": r((x.stops_admitted.sum() + x.stops_nonadmitted.sum()) / n, 0),
                       "validation_per_month": r(x.validation_removals.sum() / n, 0)}
vs = fl[(fl.month_start >= "2026-01-01") & (fl.month_start <= "2026-02-01")].validation_removals.sum()
base = fl[(fl.month_start >= "2025-10-01") & (fl.month_start <= "2025-11-01")].validation_removals.sum()
F["validation_sprint_removals"] = int(vs - base)
eq = pd.read_csv(P("fact_rtt_equity"), parse_dates=["month_start"])
le = eq[eq.month_start == LATEST].groupby("imd_quintile")[["pathways", "within_18", "over_52"]].sum()
F["rtt_18w_by_imd"] = {k: r(v) for k, v in (le.within_18 / le.pathways).items()}
F["rtt_imd_gap_pts"] = r((F["rtt_18w_by_imd"]["Q5 least deprived"] - F["rtt_18w_by_imd"]["Q1 most deprived"]) * 100, 1)
F["o52_share_from_q1"] = r(le.over_52["Q1 most deprived"] / le.over_52.sum())
F["q1_share_of_list"] = r(le.pathways["Q1 most deprived"] / le.pathways.sum())
la = eq[eq.month_start == LATEST].groupby("age_band")[["pathways", "within_18"]].sum()
F["rtt_18w_by_age"] = {k: r(v) for k, v in (la.within_18 / la.pathways).items()}

# ------------------------------------------------------------------ theatres + activity
s = pd.read_csv(P("fact_theatre_session"), parse_dates=["session_date"])
s["fy"] = fy_of(s.session_date)
sv = s[s.touch_valid == 1]
F["theatre"] = {}
for fy, lab in FYL.items():
    x, xv = s[s.fy == fy], sv[sv.fy == fy]
    weeks = x.session_date.nunique() / 5
    F["theatre"][lab] = {"util": r(xv.capped_touch_min.sum() / xv.planned_minutes.sum()),
                         "cases_per_list": r(x.cases_done.sum() / len(x), 2), "sessions_per_week": r(len(x) / weeks, 0),
                         "canc_rate": r(x.cancellations.sum() / x.cases_booked.sum()),
                         "late_start_min": r(x.late_start_min.mean(), 1)}
x = sv[sv.fy == 2026]
us = x.groupby("site_id").apply(lambda d: d.capped_touch_min.sum() / d.planned_minutes.sum(), include_groups=False)
F["util_by_site_fy2627"] = {k: r(v) for k, v in us.items()}
cn = pd.read_csv(P("fact_theatre_cancellation"), parse_dates=["session_date"])
cn = cn[fy_of(cn.session_date) == 2026]
F["canc_reasons_fy2627"] = {k: r(v) for k, v in cn.reason.value_counts(normalize=True).items()}
cnb = cn[cn.site_id != "TSH"].reason.value_counts(normalize=True)
F["canc_no_bed_share_acute"] = r(cnb.get("No ward bed", 0))
act = pd.read_csv(P("fact_elective_activity"), parse_dates=["month_start"])
act["fy"] = fy_of(act.month_start)
b = act[act.bads_basket == 1]
F["day_case"] = {lab: r(b[(b.fy == fy) & (b.patient_class == "Day case")].spells.sum() / b[b.fy == fy].spells.sum()) for fy, lab in FYL.items()}
bb = b[b.fy == 2026].pivot_table(index="procedure", columns="patient_class", values="spells", aggfunc="sum").fillna(0)
dcp = (bb["Day case"] / bb.sum(axis=1))
proc = pd.read_csv(P("dim_procedure")).set_index("procedure")
gap = (proc.loc[dcp.index, "bads_day_case_ambition"] - dcp).sort_values(ascending=False)
F["day_case_biggest_gap"], F["day_case_biggest_gap_pts"] = gap.index[0], r(gap.iloc[0] * 100, 1)
F["hub_share_of_cases_fy2627"] = r(act[(act.fy == 2026) & (act.site_id == "TSH")].spells.sum() / act[act.fy == 2026].spells.sum())
F["elective_spells_per_month"] = {lab: r(act[act.fy == fy].spells.sum() / act[act.fy == fy].month_start.nunique(), 0) for fy, lab in FYL.items()}

# ------------------------------------------------------------------ outpatients
op = pd.read_csv(P("fact_outpatient"), parse_dates=["month_start"])
op["fy"] = fy_of(op.month_start)
F["op"] = {}
for fy, lab in FYL.items():
    x = op[op.fy == fy]
    fi, fu = x[x.appointment_type == "First"].attended.sum(), x[x.appointment_type == "Follow-up"].attended.sum()
    F["op"][lab] = {"dna": r(x.dna.sum() / x.booked.sum()), "fu_ratio": r(fu / fi, 2), "pifu": r(x.moved_to_pifu.sum() / x.attended.sum()),
                    "virtual": r(x[x["mode"] == "Virtual"].attended.sum() / x.attended.sum()),
                    "firsts_per_month": r(fi / x.month_start.nunique(), 0)}
x = op[op.fy == 2026].groupby("imd_quintile")[["dna", "booked"]].sum()
F["dna_by_imd_fy2627"] = {k: r(v) for k, v in (x.dna / x.booked).items()}
lm = op[op.month_start == LATEST]
F["op_latest"] = {"pifu": r(lm.moved_to_pifu.sum() / lm.attended.sum()), "dna": r(lm.dna.sum() / lm.booked.sum()),
                  "virtual": r(lm[lm["mode"] == "Virtual"].attended.sum() / lm.attended.sum())}

# ------------------------------------------------------------------ diagnostics + cancer
dg = pd.read_csv(P("fact_diagnostics"), parse_dates=["month_start"])
dm = dg.groupby("month_start")[["waiting_list", "waiting_6plus", "tests_performed"]].sum()
dm["s6"] = dm.waiting_6plus / dm.waiting_list
F["dm01"] = {"latest": r(dm.s6.loc[LATEST]), "py": r(dm.s6.loc[PY]), "apr24": r(dm.s6.iloc[0]), "latest_list": int(dm.waiting_list.loc[LATEST]),
             "pre_cdc_fy2526_h1": r(dm.s6.loc["2025-04-01":"2025-09-01"].mean()), "post_cdc_latest6": r(dm.s6.iloc[-6:].mean())}
lt = dg[dg.month_start == LATEST].groupby("test")[["waiting_list", "waiting_6plus"]].sum()
lt = (lt.waiting_6plus / lt.waiting_list).sort_values(ascending=False)
F["dm01_by_test"] = {k: r(v) for k, v in lt.items()}
F["dm01_worst_test"], F["dm01_worst_value"] = lt.index[0], r(lt.iloc[0])
cdc = dg[dg.site_id == "HCD"].groupby("month_start").tests_performed.sum()
F["cdc_tests_latest"] = int(cdc.loc[LATEST])
F["cdc_share_tests_latest"] = r(cdc.loc[LATEST] / dm.tests_performed.loc[LATEST])
cw = pd.read_csv(P("fact_cancer"), parse_dates=["month_start"])
cm = cw.groupby("month_start").sum(numeric_only=True)
cm = pd.DataFrame({"fds": cm.fds_within_28 / cm.fds_told, "d31": cm.within_31 / cm.treated_31, "d62": cm.within_62 / cm.treated_62})
F["cancer"] = {"latest": {k: r(v) for k, v in cm.loc[LATEST].items()}, "py": {k: r(v) for k, v in cm.loc[PY].items()},
               "mar26": {k: r(v) for k, v in cm.loc[pd.Timestamp("2026-03-01")].items()}}
c26 = cw[fy_of(cw.month_start) == 2026].groupby("tumour_group")[["within_62", "treated_62"]].sum()
c26 = (c26.within_62 / c26.treated_62).sort_values()
F["cwt62_by_tumour_fy2627"] = {k: r(v) for k, v in c26.items()}
F["cwt62_worst_tumour"], F["cwt62_worst_value"] = c26.index[0], r(c26.iloc[0])

# ------------------------------------------------------------------ what-if
wi = pd.read_csv(P("fact_whatif"))
m27 = wi[wi.month_start == "2027-03-01"].groupby("extra_sessions")[["pathways", "within_18", "over_52"]].sum()
m27["w18"] = m27.within_18 / m27.pathways
m27["o52s"] = m27.over_52 / m27.pathways
F["whatif"] = {str(k): {"w18": r(v.w18), "list": int(v.pathways), "o52": int(v.over_52), "o52_share": r(v.o52s)} for k, v in m27.iterrows()}
ok = m27[m27.o52s < 0.01]
F["sessions_for_52w_under_1pct"] = int(ok.index.min()) if len(ok) else None

# ------------------------------------------------------------------ calibration vs England (published, September 2026)
lat = F["rtt"]["latest"]
CAL = [
    ("RTT within 18 weeks (latest)", lat["w18"], 0.658, "RTT Sep 2026: 65.8% of 7.4m pathways"),
    ("RTT over 52 weeks, share (latest)", lat["o52_share"], 116353 / 7.4e6, "RTT Sep 2026: 116,353 of 7.4m"),
    ("RTT median wait, weeks (latest)", lat["median_weeks"], 12.2, "RTT Sep 2026: median 12.2 weeks"),
    ("RTT 92nd percentile wait, weeks (latest)", lat["p92_weeks"], 37.7, "RTT Sep 2026: 92nd percentile 37.7 weeks"),
    ("Diagnostics waiting 6+ weeks (latest)", F["dm01"]["latest"], 0.226, "DM01 Sep 2026: 22.6% (423,000 of 1.87m)"),
    ("Cancer 28-day FDS (latest)", F["cancer"]["latest"]["fds"], 0.762, "CWT Sep 2026: 76.2%"),
    ("Cancer 31-day combined (latest)", F["cancer"]["latest"]["d31"], 0.915, "CWT Sep 2026: 91.5%"),
    ("Cancer 62-day combined (latest)", F["cancer"]["latest"]["d62"], 0.707, "CWT Sep 2026: 70.7%"),
    ("Capped theatre utilisation (FY26/27 YTD)", F["theatre"]["2026/27 YTD"]["util"], 0.79, "GIRFT / Model Hospital national median ~79% (indicative)"),
    ("Outpatient DNA rate (FY26/27 YTD)", F["op"]["2026/27 YTD"]["dna"], 0.064, "HES outpatients: ~6-7% of appointments not attended (indicative)"),
]
F["calibration"] = [{"metric": m, "trust": r(a), "england": r(b), "source": s_} for m, a, b, s_ in CAL]
L = ["| Metric | Calderbrook (synthetic) | England (published) | Source |", "|---|---:|---:|---|"]
for m, a, b_, s_ in CAL:
    fa = (lambda v: f"{v:.1f}") if b_ > 1 else (lambda v: f"{v * 100:.1f}%")
    L.append(f"| {m} | {fa(a)} | {fa(b_)} | {s_} |")
open(os.path.join(C.REPORTS, "calibration.md"), "w").write("\n".join(L) + "\n")
json.dump(F, open(os.path.join(C.REPORTS, "findings.json"), "w"), indent=1)

# ------------------------------------------------------------------ figures
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
tr = pd.read_csv(P("ref_trajectory"), parse_dates=["month_start"]).set_index("month_start")
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.plot(rt.index, rt.w18 * 100, color=NHS_BLUE, lw=2.4, label="Within 18 weeks")
ax.plot(tr.index, tr.rtt_18w_trajectory * 100, color=GREY, ls="--", label="Trajectory (65% Mar-26, 70% Mar-27)")
ax.set_ylabel("%"); ax.set_title("RTT: share of the waiting list within 18 weeks", loc="left", color=DARK); ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig1_rtt_18w_trend.png"), dpi=150); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 3.2))
lw = g.loc[LATEST]
ax.bar(lw.index, lw.values, color=[NHS_BLUE if k < 18 else (RED if k >= 52 else "#AEB7BD") for k in lw.index], width=0.9)
ax.set_title(f"Waiting list by weeks waited, {F['latest_month']}", loc="left", color=DARK); ax.set_xlabel("Weeks waited")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig2_wait_distribution.png"), dpi=150); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 3.2))
sv2 = sv.assign(m=sv.session_date.dt.to_period("M").dt.start_time).groupby(["m", "site_id"])[["capped_touch_min", "planned_minutes"]].sum()
u = (sv2.capped_touch_min / sv2.planned_minutes).unstack()
for site_, col in (("CRI", NHS_BLUE), ("EGH", LIGHT), ("TSH", "#00A499")):
    ax.plot(u.index, u[site_] * 100, color=col, lw=2, label=site_)
ax.axhline(85, color=GREY, ls="--", lw=1); ax.set_title("Capped theatre utilisation by site (GIRFT 85%)", loc="left", color=DARK); ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig3_theatre_utilisation.png"), dpi=150); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.bar(m27.index.astype(str), m27.w18 * 100, color=[GREY if k == 0 else NHS_BLUE for k in m27.index])
ax.axhline(70, color=DARK, ls="--", lw=1); ax.set_ylim(55, 75)
ax.set_title("March 2027 18-week performance by additional theatre sessions per week (modelled)", loc="left", color=DARK)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig4_whatif.png"), dpi=150); plt.close(fig)
print(json.dumps({k: F[k] for k in ("rtt", "dm01", "cancer")}, indent=0)[:1500])
print("theatre", F["theatre"]["2026/27 YTD"], F["util_by_site_fy2627"], "dc", F["day_case"])
print("op", F["op"]["2026/27 YTD"], F["dna_by_imd_fy2627"])
print("whatif", {k: v["w18"] for k, v in F["whatif"].items()}, F["sessions_for_52w_under_1pct"])
print("equity", F["rtt_18w_by_imd"], F["o52_share_from_q1"], F["q1_share_of_list"])
