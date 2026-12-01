"""Generate the SYNTHETIC elective-care dataset for the fictional Calderbrook Teaching Hospitals NHS Trust:
RTT waiting list (weekly cohort model -> month-end snapshots by weeks waited), clock starts / stops, theatre sessions,
on-the-day cancellations, elective activity by procedure, outpatients (first / follow-up, DNA, PIFU), DM01 diagnostics
and cancer waiting times, plus what-if projections to March 2027.

Design: the RTT list is simulated week by week for each referral site x treatment function. Every week new clock starts
join at 0 weeks, all pathways age by a week and removals follow a wait-dependent hazard (urgent work early, then
long-wait clearance). Capacity changes the hazard, not the outcome directly:
  * industrial-action weeks (-35% elective capacity), August / Christmas holidays, winter pressure
  * Apr 2025  Thornsett Surgical Hub GIRFT accreditation + Saturday lists (hub-eligible surgical functions)
  * Jan-Feb 2026 waiting-list validation sprint (extra removals of pathways no longer needed)
  * Oct 2025  Hebley CDC 7-day opening (DM01 tests that a CDC can do)
Outputs data/raw/*.csv.gz with deliberately injected data-quality issues for scripts/clean_transform.py.
SYNTHETIC DATA - fictional trust, no real patients.
"""
import os

import numpy as np
import pandas as pd

import config as C

rng = np.random.default_rng(C.SEED)
os.makedirs(C.RAW, exist_ok=True)
START, END = pd.Timestamp(C.START), pd.Timestamp(C.END)
MONTHS = pd.date_range(START, END, freq="MS")
WK0 = START - pd.Timedelta(weeks=C.WARMUP_WEEKS)
PROJ_END = pd.Timestamp(C.PROJECT_TO) + pd.offsets.MonthEnd(0)
WEEKS = pd.date_range(WK0, PROJ_END + pd.Timedelta(days=7), freq="W-SUN")   # week ending Sunday
NW = 156                                                                    # weeks-waited bins 0..155 (155 = 155+)
FN = [f[0] for f in C.FUNCTIONS]
FUNC = {f[0]: f for f in C.FUNCTIONS}
RTT_SITES = {"CRI": 0.62, "EGH": 0.38}
HUB = pd.Timestamp(C.HUB_WEEKEND)
CDC = pd.Timestamp(C.CDC_EXTENDED)
VS0, VS1 = map(pd.Timestamp, C.VALIDATION_SPRINT)
PIFU = pd.Timestamp(C.PIFU_ROLLOUT)
IA = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b in C.INDUSTRIAL_ACTION]
BH = set(pd.to_datetime(C.BANK_HOLIDAYS))
TRUST_WEEKLY_STARTS = 5150


def save(df, name):
    df.to_csv(os.path.join(C.RAW, name + ".csv.gz"), index=False, compression="gzip")
    print(f"raw {name:28s} {len(df):9,d} rows")


def ia_share(wk_end):
    """Share of the week (Mon-Sun ending wk_end) covered by industrial action."""
    days = pd.date_range(wk_end - pd.Timedelta(days=6), wk_end)
    return np.mean([any(a <= d <= b for a, b in IA) for d in days])


def capacity_factor(t, hub_eligible):
    """Elective capacity multiplier for the week ending t (1.0 = FY2024/25 baseline)."""
    yrs = (t - START).days / 365.25
    f = 1.0 + 0.075 * np.clip(yrs + 0.4, 0, None)                 # productivity / insourcing growth
    if hub_eligible and t >= HUB:
        f *= 1.0 + 0.11 * min(1.0, (t - HUB).days / 120)           # hub ramp-up over ~4 months
    m = t.month
    if m == 8:
        f *= 0.88
    if (m == 12 and t.day >= 18) or (m == 1 and t.day <= 4):
        f *= 0.62
    if m in (1, 2):
        f *= 0.93                                                  # winter: beds and staff diverted to UEC
    f *= 1 - 0.35 * ia_share(t)
    return f


def demand_factor(t):
    yrs = (t - START).days / 365.25
    m = t.month
    seas = {1: 1.04, 2: 1.02, 3: 1.06, 4: 0.97, 5: 1.00, 6: 1.00, 7: 1.0, 8: 0.90, 9: 1.03, 10: 1.04, 11: 1.03, 12: 0.86}[m]
    return (1 + 0.021 * yrs) * seas


# ------------------------------------------------------------------ RTT cohort model
w = np.arange(NW)
EARLY = np.exp(-w / 3.5)


def hazard(fn, t, extra=0.0):
    _, _, _, share, adm, surg, hub, tight, _ = FUNC[fn]
    cap = capacity_factor(t, hub)
    base_r = 0.0218 / tight
    long_push = 1 + 2.6 * (w / 40.0) ** 2.3 * min(1.6, 0.62 + 0.07 * max(0.0, (t - START).days / 365.25))
    h = 0.19 * EARLY + base_r * cap * long_push
    h = h * (1 + extra)
    return np.clip(h, 0, 0.85)


def run_rtt():
    snaps, flows, final_state = [], [], {}
    me = {}  # week index -> month-end snapshot month
    for mo in pd.date_range(START, PROJ_END, freq="MS"):
        mend = mo + pd.offsets.MonthEnd(0)
        idx = np.searchsorted(WEEKS.values, np.datetime64(mend), side="right") - 1
        me[idx] = mo
    for site, sshare in RTT_SITES.items():
        for fn in FN:
            share = FUNC[fn][3]
            L = np.zeros(NW)
            base = TRUST_WEEKLY_STARTS * sshare * share
            noise = rng.normal(0, 0.05, len(WEEKS))
            for i, t in enumerate(WEEKS):
                if t > END + pd.Timedelta(days=6):
                    final_state.setdefault((site, fn), (i, L.copy()))
                    break
                starts = base * demand_factor(t) * (1 + noise[i]) * (0.55 if (t.month == 12 and t.day >= 22) else 1)
                h = hazard(fn, t)
                rem = L * h
                val = L * (0.0032 + (0.010 * np.clip((w - 12) / 30, 0, 1) if VS0 <= t <= VS1 else 0))
                val = np.minimum(val, L - rem)
                L = L - rem - val
                L[1:] = L[:-1].copy() + np.r_[np.zeros(NW - 2), L[-1]]  # age; last bin accumulates
                L[-1] = L[-1]
                L[0] = starts
                if t >= START - pd.Timedelta(days=6):
                    mo = (t - pd.Timedelta(days=3)).to_period("M").to_timestamp()
                    adm = FUNC[fn][4] * (1.0 + 0.6 * np.clip(w / 30, 0, 1))
                    flows.append((mo, site, fn, starts, float((rem * np.clip(adm, 0, .9)).sum()),
                                  float((rem * (1 - np.clip(adm, 0, .9))).sum()), float(val.sum())))
                if i in me and me[i] <= MONTHS[-1] and me[i] >= START:
                    snaps.append((me[i], site, fn, L.copy()))
    return snaps, flows, final_state, me


snaps, flows, final_state, ME = run_rtt()
rows = []
for mo, site, fn, L in snaps:
    Lc = np.r_[L[:105], L[105:].sum()]
    cnt = np.round(Lc).astype(int)
    for k in np.nonzero(cnt)[0]:
        rows.append((mo.strftime("%Y-%m-%d"), site, FUNC[fn][2], fn, int(k), int(cnt[k])))
rtt = pd.DataFrame(rows, columns=["period", "site_code", "tfc_code", "treatment_function", "weeks_waited", "pathways"])
# DQ: duplicated submission rows for one month, function codes submitted without leading zeros / names in upper case
dup = rtt[(rtt.period == "2025-06-01") & (rtt.site_code == "EGH")].sample(frac=0.15, random_state=1)
rtt = pd.concat([rtt, dup], ignore_index=True)
up = rtt.sample(frac=0.03, random_state=2).index
rtt.loc[up, "treatment_function"] = rtt.loc[up, "treatment_function"].str.upper()
save(rtt, "rtt_incomplete_weekly_bins")

fl = pd.DataFrame(flows, columns=["month", "site_code", "treatment_function", "clock_starts", "stops_admitted", "stops_nonadmitted",
                                  "validation_removals"])
fl = fl.groupby(["month", "site_code", "treatment_function"], as_index=False).sum()
fl = fl[(fl.month >= START) & (fl.month <= MONTHS[-1])]
for c in ["clock_starts", "stops_admitted", "stops_nonadmitted", "validation_removals"]:
    fl[c] = fl[c].round().astype(int)
fl["month"] = fl.month.dt.strftime("%Y-%m-%d")
save(fl, "rtt_clock_flows")

# ------------------------------------------------------------------ what-if: extra weekly theatre sessions to March 2027
SCEN = list(range(0, 45, 5))
ADM_PER_SESSION, NONADM_PER_SESSION = 3.1, 5.0
wi = []
for (site, fn), (i0, L0) in final_state.items():
    hubf = FUNC[fn][6]
    for k in SCEN:
        L = L0.copy()
        for i in range(i0, len(WEEKS)):
            t = WEEKS[i]
            if t > PROJ_END:
                break
            starts = TRUST_WEEKLY_STARTS * RTT_SITES[site] * FUNC[fn][3] * demand_factor(t) * (0.55 if (t.month == 12 and t.day >= 22) else 1)
            rem = L * hazard(fn, t)
            if hubf and k:
                # extra removals shared by hub-eligible functions in proportion to their list; chronological (longest first)
                hub_share = FUNC[fn][3] / sum(f[3] for f in C.FUNCTIONS if f[6])
                extra = k * (ADM_PER_SESSION + NONADM_PER_SESSION) * hub_share * RTT_SITES[site] * capacity_factor(t, True) / 1.2
                g = (L - rem) * (w + 1) ** 2.0
                if g.sum() > 0:
                    rem = rem + np.minimum(L - rem, extra * g / g.sum())
            val = (L - rem) * 0.0032
            L = L - rem - val
            L[1:] = L[:-1].copy() + np.r_[np.zeros(NW - 2), L[-1]]
            L[0] = starts
            if i in ME:
                mo = ME[i]
                if mo > MONTHS[-1]:
                    wi.append((k, mo.strftime("%Y-%m-%d"), site, fn, L.sum(), L[:18].sum(), L[52:].sum(), L[65:].sum()))
wi = pd.DataFrame(wi, columns=["extra_sessions_per_week", "month", "site_code", "treatment_function", "pathways", "within_18",
                               "over_52", "over_65"])
wi = wi.groupby(["extra_sessions_per_week", "month", "treatment_function"], as_index=False)[["pathways", "within_18", "over_52", "over_65"]].sum()
for c in ["pathways", "within_18", "over_52", "over_65"]:
    wi[c] = wi[c].round().astype(int)
save(wi, "whatif_projection")

# ------------------------------------------------------------------ equity split of the waiting list (IMD quintile x age band)
QB = np.array([.25, .22, .20, .18, .15])          # Calderbrook catchment is more deprived than England
QBETA = np.array([.42, .20, 0, -.12, -.25])       # long waits skew to deprived areas (DNA, cancellations, comorbidity)
AB = np.array([.10, .17, .31, .26, .16])
ABETA = np.array([-.25, -.05, 0, .06, .18])
eq = []
for mo, site, fn, L in snaps:
    Lc = np.r_[L[:105], L[105:].sum()]
    ww = np.arange(106)
    for qi, q in enumerate(C.IMD_Q):
        for ai, a in enumerate(C.AGE_BANDS):
            wq = QB[qi] * np.exp(QBETA[qi] * ww / 52) / (QB * np.exp(np.outer(ww / 52, QBETA))).sum(axis=1)
            wa = AB[ai] * np.exp(ABETA[ai] * ww / 52) / (AB * np.exp(np.outer(ww / 52, ABETA))).sum(axis=1)
            x = Lc * wq * wa
            eq.append((mo.strftime("%Y-%m-%d"), site, fn, q, a, x.sum(), x[:18].sum(), x[52:].sum()))
eq = pd.DataFrame(eq, columns=["month", "site_code", "treatment_function", "imd_quintile", "age_band", "pathways", "within_18", "over_52"])
eq = eq.groupby(["month", "treatment_function", "imd_quintile", "age_band"], as_index=False)[["pathways", "within_18", "over_52"]].sum()
for c in ["pathways", "within_18", "over_52"]:
    eq[c] = eq[c].round().astype(int)
save(eq, "rtt_equity_split")

# ------------------------------------------------------------------ theatres (session level) + elective activity
DAYS = pd.date_range(START, END)
SURG = [f for f in C.FUNCTIONS if f[5]]
SITE_MIX = {
    "CRI": {"Trauma & Orthopaedics": .15, "General Surgery": .22, "Urology": .15, "Gynaecology": .14, "ENT": .14, "Ophthalmology": .10, "Oral Surgery": .10},
    "EGH": {"Trauma & Orthopaedics": .20, "General Surgery": .22, "Urology": .14, "Gynaecology": .16, "ENT": .12, "Ophthalmology": .10, "Oral Surgery": .06},
    "TSH": {"Trauma & Orthopaedics": .38, "Ophthalmology": .24, "General Surgery": .14, "Gynaecology": .10, "Urology": .08, "ENT": .06},
}
ELECTIVE_THEATRES = {"CRI": 6, "EGH": 4, "TSH": 6}
CASE_MIN = {"Cataract surgery": 22, "Knee arthroscopy": 40, "Hip replacement": 95, "Knee replacement": 100, "Carpal tunnel release": 18,
            "Bunion correction": 60, "Laparoscopic cholecystectomy": 70, "Inguinal hernia repair": 55, "Tonsillectomy": 35,
            "Septoplasty": 45, "Hysteroscopy": 20, "Laparoscopic hysterectomy": 120, "TURBT (bladder tumour)": 40, "Cystoscopy": 15,
            "Dental extraction (GA)": 25}
PROC_BY_SPEC = {}
for pr, sp, sh, bads, tar in C.PROCEDURES:
    PROC_BY_SPEC.setdefault(sp, []).append((pr, sh, bads, tar))
for sp in SITE_MIX["CRI"]:
    tot = sum(x[1] for x in PROC_BY_SPEC.get(sp, []))
    if tot < 1:
        PROC_BY_SPEC.setdefault(sp, []).append((f"Other {sp} procedure", 1 - tot, 0.55, 2600))
LATE = {"CRI": 16, "EGH": 19, "TSH": 8}
EARLY_F = {"CRI": 10, "EGH": 13, "TSH": 5}
CANC_RATE = {"CRI": 0.36, "EGH": 0.42, "TSH": 0.16}
CANC_P = {"CRI": [.30, .26, .18, .16, .10], "EGH": [.30, .22, .20, .18, .10], "TSH": [.38, .02, .22, .26, .12]}
DC_SITE = {"CRI": .93, "EGH": .90, "TSH": 1.0}
TURN = {"CRI": 10, "EGH": 11, "TSH": 7}
sess, canc, act = [], [], {}
sid = 0
for d in DAYS:
    wd = d.weekday()
    if d in BH:
        continue
    ia = any(a <= d <= b for a, b in IA)
    yrs = (d - START).days / 365.25
    for site, nth in ELECTIVE_THEATRES.items():
        if wd == 5:
            if not (site == "TSH" and d >= HUB):
                continue
            nth_d = 4
        elif wd == 6:
            continue
        else:
            nth_d = nth
        p_run = 0.93 if site != "TSH" else 0.96
        if ia:
            p_run *= 0.62
        if (d.month == 12 and d.day >= 22) or (d.month == 1 and d.day <= 2):
            p_run *= 0.45
        if d.month == 8:
            p_run *= 0.88
        if d.month in (1, 2) and site != "TSH":
            p_run *= 0.90
        for th in range(1, nth_d + 1):
            for half in ("AM", "PM"):
                if rng.random() > p_run:
                    continue
                sid += 1
                mix = SITE_MIX[site]
                sp = rng.choice(list(mix), p=np.array(list(mix.values())) / sum(mix.values()))
                procs = PROC_BY_SPEC[sp]
                pp = np.array([x[1] for x in procs]); pp = pp / pp.sum()
                pr, _, bads, tar = procs[rng.choice(len(procs), p=pp)]
                cm = CASE_MIN.get(pr, 50)
                imp = 1 - 0.12 * min(yrs, 2.5) / 2.5 if site != "TSH" else 1 - 0.08 * min(yrs, 2.5) / 2.5
                late = max(0, rng.gamma(2.0, LATE[site] * imp / 2))
                early = max(0, rng.gamma(1.6, EARLY_F[site] * imp / 1.6))
                planned = 240
                avail = planned - late - early
                ct = cm * 1.55                                   # touch time = anaesthetic start to leaving theatre
                nf = avail / (ct + TURN[site])
                ncases_cap = max(1, int(nf) + (1 if rng.random() < nf - int(nf) else 0))
                booked = ncases_cap + (1 if rng.random() < 0.55 else 0)
                nc = min(booked, rng.poisson(CANC_RATE[site] * (1.25 if ia else 1) * (1.2 if d.month in (1, 2) else 1)))
                done = max(0, booked - nc)
                done = min(done, ncases_cap)
                fill = {"CRI": 0.93, "EGH": 0.91, "TSH": 0.955}[site] * rng.normal(1, 0.035)   # mixed lists fill the gaps between cases
                touch = float(min(planned, avail * fill * done / ncases_cap)) if done else 0.0
                sess.append((f"S{sid:06d}", d.strftime("%Y-%m-%d"), site, f"{site}-T{th:02d}", half, sp, planned, round(late, 1), round(early, 1),
                             round(touch, 1), booked, done))
                for _ in range(nc):
                    canc.append((f"S{sid:06d}", d.strftime("%Y-%m-%d"), site, sp, rng.choice(C.CANC_REASONS, p=CANC_P[site])))
                mo = d.strftime("%Y-%m-01")
                dc_p = min(0.995, bads * DC_SITE[site] * (0.94 + 0.05 * min(yrs, 2.5) / 2.5))
                ndc = rng.binomial(done, dc_p) if done else 0
                for cls, n in (("Day case", ndc), ("Ordinary elective", done - ndc)):
                    if n:
                        k = (mo, site, sp, pr, cls)
                        act[k] = act.get(k, 0) + n
sess = pd.DataFrame(sess, columns=["session_id", "session_date", "site_code", "theatre", "session", "specialty", "planned_minutes",
                                   "late_start_min", "early_finish_min", "touch_time_min", "cases_booked", "cases_done"])
# DQ: duplicated session rows, missing touch time, negative late starts (clock entered before the planned start)
sess = pd.concat([sess, sess.sample(frac=0.015, random_state=3)], ignore_index=True)
sess.loc[sess.sample(frac=0.01, random_state=4).index, "touch_time_min"] = np.nan
neg = sess.sample(frac=0.004, random_state=5).index
sess.loc[neg, "late_start_min"] = -sess.loc[neg, "late_start_min"] - 5
save(sess, "theatre_sessions")
save(pd.DataFrame(canc, columns=["session_id", "session_date", "site_code", "specialty", "reason"]), "theatre_cancellations")
act = pd.DataFrame([(*k, v) for k, v in act.items()], columns=["month", "site_code", "specialty", "procedure", "patient_class", "spells"])
save(act, "elective_activity")

# ------------------------------------------------------------------ outpatients (month x site x function x type x mode x IMD quintile)
DNA_Q = np.array([.106, .082, .064, .052, .043])
op = []
for mo in MONTHS:
    t = mo + pd.Timedelta(days=14)
    yrs = (t - START).days / 365.25
    virt = 0.175 + 0.03 * min(yrs, 2.5)
    pifu = 0.0 if t < PIFU else min(0.056, 0.022 + 0.034 * (t - PIFU).days / 365)
    sms = 0.88 if t >= pd.Timestamp("2026-01-01") else 1.0
    ia = 0.92 if any(a.to_period("M") == mo.to_period("M") for a, _ in IA) else 1.0
    days_f = {8: .9, 12: .82}.get(mo.month, 1.0)
    for site, sshare in RTT_SITES.items():
        for f in C.FUNCTIONS:
            fn, fu = f[0], f[8]
            firsts = TRUST_WEEKLY_STARTS * 4.33 * f[3] * sshare * 0.86 * demand_factor(t) * ia
            fur = fu * (1 - 0.04 * min(yrs, 2.5)) * (1 - (pifu * 1.2))
            for typ, vol in (("First", firsts), ("Follow-up", firsts * fur)):
                for mode, ms in (("Face to face", 1 - virt), ("Virtual", virt)):
                    for qi, q in enumerate(C.IMD_Q):
                        booked = vol * ms * QB[qi] * days_f * rng.normal(1, 0.03)
                        dna_r = DNA_Q[qi] * (0.72 if mode == "Virtual" else 1) * (1.08 if typ == "Follow-up" else 1) * sms
                        dna = booked * dna_r
                        att = booked - dna
                        moved = att * pifu * (1.6 if typ == "Follow-up" else 0.6) if fn not in ("Other",) else 0
                        op.append((mo.strftime("%Y-%m-%d"), site, fn, typ, mode, q, booked, att, dna, moved))
op = pd.DataFrame(op, columns=["month", "site_code", "treatment_function", "appointment_type", "mode", "imd_quintile", "booked",
                               "attended", "dna", "moved_to_pifu"])
for c in ["booked", "attended", "dna", "moved_to_pifu"]:
    op[c] = op[c].round().astype(int)
op["booked"] = op.attended + op.dna
save(op, "outpatient_activity")

# ------------------------------------------------------------------ diagnostics (DM01: month x site x test)
dg = []
for mo in MONTHS:
    t = mo + pd.Timedelta(days=14)
    yrs = (t - START).days / 365.25
    seas = {12: 1.18, 1: 1.12, 8: 1.10, 4: 1.08}.get(mo.month, 1.0)
    for test, grp, ref, b6, cdc in C.DIAG_TESTS:
        tot_wl = ref * 1.35 * (1 + 0.03 * yrs)
        share6 = 1.15 * b6 * seas * (1 - 0.06 * min(yrs, 2.5))
        if cdc and t >= CDC:
            share6 *= 1 - 0.38 * min(1.0, (t - CDC).days / 150)
        share6 = float(np.clip(share6 * rng.normal(1, 0.06), 0.01, 0.7))
        cdc_share = (0.24 if t < CDC else 0.40) if cdc else 0
        for site, ssh in (("CRI", (1 - cdc_share) * 0.62), ("EGH", (1 - cdc_share) * 0.38), ("HCD", cdc_share)):
            if ssh <= 0:
                continue
            wl = tot_wl * ssh
            s6 = share6 * (0.65 if site == "HCD" else 1.0)
            w6 = wl * s6
            w13 = w6 * (0.33 + 0.25 * s6)
            tests = ref * ssh * (1 + 0.035 * yrs) * (1.08 if site == "HCD" and t >= CDC else 1) * {12: .86, 8: .93}.get(mo.month, 1)
            dg.append((mo.strftime("%Y-%m-%d"), site, test, grp, cdc, wl, w6, w13, tests))
dg = pd.DataFrame(dg, columns=["month", "site_code", "test", "modality_group", "cdc_eligible", "waiting_list", "waiting_6plus",
                               "waiting_13plus", "tests_performed"])
for c in ["waiting_list", "waiting_6plus", "waiting_13plus", "tests_performed"]:
    dg[c] = dg[c].round().astype(int)
alias = dg.sample(frac=0.04, random_state=6).index
dg.loc[alias, "test"] = dg.loc[alias, "test"].replace({"Non-obstetric ultrasound": "NOUS", "Echocardiography": "ECHO", "MRI": "Magnetic Resonance Imaging"})
save(dg, "diagnostics_dm01")

# ------------------------------------------------------------------ cancer waiting times (month x tumour group)
cw = []
for mo in MONTHS:
    t = mo + pd.Timedelta(days=14)
    yrs = (t - START).days / 365.25
    dip = {12: -0.035, 8: -0.02, 1: -0.015}.get(mo.month, 0)
    for tg, refm, conv, fds0, d62 in C.TUMOURS:
        ref = refm * (1 + 0.04 * yrs) * rng.normal(1, 0.05)
        fit = 0.07 * min(1.0, max(0.0, (t - pd.Timestamp("2025-04-01")).days / 240)) if tg == "Lower GI" else 0
        fds = np.clip(fds0 - 0.025 + 0.03 * min(yrs, 2.5) / 2.5 + dip + fit + rng.normal(0, 0.012), 0.4, 0.97)
        p62 = np.clip(d62 - 0.045 + 0.06 * min(yrs, 2.5) / 2.5 + dip * 1.2 + fit * 0.7 + rng.normal(0, 0.02), 0.3, 0.97)
        p31 = np.clip(0.905 + 0.02 * min(yrs, 2.5) / 2.5 + dip * 0.5 + rng.normal(0, 0.01), 0.7, 0.995)
        n62 = ref * conv * 0.95
        n31 = n62 * 1.45
        cw.append((mo.strftime("%Y-%m-%d"), tg, ref, ref * fds, n31, n31 * p31, n62, n62 * p62))
cw = pd.DataFrame(cw, columns=["month", "tumour_group", "fds_told", "fds_within_28", "treated_31", "within_31", "treated_62", "within_62"])
for c in cw.columns[2:]:
    cw[c] = cw[c].round().astype(int)
save(cw, "cancer_waiting_times")
