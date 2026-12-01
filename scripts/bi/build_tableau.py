"""Build the Tableau workbook (.twb) and packaged workbook (.twbx) for the elective-recovery dashboard.

Inputs : tableau/data/tb_*.csv (build_tableau_data.py), tableau/images/tab_<page>.png (design.py)
Outputs: tableau/<Stem>.twb   -> text connections + background images on C:/Users/user/Documents/ChatGPT/8 Portfolio/<project>/tableau/
         tableau/<Stem>.twbx  -> zip: <Stem>.twb + Data/tableau_data/*.csv + Image/*.png (relative paths)
         tableau/interactivity_report.txt  -> which sheets each quick filter / filter action reaches
Layout : each dashboard (1600 x 1000) = NHS-styled background image (rail, banner, tile + card frames) at the back,
         page captions on the rail (navigate with the dashboard tabs; no <button> objects in v18.1), quick filters in the filter strip, KPI tiles and charts on the card frames.
No parameters (the what-if uses precomputed scenarios). Written in the Tableau 2024.2 file format (version 18.1).
Validate: python3 scripts/bi/validate_tableau.py <twb_2026.x.xsd>  and  python3 scripts/bi/audit_tableau.py
SYNTHETIC DATA - Calderbrook Teaching Hospitals NHS Trust is fictional.
"""
import csv
import json
import os
import re
import sys
import uuid
import zipfile
from xml.sax.saxutils import quoteattr, escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TDATA = os.path.join(ROOT, "tableau", "data")
TIMG = os.path.join(ROOT, "tableau", "images")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG  # noqa: E402
import pages as PG  # noqa: E402
from palette import (NHS_BLUE, NHS_DARK_BLUE, NHS_LIGHT_BLUE, NHS_AQUA_GREEN, NHS_AQUA_BLUE, NHS_GREEN, NHS_RED, NHS_ORANGE,  # noqa: E402
                     NHS_DARK_GREY, NHS_MID_GREY, NHS_PALE_GREY, NHS_BRIGHT_BLUE, TEXT, BORDER, GREY_BAR, WHITE, TINT_BLUE,
                     TINT_LIGHT_BLUE, CATEGORICAL, SEQ_BLUE)

STEM = CFG.P["file_stem"]
WIN_ROOT = f"C:/Users/user/Documents/ChatGPT/8 Portfolio/{CFG.P['project_slug']}/tableau"
WIN_DIR = WIN_ROOT + "/data"
PKG_DIR = "Data/tableau_data"
NS = uuid.UUID("7d2b9c41-5e0a-4f3b-8c6d-4e4853546162")
# names used by the shared machinery below
PLUM, MUTED, CARD_BG, PAGE_BG, SKY, VIOLET = NHS_DARK_BLUE, NHS_MID_GREY, WHITE, NHS_PALE_GREY, NHS_LIGHT_BLUE, NHS_BLUE
_F = json.load(open(os.path.join(ROOT, "reports", "findings.json")))
DW, DH = PG.LAYOUT["tab"]["W"], PG.LAYOUT["tab"]["H"]


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def uid(*p):
    return "{" + str(uuid.uuid5(NS, "|".join(p))).upper() + "}"


def A(v):
    return quoteattr(str(v))


# ============================================================ data sources and calculated fields
PCT = "p0.0%"
N0 = "n#,##0;-#,##0"
N1 = "n#,##0.0;-#,##0.0"
N2 = "n#,##0.00;-#,##0.00"
LMF = "[Month] = [Latest Month]"
MONTH_TABLES = ["tb_rtt", "tb_theatre", "tb_outpatients", "tb_diagnostics", "tb_cancer", "tb_equity", "tb_rtt_trend", "tb_cancer_trend"]
LM_TABLES = ["tb_rtt", "tb_theatre", "tb_outpatients", "tb_diagnostics", "tb_cancer", "tb_equity"]
CALCS = {t: [("Latest Month", "{FIXED : MAX([Month])}", None),
             ("Latest Flag", 'IF [Month] = [Latest Month] THEN "Latest month" ELSE "Earlier months" END', None),
             ("PY Month Label", "LEFT(DATENAME('month', DATEADD('month', -12, MIN([Latest Month]))), 3) + \" \" + "
                                "RIGHT(STR(YEAR(DATEADD('month', -12, MIN([Latest Month])))), 2)", None)]
         for t in LM_TABLES}
CALCS.update({t: [] for t in ("tb_rtt_trend", "tb_cancer_trend", "tb_whatif", "tb_whatif_long", "tb_whatif_path", "tb_scorecard")})
AGG_STRING = {"PY Month Label"}
DATE_CALCS = {"Latest Month"}
STRING_CALCS = set()
BOOL_CALCS = set()
TREND_CAPS = set()


def _py(expr, table):
    hdr = _header(table)
    return re.sub(r"\[([^\]]+)\]", lambda m: f"[Py {m.group(1)}]" if ("Py " + m.group(1)) in hdr else m.group(0), expr)


_HDR = {}


def _header(table):
    if table not in _HDR:
        with open(os.path.join(TDATA, table + ".csv"), newline="", encoding="utf-8") as fh:
            _HDR[table] = next(csv.reader(fh))
    return _HDR[table]


def kpi_expr(table, name, lm_x, py_x, kind="pts", hib=True, fmt=PCT, unit=""):
    """Tile calcs from explicit latest-month and prior-year expressions: (LM), (PY), Delta Label, Trend (Better/Worse)."""
    lm, py_ = f"{name} (LM)", f"{name} (PY)"
    c = CALCS[table]
    c.append((lm, lm_x, fmt))
    c.append((py_, py_x, fmt))
    if kind == "pts":
        dx, suf = f"ROUND(ABS([{lm}] - [{py_}]) * 100, 1)", '" pts"'
    elif kind == "pct":
        dx, suf = f"ROUND(ABS([{lm}] / [{py_}] - 1) * 100, 1)", '"%"'
    else:
        dx, suf = f"ROUND(ABS([{lm}] - [{py_}]), {2 if fmt == N2 else 1})", f'"{unit}"'
    c.append((f"{name} Delta Label", f'IF ISNULL([{py_}]) OR [{py_}] = 0 THEN "no comparison" ELSE '
                                     f'(IF [{lm}] >= [{py_}] THEN "\u25b2 " ELSE "\u25bc " END) + STR({dx}) + {suf} + " vs " + [PY Month Label] END', None))
    better = f"[{lm}] >= [{py_}]" if hib else f"[{lm}] <= [{py_}]"
    c.append((f"{name} Trend", f'IF ISNULL([{py_}]) OR [{py_}] = 0 THEN "No comparison" ELSEIF {better} THEN "Better" ELSE "Worse" END', None))
    AGG_STRING.update({f"{name} Delta Label", f"{name} Trend"})
    TREND_CAPS.add(f"{name} Trend")


def kpi(table, name, num, den=None, kind="pts", hib=True, fmt=PCT, den_agg="SUM", scale="", unit="", num_agg="SUM"):
    """Latest month in view (LM) vs the same month a year earlier (Py columns) + delta label + Better/Worse for colour."""
    def agg(lm):
        n = num if lm else _py(num, table)
        x = f"{num_agg}(IF {LMF} THEN {n} END)"
        if den:
            dd = den if lm else _py(den, table)
            x = f"{x} / {den_agg}(IF {LMF} THEN {dd} END)"
        return x + scale
    kpi_expr(table, name, agg(True), agg(False), kind, hib, fmt, unit)


def sel(cond, col):
    return f"(IF {cond} THEN {col} END)"


# ---- RTT waiting list (month x site x function x wait group; stock at month end)
CALCS["tb_rtt"] += [("RTT 18w %", "SUM([Within 18 Weeks]) / SUM([Pathways])", PCT),
                    ("RTT 18w % (latest)", f"SUM(IF {LMF} THEN [Within 18 Weeks] END) / SUM(IF {LMF} THEN [Pathways] END)", PCT),
                    ("Pathways (latest)", f"SUM(IF {LMF} THEN [Pathways] END)", N0),
                    ("Waiting List (total)", "SUM([Pathways])", N0),
                    ("Long Waiters 52+", "SUM([Over 52 Weeks])", N0)]
kpi("tb_rtt", "RTT List", "[Pathways]", kind="pct", hib=False, fmt=N0)
kpi("tb_rtt", "RTT 18w", "[Within 18 Weeks]", "[Pathways]")
kpi("tb_rtt", "RTT 52w", "[Over 52 Weeks]", kind="pct", hib=False, fmt=N0)
kpi("tb_rtt", "RTT 65w", "[Over 65 Weeks]", kind="pct", hib=False, fmt=N0)
kpi("tb_rtt", "RTT Median", "[Trust Median Weeks]", kind="abs", hib=False, fmt=N1, unit=" wks", num_agg="MAX")
kpi("tb_rtt", "RTT P92", "[Trust P92 Weeks]", kind="abs", hib=False, fmt=N1, unit=" wks", num_agg="MAX")
CALCS["tb_rtt"] += [("Flow Total", "SUM([Flow Pathways])", N0)]
for _t in ("tb_rtt_trend", "tb_cancer_trend", "tb_whatif_path"):
    CALCS[_t] += [("Performance %", "SUM([Num]) / SUM([Den])", PCT)]
# ---- theatres
CALCS["tb_theatre"] += [("Capped Utilisation %", "SUM([Capped Touch Minutes]) / SUM([Valid Planned Minutes])", PCT),
                        ("Cases per List", "SUM([Cases Done]) / SUM([Sessions])", N2)]
kpi("tb_theatre", "Util", "[Capped Touch Minutes]", "[Valid Planned Minutes]")
kpi("tb_theatre", "Cases List", "[Cases Done]", "[Sessions]", kind="abs", fmt=N2)
kpi("tb_theatre", "Canc Rate", "[Cancelled Cases]", "[Cases Booked]", hib=False)
kpi("tb_theatre", "Late Start", "[Late Start Minutes]", "[Sessions]", kind="abs", hib=False, fmt=N1, unit=" min")
CALCS["tb_theatre"] += [("Cancellation Share", "SUM([Cancellations]) / MIN({EXCLUDE [Reason], [Reason Highlight] : SUM([Cancellations])})", PCT)]
BADS = '[BADS] = "BADS basket"'
CALCS["tb_theatre"] += [("Day Case Rate (BADS)", f"SUM({sel(BADS, '[Day Case Spells]')}) / SUM({sel(BADS, '[Spells]')})", PCT)]
kpi("tb_theatre", "Day Case", sel(BADS, "[Day Case Spells]"), sel(BADS, "[Spells]"))
kpi("tb_theatre", "Spells", "[Spells]", kind="pct", fmt=N0)
# ---- outpatients
FIRST, FU = '[Appointment Type] = "First"', '[Appointment Type] = "Follow-up"'
Q1 = '[IMD Quintile] = "Q1 most deprived"'
CALCS["tb_outpatients"] += [("DNA Rate", "SUM([DNA]) / SUM([Booked])", PCT),
                            ("Follow-up Ratio", f"SUM({sel(FU, '[Attended]')}) / SUM({sel(FIRST, '[Attended]')})", N2),
                            ("PIFU Rate", "SUM([Moved to PIFU]) / SUM([Attended])", PCT),
                            ("Attended (total)", "SUM([Attended])", N0)]
kpi("tb_outpatients", "First", sel(FIRST, "[Attended]"), kind="pct", fmt=N0)
kpi("tb_outpatients", "FU Ratio", sel(FU, "[Attended]"), sel(FIRST, "[Attended]"), kind="abs", hib=False, fmt=N2)
kpi("tb_outpatients", "DNA", "[DNA]", "[Booked]", hib=False)
kpi("tb_outpatients", "PIFU", "[Moved to PIFU]", "[Attended]")
kpi("tb_outpatients", "Virtual", sel('[Mode] = "Virtual"', "[Attended]"), "[Attended]")
kpi("tb_outpatients", "DNA Q1", sel(Q1, "[DNA]"), sel(Q1, "[Booked]"), hib=False)
# ---- diagnostics and cancer
CALCS["tb_diagnostics"] += [("DM01 6+ %", "SUM([Waiting 6 Plus]) / SUM([Waiting List])", PCT),
                            ("DM01 6+ % (latest)", f"SUM(IF {LMF} THEN [Waiting 6 Plus] END) / SUM(IF {LMF} THEN [Waiting List] END)", PCT)]
kpi("tb_diagnostics", "DM01 6w", "[Waiting 6 Plus]", "[Waiting List]", hib=False)
kpi("tb_diagnostics", "DM01 List", "[Waiting List]", kind="pct", hib=False, fmt=N0)
kpi("tb_diagnostics", "CDC Tests", sel('[Site] = "Hebley CDC"', "[Tests Performed]"), kind="pct", fmt=N0)
CALCS["tb_cancer"] += [("FDS %", "SUM([FDS Within 28]) / SUM([FDS Told])", PCT), ("31-Day %", "SUM([Within 31 Days]) / SUM([Treated 31])", PCT),
                       ("62-Day %", "SUM([Within 62 Days]) / SUM([Treated 62])", PCT)]
kpi("tb_cancer", "FDS", "[FDS Within 28]", "[FDS Told]")
kpi("tb_cancer", "CWT31", "[Within 31 Days]", "[Treated 31]")
kpi("tb_cancer", "CWT62", "[Within 62 Days]", "[Treated 62]")
# ---- equity (month x function x IMD x age)
Q5 = '[IMD Quintile] = "Q5 least deprived"'
CALCS["tb_equity"] += [("EQ 18w % (latest)", f"SUM(IF {LMF} THEN [Within 18 Weeks] END) / SUM(IF {LMF} THEN [Pathways] END)", PCT)]


def _eqgap(py):
    p = (lambda e: _py(e, "tb_equity")) if py else (lambda e: e)
    r = lambda q: (f"SUM(IF {LMF} AND {q} THEN {p('[Within 18 Weeks]')} END) / SUM(IF {LMF} AND {q} THEN {p('[Pathways]')} END)")
    return f"({r(Q5)} - {r(Q1)}) * 100"


kpi_expr("tb_equity", "EQ Gap", _eqgap(False), _eqgap(True), kind="abs", hib=False, fmt=N1, unit=" pts")
kpi("tb_equity", "EQ Q1 52w", sel(Q1, "[Over 52 Weeks]"), "[Over 52 Weeks]", hib=False)
kpi("tb_equity", "EQ 80+", sel('[Age Band] = "80+"', "[Within 18 Weeks]"), sel('[Age Band] = "80+"', "[Pathways]"))
# ---- what-if (fixed scenarios at March 2027) - tiles at the shown scenario vs no extra sessions
SC = PG.SCEN_TAB
W_ = CALCS["tb_whatif"]
W_ += [("18 Weeks at Mar-27", "AVG([WI Within 18 Share])", PCT)]
for nm, col, kind, hib, fmt in (("WI 18w", "WI Within 18 Share", "pts", True, PCT), ("WI 52w", "WI Over 52", "pct", False, N0),
                                ("WI List", "WI List", "pct", False, N0)):
    W_.append((f"{nm} ({SC} sessions)", f"SUM(IF [Extra Sessions] = {SC} THEN [{col}] END)", fmt))
    W_.append((f"{nm} (no change)", f"SUM(IF [Extra Sessions] = 0 THEN [{col}] END)", fmt))
    a, s_ = f"[{nm} (no change)]", f"[{nm} ({SC} sessions)]"
    dx = f"STR(ROUND(ABS({s_} - {a}) * 100, 1)) + \" pts\"" if kind == "pts" else f"STR(ROUND(ABS({s_} / {a} - 1) * 100, 0)) + \"%\""
    W_.append((f"{nm} Delta Label", f'(IF {s_} >= {a} THEN "\u25b2 " ELSE "\u25bc " END) + {dx} + " vs no extra sessions"', None))
    W_.append((f"{nm} Trend", f'IF {s_} {">=" if hib else "<="} {a} THEN "Better" ELSE "Worse" END', None))
    AGG_STRING.update({f"{nm} Delta Label", f"{nm} Trend"})
    TREND_CAPS.add(f"{nm} Trend")

CAPTIONS = {"tb_rtt": "RTT waiting list and clock flows (Record)", "tb_rtt_trend": "18 weeks vs trajectory (long)",
            "tb_theatre": "Theatres, activity and cancellations (Record)",
            "tb_outpatients": "Outpatient attendances", "tb_diagnostics": "Diagnostics DM01 (month x site x test)",
            "tb_cancer": "Cancer waiting times by tumour group", "tb_cancer_trend": "Cancer standards (long)",
            "tb_equity": "RTT equity (deprivation and age)", "tb_whatif": "What-if scenarios (March 2027)",
            "tb_whatif_long": "What-if scenario table", "tb_whatif_path": "What-if 18-week path", "tb_scorecard": "Scorecard (latest month)"}
DIM_NUMERIC = {"Extra Sessions", "KPI Order", "Metric Order", "Wait Group Order"}


def cap_is_agg_string(cap):
    return cap in AGG_STRING


class DS:
    def __init__(self, table):
        self.table = table
        self.name = "federated." + uuid.uuid5(NS, table).hex[:28]
        self.conn = "textscan." + uuid.uuid5(NS, table + "conn").hex[:28]
        self.caption = CAPTIONS[table]
        path = os.path.join(TDATA, table + ".csv")
        with open(path, newline="", encoding="utf-8") as fh:
            rd = csv.reader(fh)
            self.header = next(rd)
            sample = [r for _, r in zip(range(3000), rd)]
        self.types = {}
        for i, h in enumerate(self.header):
            vals = [r[i] for r in sample if r[i] != ""]
            self.types[h] = self.infer(h, vals)
        self.calcs = []
        for j, (cap, formula, fmt) in enumerate(CALCS[table]):
            cid = "Calculation_" + str(int(uuid.uuid5(NS, table + cap).hex[:15], 16))[:18]
            self.calcs.append({"caption": cap, "id": cid, "formula": formula, "fmt": fmt})
        clash = [c["caption"] for c in self.calcs if c["caption"] in self.header]
        if clash:
            raise ValueError(f"{table}: calculated field caption(s) {clash} equal a CSV column name - rename them")
        cap2id = {c["caption"]: c["id"] for c in self.calcs}
        for c in self.calcs:   # replace references to other calcs by their internal names
            f = c["formula"]
            for cap, cid in sorted(cap2id.items(), key=lambda x: -len(x[0])):
                f = f.replace(f"[{cap}]", f"[{cid}]")
            c["formula_xml"] = f
            c["agg_string"] = cap_is_agg_string(c["caption"])
            c["is_lod"] = f.strip().startswith("{")
            c["is_string"] = ((f.strip().startswith("IF") and "THEN \"" in f) or c["caption"] in STRING_CALCS) and not c["agg_string"]
            c["is_date"] = f.strip().startswith("DATE(") or c["caption"] in DATE_CALCS
            c["is_bool"] = c["caption"] in BOOL_CALCS
            refs = set(re.findall(r"\[([^\]]+)\]", f))
            for r in refs:
                if not (r in self.types or r.startswith("Calculation_") or r in ("Parameters", "Parameter 1")):
                    raise ValueError(f"{table}: calc {c['caption']} references unknown field [{r}]")

    @staticmethod
    def infer(h, vals):
        if not vals:
            return "string"
        if all(re.fullmatch(r"-?\d+", v) for v in vals):
            return "integer"
        if all(re.fullmatch(r"-?\d+(\.\d+)?([eE]-?\d+)?", v) for v in vals):
            return "real"
        if all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) for v in vals):
            return "date"
        return "string"

    def role(self, h):
        t = self.types[h]
        if t in ("string", "date") or h in DIM_NUMERIC:
            return "dimension", ("ordinal" if t in ("integer", "date") else "nominal")
        return "measure", "quantitative"

    def field(self, caption):
        """Return (internal name, is_calc) for a caption/column."""
        for c in self.calcs:
            if c["caption"] == caption:
                return c["id"], c
        if caption not in self.types:
            raise KeyError(f"{self.table}: unknown field {caption}")
        return caption, None

    def column_xml(self, h, indent):
        dt = self.types[h]
        role, typ = self.role(h)
        extra = ""
        if h == "Latitude":
            extra = " semantic-role='[Geographical].[Latitude]'"
        elif h == "Longitude":
            extra = " semantic-role='[Geographical].[Longitude]'"
        agg = "" if role == "dimension" else ""
        return f"{indent}<column datatype={A(dt)} name={A('[' + h + ']')} role={A(role)}{extra} type={A(typ)}{agg} />"

    def calc_xml(self, c, indent):
        if c["agg_string"]:
            dt, role, typ = "string", "measure", "nominal"
        elif c.get("is_bool"):
            dt, role, typ = "boolean", "dimension", "nominal"
        elif c["is_string"]:
            dt, role, typ = "string", "dimension", "nominal"
        elif c["is_date"]:
            dt, role, typ = "date", "dimension", "ordinal"
        else:
            dt, role, typ = "real", "measure", "quantitative"
        fmt = f" default-format={A(c['fmt'])}" if c["fmt"] else ""
        return (f"{indent}<column caption={A(c['caption'])} datatype={A(dt)}{fmt} name={A('[' + c['id'] + ']')} role={A(role)} type={A(typ)}>\n"
                f"{indent}  <calculation class='tableau' formula={A(c['formula_xml'])} />\n{indent}</column>")

    def xml(self, directory):
        cols = "\n".join(f"              <column datatype={A(self.types[h])} name={A(h)} ordinal={A(i)} />" for i, h in enumerate(self.header))
        L = [f"    <datasource caption={A(self.caption)} inline='true' name={A(self.name)} version='18.1'>",
             "      <connection class='federated'>",
             "        <named-connections>",
             f"          <named-connection caption={A(self.table)} name={A(self.conn)}>",
             f"            <connection class='textscan' directory={A(directory)} filename={A(self.table + '.csv')} password='' server='' />",
             "          </named-connection>",
             "        </named-connections>",
             f"        <relation connection={A(self.conn)} name={A(self.table + '.csv')} table={A('[' + self.table + '#csv]')} type='table'>",
             "          <columns character-set='UTF-8' header='yes' locale='en_GB' separator=','>",
             cols,
             "          </columns>",
             "        </relation>",
             "      </connection>",
             "      <aliases enabled='yes' />"]
        for h in self.header:
            L.append(self.column_xml(h, "      "))
        for c in self.calcs:
            L.append(self.calc_xml(c, "      "))
        L.append("    </datasource>")
        return "\n".join(L)


# ============================================================ worksheets
class Sheet:
    """Small worksheet spec -> XML.
    Shelf items are captions; prefix 'd:' dimension (discrete), 'q:' continuous dimension, 'sum:'/'avg:' aggregation of a column,
    no prefix = calculated field (aggregate or string dimension)."""

    def __init__(self, name, ds, rows=(), cols=(), mark="Automatic", color=None, size=None, text=None, lod=(), title=None,
                 sort=None, mark_color=None, label=False, ban=None, nonnull=None, tooltip=(), legend=None, legend_w=None, axis_max=None,
                 top=None, font=9, member_filter=None):
        self.__dict__.update(locals())
        del self.__dict__["self"]

    def inst(self, item):
        ds = self.ds
        if ":" in item and item.split(":", 1)[0] in ("yr", "qr", "mn"):
            kind, cap = item.split(":", 1)
            internal, _ = ds.field(cap)
            deriv = {"yr": "Year", "qr": "Quarter", "mn": "Month"}[kind]
            return f"[{kind}:{internal}:ok]", internal, deriv, "ordinal"
        if ":" in item and item.split(":", 1)[0] in ("d", "q", "sum", "avg"):
            kind, cap = item.split(":", 1)
        else:
            kind, cap = "calc", item
        internal, calc = ds.field(cap)
        if kind == "calc" and calc and calc["agg_string"]:
            return f"[usr:{internal}:nk]", internal, "User", "nominal"
        if kind == "d" or (kind == "calc" and calc and (calc["is_string"] or calc.get("is_bool"))):
            dt = ds.types.get(internal)
            t = "ordinal" if dt in ("integer", "date") else "nominal"
            suffix = "ok" if t == "ordinal" else "nk"
            return f"[none:{internal}:{suffix}]", internal, "None", t
        if kind == "q":
            return f"[none:{internal}:qk]", internal, "None", "quantitative"
        if kind == "sum":
            return f"[sum:{internal}:qk]", internal, "Sum", "quantitative"
        if kind == "avg":
            return f"[avg:{internal}:qk]", internal, "Avg", "quantitative"
        if calc and calc["is_lod"]:
            return f"[min:{internal}:qk]", internal, "Min", "quantitative"
        return f"[usr:{internal}:qk]", internal, "User", "quantitative"

    def table_style(self):
        """Worksheet-level formatting: centred BAN cells; light gridlines; muted axis/header text."""
        rules = []
        if self.ban:
            rules.append("          <style-rule element='cell'>\n            <format attr='text-align' value='center' />\n"
                         "            <format attr='vertical-align' value='center' />\n          </style-rule>")
        # hide 'Weather ..' / 'DTC ..' field-label headers; size discrete row headers to their longest member
        rules.append("          <style-rule element='worksheet'>\n"
                     "            <format attr='display-field-labels' scope='rows' value='false' />\n"
                     "            <format attr='display-field-labels' scope='cols' value='false' />\n          </style-rule>")
        widths = []
        for r in self.rows:
            inst = self.inst(r)
            if inst[3] == "quantitative":
                continue
            if inst[1] in self.ds.types:
                longest = max((len(v) for v in _members(self.ds, inst[1])), default=8)
            else:
                longest = 12
            # width from the same glyph estimate the audit uses (pt * 1.333 * 0.55 px per char) + 20 px padding
            px = max(60, min(230, int(longest * self.font * 1.333 * 0.55 + 0.999) + 20))
            widths.append(f"            <format attr='width' field={A(self.ref(r))} value='{px}' />")
        widths.append(f"            <format attr='font-size' value='{self.font}' />")
        widths.append(f"            <format attr='color' value='{TEXT}' />")
        rules.append("          <style-rule element='header'>\n" + "\n".join(widths) + "\n          </style-rule>")
        rules.append(f"          <style-rule element='gridline'>\n            <format attr='stroke-color' value='{BORDER}' />\n          </style-rule>")
        axis_enc = ""
        if self.axis_max:
            fld, mx = self.axis_max
            scope = "cols" if fld in self.cols else "rows"
            axis_enc = (f"            <encoding attr='space' class='0' field={A(self.ref(fld))} field-type='quantitative' "
                        f"max='{mx}' min='0' range-type='fixed' scope='{scope}' type='space' />\n")
        if self.color and self.inst(self.color)[3] != "quantitative":
            rules.append("          <style-rule element='mark'>\n" + palette_encoding(self.ref(self.color), cat_map(self), "            ")
                         + "\n          </style-rule>")
        rules.append(f"          <style-rule element='axis'>\n{axis_enc}            <format attr='color' value='{MUTED}' />\n          </style-rule>")
        return "        <style>\n" + "\n".join(rules) + "\n        </style>\n"

    def legend_field(self):
        """Full field reference for a categorical colour legend (None for measures / fixed single colours)."""
        if not self.color or self.ban:
            return None
        if self.legend is False:
            return None
        inst = self.inst(self.color)
        if inst[3] == "quantitative" and self.legend is not True:
            return None
        return self.ref(self.color)

    def ref(self, item):
        return f"[{self.ds.name}].{self.inst(item)[0]}"

    @property
    def is_map(self):
        return "avg:Latitude" in self.rows and "avg:Longitude" in self.cols

    def uses_param(self):
        items = list(self.rows) + list(self.cols) + [x for x in (self.color, self.size, self.text) if x] + list(self.tooltip)
        items += [it for it, _ in (self.member_filter or [])]
        if self.sort:
            items.append(self.sort[1])
        for it in items:
            internal = self.inst(it)[1]
            calc = next((c for c in self.ds.calcs if c["id"] == internal), None)
            if calc and self._calc_uses_param(calc):
                return True
        return False

    def _calc_uses_param(self, calc, depth=0):
        if "[Parameters]" in calc["formula_xml"]:
            return True
        if depth > 4:
            return False
        for r in re.findall(r"\[([^\]]+)\]", calc["formula_xml"]):
            sub = next((c for c in self.ds.calcs if c["id"] == r), None)
            if sub and self._calc_uses_param(sub, depth + 1):
                return True
        return False

    def xml(self):
        ds = self.ds
        items = list(self.rows) + list(self.cols) + [x for x in (self.color, self.size, self.text) if x] + list(self.lod) + list(self.tooltip)
        if self.sort:
            items.append(self.sort[1])
        nn = [self.nonnull] if isinstance(self.nonnull, str) else list(self.nonnull or [])
        items += nn
        flt = getattr(self, "filters", [])
        items += [f["item"] for f in flt]
        items += [it for it, _ in (self.member_filter or [])]
        deps_cols, deps_inst, seen_c, seen_i = [], [], set(), set()
        for it in items:
            iname, internal, deriv, typ = self.inst(it)
            if internal not in seen_c:
                seen_c.add(internal)
                calc = next((c for c in ds.calcs if c["id"] == internal), None)
                if calc:
                    # include every referenced column / calc, recursively (dependencies before dependants)
                    def walk(cc, depth=0):
                        for r in re.findall(r"\[([^\]]+)\]", cc["formula_xml"]):
                            if r in seen_c:
                                continue
                            if r in ds.types:
                                seen_c.add(r)
                                deps_cols.append(ds.column_xml(r, "            "))
                                continue
                            sub = next((c for c in ds.calcs if c["id"] == r), None)
                            if sub and depth < 8:
                                seen_c.add(r)
                                walk(sub, depth + 1)
                                deps_cols.append(ds.calc_xml(sub, "            "))
                    walk(calc)
                    deps_cols.append(ds.calc_xml(calc, "            "))
                else:
                    deps_cols.append(ds.column_xml(internal, "            "))
            if iname not in seen_i:
                seen_i.add(iname)
                deps_inst.append(f"            <column-instance column={A('[' + internal + ']')} derivation={A(deriv)} name={A(iname)} pivot='key' type={A(typ)} />")
        title = ""
        if self.title:
            title = ("      <layout-options>\n        <title>\n          <formatted-text>\n"
                     f"            <run bold='true' fontcolor='{PLUM.lower()}' fontname='Segoe UI Semibold' fontsize='10'>{escape(self.title)}</run>\n"
                     "          </formatted-text>\n        </title>\n      </layout-options>\n")
        filt = ""
        slices = ""
        refs = [self.ref(x) for x in nn]
        filt = "".join(f"          <filter class='quantitative' column={A(r)} included-values='non-null' />\n" for r in refs)
        for f in flt:
            r = self.ref(f["item"])
            refs.append(r)
            if f["kind"] == "range":
                # Month range (continuous date). context='true' so 'latest month' FIXED calcs follow the selected range
                filt += (f"          <filter class='quantitative' column={A(r)} context='true' filter-group='{f['group']}' included-values='in-range'>\n"
                         f"            <min>#{f['min']}#</min>\n            <max>#{f['max']}#</max>\n          </filter>\n")
            else:
                lvl = self.inst(f["item"])[0]
                filt += (f"          <filter class='categorical' column={A(r)} filter-group='{f['group']}'>\n"
                         f"            <groupfilter function='level-members' level={A(lvl)} user:ui-enumeration='all' user:ui-marker='enumerate' />\n"
                         "          </filter>\n")
        for it, members in (self.member_filter or []):
            # Filters-shelf member filter, written as Tableau does for a ticked value (boolean -> true, strings quoted)
            r = self.ref(it)
            lvl = self.inst(it)[0]
            refs.append(r)
            mv = [m if m in ("true", "false") else f'"{m}"' for m in members]
            if len(mv) == 1:
                filt += (f"          <filter class='categorical' column={A(r)}>\n"
                         f"            <groupfilter function='member' level={A(lvl)} member={A(mv[0])} user:ui-domain='database' "
                         "user:ui-enumeration='inclusive' user:ui-marker='enumerate' />\n          </filter>\n")
            else:
                filt += (f"          <filter class='categorical' column={A(r)}>\n"
                         "            <groupfilter function='union' user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate'>\n"
                         + "".join(f"              <groupfilter function='member' level={A(lvl)} member={A(m)} />\n" for m in mv)
                         + "            </groupfilter>\n          </filter>\n")
        if self.top:
            # Top-N on the (single) row dimension by the sort measure, written exactly as Tableau's Filter > Top tab does
            dim = self.rows[0]
            r = self.ref(dim)
            lvl = self.inst(dim)[0]
            calc = next((c for c in ds.calcs if c["id"] == self.inst(self.sort[1])[1]), None)
            expr = calc["formula_xml"] if calc else f"SUM([{self.inst(self.sort[1])[1]}])"
            refs.append(r)
            filt += (f"          <filter class='categorical' column={A(r)}>\n"
                     f"            <groupfilter count='{int(self.top)}' end='top' function='end' units='records' user:ui-marker='end' user:ui-top-by-field='true'>\n"
                     f"              <groupfilter direction='DESC' expression={A(expr)} function='order' user:ui-marker='order'>\n"
                     f"                <groupfilter function='level-members' level={A(lvl)} user:ui-enumeration='all' user:ui-marker='enumerate' />\n"
                     "              </groupfilter>\n            </groupfilter>\n          </filter>\n")
        if refs:
            slices = "          <slices>\n" + "".join(f"            <column>{escape(r)}</column>\n" for r in refs) + "          </slices>\n"
        sort = ""
        if self.sort:
            direction, using, dim = self.sort[0], self.sort[1], self.sort[2]
            sort = f"          <sort class='computed' column={A(self.ref(dim))} direction={A(direction)} using={A(self.ref(using))} />\n"
        enc = []
        for tag, it in (("color", self.color), ("size", self.size), ("text", self.text)):
            if it:
                enc.append(f"              <{tag} column={A(self.ref(it))} />")
        for it in self.lod:
            enc.append(f"              <lod column={A(self.ref(it))} />")
        for it in self.tooltip:
            if self.inst(it)[3] != "quantitative":
                # a plain dimension on the Tooltip shelf made the whole sheet fail to render in Tableau 2026.3
                raise ValueError(f"{self.name}: dimension {it} on tooltip - use a measure or remove it")
            enc.append(f"              <tooltip column={A(self.ref(it))} />")
        enc_xml = ("            <encodings>\n" + "\n".join(enc) + "\n            </encodings>\n") if enc else ""
        label_xml = ""
        if self.ban:
            # value in NHS Dark Blue; the delta run has no fixed colour so it takes the mark colour (Better green / Worse red)
            label_xml = ("            <customized-label>\n              <formatted-text>\n"
                         f"                <run bold='true' fontcolor='{NHS_DARK_BLUE.lower()}' fontname='Segoe UI Semibold' fontsize='20'>&lt;{escape(self.ref(self.text))}&gt;</run>\n"
                         "                <run>Æ&#10;</run>\n"
                         f"                <run bold='true' fontname='Segoe UI Semibold' fontsize='9'>&lt;{escape(self.ref(self.lod[0]))}&gt;</run>\n"
                         "              </formatted-text>\n            </customized-label>\n")
        style_rules = []
        if self.label or self.ban:
            style_rules.append("                <format attr='mark-labels-show' value='true' />")
        if self.label and not self.ban:
            style_rules.append(f"                <format attr='font-size' value='{max(7, self.font - 1)}' />")
        if self.ban:
            style_rules.append("                <format attr='text-align' value='center' />")
            style_rules.append("                <format attr='vertical-align' value='center' />")
        if self.mark_color:
            style_rules.append(f"                <format attr='mark-color' value='{self.mark_color}' />")
        pane_style = ""
        if style_rules:
            pane_style = ("            <style>\n              <style-rule element='mark'>\n" + "\n".join(style_rules) +
                          "\n              </style-rule>\n            </style>\n")
        rmeas = [self.inst(r)[3] == "quantitative" and not r.startswith("q:") for r in self.rows]
        sep = " + " if rmeas and all(rmeas) else " / "
        rows = sep.join(self.ref(r) for r in self.rows) if len(self.rows) > 1 else (self.ref(self.rows[0]) if self.rows else "")
        cols = ""
        if self.cols:
            meas = [self.inst(c)[3] == "quantitative" and not c.startswith("q:") for c in self.cols]
            if len(self.cols) > 1 and all(meas):
                cols = "(" + " + ".join(self.ref(c) for c in self.cols) + ")"
            else:
                cols = " / ".join(self.ref(c) for c in self.cols)
        if len(self.rows) > 1 and sep == " + ":
            rows = "(" + rows + ")"
        rows_xml = f"        <rows>{escape(rows)}</rows>\n" if rows else "        <rows />\n"
        cols_xml = f"        <cols>{escape(cols)}</cols>\n" if cols else "        <cols />\n"
        return (f"    <worksheet name={A(self.name)}>\n{title}"
                "      <table>\n        <view>\n          <datasources>\n"
                + ("            <datasource name='Parameters' />\n" if self.uses_param() else "") +
                f"            <datasource caption={A(ds.caption)} name={A(ds.name)} />\n"
                "          </datasources>\n"
                + ("          <mapsources>\n            <mapsource name='Tableau' />\n          </mapsources>\n" if self.is_map else "")
                + ("          <datasource-dependencies datasource='Parameters'>\n"
                   + "\n".join("            " + ln for ln in PARAM_COL.split("\n")) + "\n          </datasource-dependencies>\n"
                   if self.uses_param() else "") +
                f"          <datasource-dependencies datasource={A(ds.name)}>\n" + "\n".join(deps_cols + deps_inst) + "\n"
                "          </datasource-dependencies>\n"
                + filt + sort + slices +
                "          <aggregation value='true' />\n        </view>\n" + self.table_style() +
                "        <panes>\n          <pane selection-relaxation-option='selection-relaxation-allow'>\n"
                "            <view>\n              <breakdown value='auto' />\n            </view>\n"
                f"            <mark class={A(self.mark)} />\n" + enc_xml + label_xml + pane_style +
                "          </pane>\n        </panes>\n" + rows_xml + cols_xml +
                "      </table>\n"
                f"      <simple-id uuid={A(uid('ws', self.name))} />\n    </worksheet>")



# ============================================================ sheet catalogue
DASH_ORDER = [PG.PAGE_NAMES[p[0]] for p in PG.PAGES]
DASH_KEY = {PG.PAGE_NAMES[p[0]]: p[0] for p in PG.PAGES}
NO_FILTER_DASH = {"Overview"}
SITE_COLOURS = {"Royal Infirmary": NHS_BLUE, "Ellerby General": NHS_LIGHT_BLUE, "Thornsett Hub": NHS_AQUA_GREEN, "Hebley CDC": NHS_DARK_BLUE}
TREND_COLOURS = {"Better": NHS_GREEN, "Worse": NHS_RED, "No comparison": NHS_MID_GREY}
FIXED_COLOURS = {
    "Series": {"Within 18 weeks": NHS_BLUE, "Trajectory (65% Mar-26, 70% Mar-27)": NHS_DARK_GREY, "28-day FDS": NHS_BLUE,
               "31-day": NHS_LIGHT_BLUE, "62-day": NHS_DARK_BLUE, "62-day trajectory": NHS_DARK_GREY,
               "No extra sessions": NHS_DARK_GREY, f"{PG.SCEN_TAB} extra sessions a week": NHS_BLUE},
    "Status": {"On target": NHS_GREEN, "Close": NHS_ORANGE, "Off target": NHS_RED},
    "Latest Flag": {"Latest month": NHS_BLUE, "Earlier months": GREY_BAR},
    "Site": SITE_COLOURS,
    "Wait Colour Group": {"Within 18 weeks": NHS_BLUE, "18 to 51 weeks": GREY_BAR, "52+ weeks": NHS_RED},
    "Flow": {"Clock starts": NHS_BLUE, "Clock stops": NHS_LIGHT_BLUE},
    "Function Highlight": {"Lowest": NHS_BLUE, "Other functions": GREY_BAR},
    "Reason Highlight": {"Largest": NHS_BLUE, "Other reasons": GREY_BAR},
    "Procedure Highlight": {"Largest gap": NHS_BLUE, "Other procedures": GREY_BAR},
    "Specialty Highlight": {"Highest": NHS_BLUE, "Other specialties": GREY_BAR},
    "Appointment Type": {"First": NHS_BLUE, "Follow-up": NHS_LIGHT_BLUE},
    "IMD Highlight": {"Most deprived": NHS_BLUE, "Other quintiles": GREY_BAR},
    "FU Highlight": {"Highest": NHS_BLUE, "Other functions": GREY_BAR},
    "Test Highlight": {"Worst": NHS_BLUE, "Other tests": GREY_BAR},
    "Tumour Highlight": {"Lowest": NHS_BLUE, "Other tumour groups": GREY_BAR},
    "Scenario Type": {"No extra sessions": NHS_DARK_GREY, "Shown scenario": NHS_BLUE, "Other": GREY_BAR},
}
for _c in TREND_CAPS:
    FIXED_COLOURS[_c] = TREND_COLOURS
SKY_SEQUENTIAL = set()

# Tableau-specific card subtitles where the chart differs from the Power BI one
TAB_SUBTITLE = PG.TAB_SUBTITLE  # defined in pages.py (also drawn by design.py)


def build_sheets(D):
    S = []

    def add(dash_key, card, name, ds, **k):
        sh = Sheet(name, D[ds], **k)
        sh.dash = PG.PAGE_NAMES[dash_key]
        sh.card = card
        sh.filters = []
        sh.kind = "chart"
        S.append(sh)
        return sh

    def ban(dash_key, tile, name, ds, base, lm=None):
        lm = lm or f"{base} (LM)"
        sh = add(dash_key, tile, name, ds, text=lm, lod=[f"{base} Delta Label"], color=f"{base} Trend", mark="Text", ban=True)
        sh.kind = "ban"
        return sh

    M = "q:Month"
    SC = PG.SCEN_TAB
    # ---- Overview (trust-wide latest month, no quick filters)
    o = "overview"
    ban(o, "ov_18w", "OV RTT 18 Weeks", "tb_rtt", "RTT 18w")
    ban(o, "ov_list", "OV Waiting List", "tb_rtt", "RTT List")
    ban(o, "ov_52", "OV 52 Weeks", "tb_rtt", "RTT 52w")
    ban(o, "ov_dm01", "OV Diagnostics", "tb_diagnostics", "DM01 6w")
    ban(o, "ov_fds", "OV Cancer FDS", "tb_cancer", "FDS")
    ban(o, "ov_62", "OV Cancer 62-Day", "tb_cancer", "CWT62")
    add(o, "ov_trend", "OV 18-Week Trend", "tb_rtt_trend", rows=["Performance %"], cols=[M], mark="Line", color="d:Series", legend=True,
        legend_w=0.30)
    add(o, "ov_score", "OV Scorecard", "tb_scorecard", rows=["d:KPI", "d:Actual", "d:Target"], mark="Text", text="d:Status",
        color="d:Status", sort=("ASC", "sum:KPI Order", "d:KPI"), legend=False)
    add(o, "ov_list", "OV Waiting List Trend", "tb_rtt", rows=["Waiting List (total)"], cols=[M], mark="Bar", color="Latest Flag", legend=False)
    add(o, "ov_cancer", "OV Cancer Trend", "tb_cancer_trend", rows=["Performance %"], cols=[M], mark="Line", color="d:Series", legend=True,
        legend_w=0.30, member_filter=[("d:Series", ["28-day FDS", "62-day", "62-day trajectory"])])
    # ---- Waiting list & RTT
    r_ = "rtt"
    ban(r_, "rt_list", "RT Waiting List", "tb_rtt", "RTT List")
    ban(r_, "rt_18w", "RT 18 Weeks", "tb_rtt", "RTT 18w")
    ban(r_, "rt_med", "RT Median Wait", "tb_rtt", "RTT Median")
    ban(r_, "rt_p92", "RT 92nd Percentile", "tb_rtt", "RTT P92")
    ban(r_, "rt_52", "RT 52 Weeks", "tb_rtt", "RTT 52w")
    ban(r_, "rt_65", "RT 65 Weeks", "tb_rtt", "RTT 65w")
    add(r_, "rt_dist", "RT By Weeks Waited", "tb_rtt", rows=["Pathways (latest)"], cols=["d:Wait Group"], mark="Bar",
        color="d:Wait Colour Group", sort=("ASC", "sum:Wait Group Order", "d:Wait Group"), label=True, legend=False,
        member_filter=[("d:Record", ["Waiting list"])])
    add(r_, "rt_flow", "RT Clock Flows", "tb_rtt", rows=["Flow Total"], cols=[M], mark="Line", color="d:Flow", legend=True, legend_w=0.30,
        member_filter=[("d:Record", ["Clock flow"])])
    add(r_, "rt_func", "RT By Function", "tb_rtt", rows=["d:Treatment Function"], cols=["RTT 18w % (latest)"], mark="Bar",
        color="d:Function Highlight", sort=("ASC", "RTT 18w % (latest)", "d:Treatment Function"), label=True, legend=False)
    add(r_, "rt_long", "RT Long Waiters", "tb_rtt", rows=["Long Waiters 52+"], cols=[M], mark="Bar", color="Latest Flag", legend=False)
    # ---- Theatres & day case
    t_ = "theatres"
    ban(t_, "th_util", "TH Utilisation", "tb_theatre", "Util")
    ban(t_, "th_cases", "TH Cases per List", "tb_theatre", "Cases List")
    ban(t_, "th_dc", "TH Day Case", "tb_theatre", "Day Case")
    ban(t_, "th_canc", "TH Cancellations", "tb_theatre", "Canc Rate")
    ban(t_, "th_late", "TH Late Starts", "tb_theatre", "Late Start")
    ban(t_, "th_spells", "TH Elective Spells", "tb_theatre", "Spells")
    add(t_, "th_trend", "TH Utilisation Trend", "tb_theatre", rows=["Capped Utilisation %"], cols=[M], mark="Line", color="d:Site",
        legend=True, legend_w=0.30, member_filter=[("d:Record", ["Theatre list"])])
    add(t_, "th_canc", "TH Cancellation Reasons", "tb_theatre", rows=["d:Reason"], cols=["Cancellation Share"], mark="Bar",
        color="d:Reason Highlight", sort=("DESC", "Cancellation Share", "d:Reason"), label=True, legend=False,
        member_filter=[("d:Record", ["Cancellation"])])
    add(t_, "th_dc", "TH Day Case By Procedure", "tb_theatre", rows=["d:Procedure"], cols=["Day Case Rate (BADS)"], mark="Bar",
        color="d:Procedure Highlight", sort=("ASC", "Day Case Rate (BADS)", "d:Procedure"), label=True, legend=False,
        member_filter=[("d:Record", ["Elective activity"]), ("d:BADS", ["BADS basket"])])
    add(t_, "th_spec", "TH Cases By Specialty", "tb_theatre", rows=["d:Treatment Function"], cols=["Cases per List"], mark="Bar",
        color="d:Specialty Highlight", sort=("DESC", "Cases per List", "d:Treatment Function"), label=True, legend=False,
        member_filter=[("d:Record", ["Theatre list"])])
    # ---- Outpatients
    p_ = "outpatients"
    ban(p_, "op_first", "OP First Appointments", "tb_outpatients", "First")
    ban(p_, "op_fu", "OP Follow-up Ratio", "tb_outpatients", "FU Ratio")
    ban(p_, "op_dna", "OP DNA", "tb_outpatients", "DNA")
    ban(p_, "op_pifu", "OP PIFU", "tb_outpatients", "PIFU")
    ban(p_, "op_virt", "OP Virtual", "tb_outpatients", "Virtual")
    ban(p_, "op_dnaq1", "OP DNA Most Deprived", "tb_outpatients", "DNA Q1")
    add(p_, "op_trend", "OP Attendance Trend", "tb_outpatients", rows=["Attended (total)"], cols=[M], mark="Line",
        color="d:Appointment Type", legend=True, legend_w=0.30)
    add(p_, "op_imd", "OP DNA By Deprivation", "tb_outpatients", rows=["DNA Rate"], cols=["d:IMD Quintile"], mark="Bar",
        color="d:IMD Highlight", label=True, legend=False)
    add(p_, "op_fu", "OP Follow-up By Function", "tb_outpatients", rows=["d:Treatment Function"], cols=["Follow-up Ratio"], mark="Bar",
        color="d:FU Highlight", sort=("DESC", "Follow-up Ratio", "d:Treatment Function"), label=True, legend=False)
    add(p_, "op_pifu", "OP PIFU Trend", "tb_outpatients", rows=["PIFU Rate"], cols=[M], mark="Line", mark_color=NHS_BLUE)
    # ---- Diagnostics & cancer
    g_ = "diagnostics"
    ban(g_, "dg_6w", "DG 6 Weeks", "tb_diagnostics", "DM01 6w")
    ban(g_, "dg_list", "DG Waiting List", "tb_diagnostics", "DM01 List")
    ban(g_, "dg_cdc", "DG CDC Tests", "tb_diagnostics", "CDC Tests")
    ban(g_, "ca_fds", "CA FDS", "tb_cancer", "FDS")
    ban(g_, "ca_31", "CA 31-Day", "tb_cancer", "CWT31")
    ban(g_, "ca_62", "CA 62-Day", "tb_cancer", "CWT62")
    add(g_, "dg_trend", "DG 6 Weeks Trend", "tb_diagnostics", rows=["DM01 6+ %"], cols=[M], mark="Line", mark_color=NHS_BLUE)
    add(g_, "ca_trend", "CA Standards Trend", "tb_cancer_trend", rows=["Performance %"], cols=[M], mark="Line", color="d:Series",
        legend=True, legend_w=0.30, member_filter=[("d:Series", ["28-day FDS", "31-day", "62-day"])])
    add(g_, "dg_test", "DG By Test", "tb_diagnostics", rows=["d:Test"], cols=["DM01 6+ % (latest)"], mark="Bar", color="d:Test Highlight",
        sort=("DESC", "DM01 6+ % (latest)", "d:Test"), label=True, legend=False)
    add(g_, "ca_tumour", "CA By Tumour Group", "tb_cancer", rows=["d:Tumour Group"], cols=["62-Day %"], mark="Bar",
        color="d:Tumour Highlight", sort=("ASC", "62-Day %", "d:Tumour Group"), label=True, legend=False)
    # ---- Scenarios & equity
    w = "scenarios"
    ban(w, "wi_18w", "WI 18 Weeks Scenario", "tb_whatif", "WI 18w", lm=f"WI 18w ({SC} sessions)")
    ban(w, "wi_52", "WI 52 Weeks Scenario", "tb_whatif", "WI 52w", lm=f"WI 52w ({SC} sessions)")
    ban(w, "wi_list", "WI Waiting List Scenario", "tb_whatif", "WI List", lm=f"WI List ({SC} sessions)")
    ban(w, "eq_gap", "EQ Deprivation Gap", "tb_equity", "EQ Gap")
    ban(w, "eq_52", "EQ Long Waits Most Deprived", "tb_equity", "EQ Q1 52w")
    ban(w, "eq_age", "EQ Aged 80 Plus", "tb_equity", "EQ 80+")
    add(w, "wi_curve", "WI Sessions Curve", "tb_whatif", rows=["18 Weeks at Mar-27"], cols=["d:Extra Sessions"], mark="Bar",
        color="d:Scenario Type", label=True, legend=False)
    add(w, "wi_path", "WI 18-Week Path", "tb_whatif_path", rows=["Performance %"], cols=[M], mark="Line", color="d:Series", legend=True,
        legend_w=0.34)
    add(w, "wi_table", "WI Scenario Table", "tb_whatif_long", rows=["d:Extra Sessions"], cols=["d:Metric"], mark="Text",
        text="d:Value Label", color="d:Scenario Type", sort=("ASC", "sum:Metric Order", "d:Metric"), legend=False)
    add(w, "eq_imd", "EQ By Deprivation", "tb_equity", rows=["EQ 18w % (latest)"], cols=["d:IMD Quintile"], mark="Bar",
        color="d:IMD Highlight", label=True, legend=False)
    return S


# ============================================================ interactivity (quick filters, filter actions)
SNAPSHOT_TABLES = {"tb_whatif", "tb_whatif_long", "tb_whatif_path", "tb_scorecard"}
DRILL_PATHS = {}
MONTH_RANGE = ("2024-04-01", "2026-10-01")
QUICK_FILTERS = [("Month", "q:Month", "range"), ("Site", "d:Site", "list"), ("Treatment Function", "d:Treatment Function", "list"),
                 ("Test", "d:Test", "list"), ("IMD Quintile", "d:IMD Quintile", "list")]
FILTER_ACTIONS = [
    ("Waiting List & RTT", "RT By Function", "Treatment Function"),
    ("Theatres & Day Case", "TH Utilisation Trend", "Site"),
    ("Theatres & Day Case", "TH Cases By Specialty", "Treatment Function"),
    ("Outpatients", "OP Follow-up By Function", "Treatment Function"),
    ("Outpatients", "OP DNA By Deprivation", "IMD Quintile"),
    ("Diagnostics & Cancer", "DG By Test", "Test"),
    ("Scenarios & Equity", "EQ By Deprivation", "IMD Quintile"),
]


def _has(sh, field):
    if sh.ds.table in SNAPSHOT_TABLES:
        return False
    if field == "Month":
        return sh.ds.table in MONTH_TABLES
    return field in sh.ds.types


def plan_quick_filters(sheets):
    """One primary data source per dashboard carries every quick filter, so the filter strip behaves consistently:
    the source that supports the most filter fields (then covers the most sheets / charts) wins. Sheets on other data
    sources are left unaffected by the quick filters (no blending) but still respond to the click-to-filter actions."""
    plan, group = {}, [100]
    for d in DASH_ORDER:
        ds_sheets = [s for s in sheets if s.dash == d]
        plan[d] = []
        if d in NO_FILTER_DASH:
            continue
        by = {}
        for sh in ds_sheets:
            if sh.ds.table not in SNAPSHOT_TABLES:
                by.setdefault(sh.ds.table, []).append(sh)
        if not by:
            continue
        best = max(by.values(), key=lambda L: (min(sum(_has(L[0], lab) for lab, _, _ in QUICK_FILTERS), 1), len(L),
                                               sum(_has(L[0], lab) for lab, _, _ in QUICK_FILTERS),
                                               sum(x.kind == "chart" for x in L)))
        for label, item, kind in QUICK_FILTERS:
            if not _has(best[0], label):
                continue
            group[0] += 1
            for sh in best:
                f = {"item": item, "kind": kind, "group": group[0]}
                if kind == "range":
                    f["min"], f["max"] = MONTH_RANGE
                sh.filters.append(f)
            host = next((x for x in best if x.kind == "chart"), best[0])
            skipped = [x.name for x in ds_sheets if x not in best]
            plan[d].append({"label": label, "item": item, "kind": kind, "host": host, "ref": host.ref(item), "sheets": best,
                            "skipped": skipped, "ds": host.ds})
    return plan


def actions_xml(sheets):
    """Dashboard filter actions written the way Tableau writes 'Selected fields' actions: a <link> whose expression maps
    the target field to the source field (tsl:<target>?[ds].[Field]~s0=<[srcds].[Field]~na>) + tsc:tsl-filter.
    One action per target data source; sheets that lack the field (or are top-N snapshots) are excluded."""
    from urllib.parse import quote
    out, report = [], []
    n = 0
    for d, src_name, field in FILTER_ACTIONS:
        on = [s for s in sheets if s.dash == d]
        src = next(s for s in on if s.name == src_name)
        targets = {}
        for sh in on:
            if sh is not src and _has(sh, field):
                targets.setdefault(sh.ds.name, []).append(sh)
        for dsn, tl in targets.items():
            n += 1
            name = f"[Action{n}_{uuid.uuid5(NS, d + src_name + field + dsn).hex.upper()}]"
            cap = f"Filter {d} by {field} (select on {src_name}) -> {tl[0].ds.caption}"
            excl = ",".join(s.name for s in on if s not in tl)
            expr = (f"tsl:{quote(d, safe='')}?{quote('[' + dsn + '].[' + field + ']', safe='.')}"
                    f"~s0=<[{src.ds.name}].[{field}]~na>")
            out.append(f"    <action caption={A(cap)} name={A(name)}>\n"
                       "      <activation auto-clear='true' type='on-select' />\n"
                       f"      <source dashboard={A(d)} type='sheet' worksheet={A(src_name)} />\n"
                       f"      <link caption={A(cap)} delimiter=',' escape='\\' expression={A(expr)} include-null='true' multi-select='true' url-escape='true' />\n"
                       "      <command command='tsc:tsl-filter'>\n"
                       f"        <param name='exclude' value={A(excl)} />\n"
                       f"        <param name='target' value={A(d)} />\n"
                       "      </command>\n    </action>")
            report.append((d, src_name, field, [s.name for s in tl]))
    return ("  <actions>\n" + "\n".join(out) + "\n  </actions>\n") if out else "", report


def drill_xml(table):
    paths = DRILL_PATHS.get(table)
    if not paths:
        return ""
    body = "".join(f"        <drill-path name={A(nm)}>\n" + "".join(f"          <field>[{f}]</field>\n" for f in flds)
                   + "        </drill-path>\n" for nm, flds in paths)
    return "      <drill-paths>\n" + body + "      </drill-paths>"



PARAM_COL = ""
PARAMS = ""
with open(os.path.join(TDATA, "tb_rtt.csv"), newline="", encoding="utf-8") as _fh:
    _m = sorted({r["Month"] for r in csv.DictReader(_fh)})
MONTH_RANGE = (_m[0], _m[-1])

# ============================================================ dashboards
def zone_style(margin=4, border=False, bg=CARD_BG, padding=None):
    b = (f"            <format attr='border-color' value='{BORDER}' />\n            <format attr='border-style' value='solid' />\n"
         "            <format attr='border-width' value='1' />\n"
         "") if border else \
        "            <format attr='border-style' value='none' />\n            <format attr='border-width' value='0' />\n"
    pad = f"            <format attr='padding' value='{padding}' />\n" if padding is not None else ""
    bgx = f"            <format attr='background-color' value='{bg}' />\n" if bg else ""
    return ("          <zone-style>\n" + b + f"            <format attr='margin' value='{margin}' />\n" + pad + bgx + "          </zone-style>\n")


def text_zone(zid, x, y, w, h, runs, bg=None, card=False):
    rs = "\n".join(f"              <run{''.join(f' {k}={A(v)}' for k, v in attrs.items())}>{escape(t)}</run>" for t, attrs in runs)
    style = zone_style(6, border=card, bg=(CARD_BG if card else bg), padding=(10 if card else None))
    return (f"          <zone h='{h}' id='{zid}' type-v2='text' w='{w}' x='{x}' y='{y}'>\n"
            f"            <formatted-text>\n{rs}\n            </formatted-text>\n" + style.replace("          <zone-style>", "            <zone-style>", 1) +
            "          </zone>\n")


def sheet_zone(zid, name, x, y, w, h, show_title=True, margin=6, padding=6, border=True):
    return (f"          <zone h='{h}' id='{zid}' name={A(name)} show-title={A('true' if show_title else 'false')} w='{w}' x='{x}' y='{y}'>\n"
            + zone_style(margin, border=border, padding=padding) + "          </zone>\n")


def legend_zone(zid, sheet, param, x, y, w, h):
    """Colour legend for a worksheet (Tableau 2024.2-era zone: type-v2='color' + param)."""
    return (f"          <zone h='{h}' id='{zid}' name={A(sheet)} param={A(param)} type-v2='color' w='{w}' x='{x}' y='{y}'>\n"
            + zone_style(6, border=True, padding=4) + "          </zone>\n")


def filter_zone(zid, f, x, y, w, h):
    mode = "" if f["kind"] == "range" else " mode='checkdropdown'"
    return (f"          <zone h='{h}' id='{zid}'{mode} name={A(f['host'].name)} param={A(f['ref'])} show-title='true' type-v2='filter' w='{w}' x='{x}' y='{y}'>\n"
            + zone_style(6, border=True, padding=4) + "          </zone>\n")


def dashboard_deps(filters, with_param=False):
    by = {}
    for f in filters:
        ds = f["ds"]
        e = by.setdefault(ds.name, (ds, []))
        e[1].append(f)
    if not by and not with_param:
        return ""
    x = ("      <datasources>\n" + ("        <datasource name='Parameters' />\n" if with_param else "")
         + "".join(f"        <datasource caption={A(ds.caption)} name={A(n)} />\n" for n, (ds, _) in by.items()) + "      </datasources>\n")
    if with_param:
        x += ("      <datasource-dependencies datasource='Parameters'>\n" + "\n".join("        " + ln for ln in PARAM_COL.split("\n"))
              + "\n      </datasource-dependencies>\n")
    for n, (ds, fl) in by.items():
        x += f"      <datasource-dependencies datasource={A(n)}>\n"
        done = set()
        for f in fl:
            sh = f["host"]
            iname, internal, deriv, typ = sh.inst(f["item"])
            if internal not in done:
                done.add(internal)
                calc = next((c for c in ds.calcs if c["id"] == internal), None)
                if calc:
                    for r in re.findall(r"\[([^\]]+)\]", calc["formula_xml"]):
                        if r in ds.types and r not in done:
                            done.add(r)
                            x += ds.column_xml(r, "        ") + "\n"
                    x += ds.calc_xml(calc, "        ") + "\n"
                else:
                    x += ds.column_xml(internal, "        ") + "\n"
            x += f"        <column-instance column={A('[' + internal + ']')} derivation={A(deriv)} name={A(iname)} pivot='key' type={A(typ)} />\n"
        x += "      </datasource-dependencies>\n"
    return x


# ============================================================ dashboards (absolute layout on a 1600 x 1000 canvas)
def ux(x):
    return int(round(x * 100000 / DW))


def uy(y):
    return int(round(y * 100000 / DH))


def zbox(r):
    x0, y0, x1, y1 = r
    return f"h='{uy(y1) - uy(y0)}' w='{ux(x1) - ux(x0)}' x='{ux(x0)}' y='{uy(y0)}'"


def plain_style(margin=0, bg=None, padding=None):
    return zone_style(margin, border=False, bg=bg, padding=padding)


def image_zone(zid, path):
    return (f"          <zone h='100000' id='{zid}' is-scaled='1' param={A(path)} type-v2='bitmap' w='100000' x='0' y='0'>\n"
            + plain_style() + "          </zone>\n")


def free_text(zid, r, runs):
    rs = "\n".join(f"              <run{''.join(f' {k}={A(v)}' for k, v in attrs.items())}>{escape(t)}</run>" for t, attrs in runs)
    return (f"          <zone {zbox(r)} id='{zid}' type-v2='text'>\n            <formatted-text>\n{rs}\n            </formatted-text>\n"
            + plain_style(0, padding=4).replace("          <zone-style>", "            <zone-style>", 1) + "          </zone>\n")


def nav_label(zid, r, caption):
    """Rail caption for a page that is not the open one. Plain text zone: Tableau 2024.2-era workbooks (version 18.1) do not
    declare the <button> navigation object (Tableau rejects it with error D2E8DA72), so page navigation is by the dashboard tabs."""
    return free_text(zid, r, [(caption, {"fontcolor": "#ffffff", "fontname": "Segoe UI", "fontsize": "9"})])


def dashboard_xml(dname, sheets, filters=(), packaged=True):
    key = DASH_KEY[dname]
    L = PG.LAYOUT["tab"]
    zid = [2]

    def nid():
        zid[0] += 1
        return zid[0]

    Z = []
    img = f"Image/tab_{key}.png" if packaged else f"{WIN_ROOT}/images/tab_{key}.png"
    Z.append(image_zone(nid(), img))
    # navigation rail: captions under the icons drawn in the background
    for i, (pk, lab, ic, _, _) in enumerate(PG.PAGES):
        x0, y0, x1, y1 = PG.nav_rects("tab")[i]
        r = (10, y0 + 52, L["rail"] - 10, y0 + 78)
        if pk == key:
            Z.append(free_text(nid(), r, [(lab, {"bold": "true", "fontcolor": "#ffffff", "fontname": "Segoe UI Semibold", "fontsize": "9"})]))
        else:
            Z.append(nav_label(nid(), r, lab))
    # banner: data currency (top right)
    by0 = L["banner"][0]
    Z.append(free_text(nid(), (L["x1"] - 330, by0 + 8, L["x1"] - 14, by0 + 30),
                       [(f"Data to 31 Oct 2026  \u00b7  latest month {_F['latest_month']}", {"fontcolor": "#ffffff", "fontsize": "9"})]))
    # quick filters in the filter strip
    fx0, fy0, fx1, fy1 = PG.filter_rect("tab")
    x = fx0 + 104
    for f in filters:
        w = 290 if f["kind"] == "range" else 190
        Z.append(f"          <zone {zbox((x, fy0 + 1, x + w, fy1 - 1))} id='{nid()}'{'' if f['kind'] == 'range' else ' mode=' + A('checkdropdown')} "
                 f"name={A(f['host'].name)} param={A(f['ref'])} show-title='true' type-v2='filter'>\n" + plain_style(0, padding=1) + "          </zone>\n")
        x += w + 8
    # KPI tiles
    tiles = {t[0]: r for t, r in zip(PG.TILES[key], PG.tile_rects("tab"))}
    for s in sheets:
        if s.kind == "ban":
            x0, y0, x1, y1 = tiles[s.card]
            Z.append(f"          <zone {zbox((x0 + 6, y0 + 54, x1 - 6, y1 - 22))} id='{nid()}' name={A(s.name)} show-title='false'>\n"
                     + plain_style(0, padding=0) + "          </zone>\n")
    # cards
    cards = {c[0]: c for c in PG.CARDS[key]}
    for s in sheets:
        if s.kind != "chart":
            continue
        pos = cards[s.card][3]
        x0, y0, x1, y1 = PG.card_body("tab", pos, pad=10)
        lf = s.legend_field()
        if lf:
            fld = s.inst(s.color)[1]
            mem = _members(s.ds, fld) if fld in s.ds.types else list(FIXED_COLOURS.get(s.color, {}) or ["x" * 18] * 3)
            lw = int((x1 - x0) * (s.legend_w or 0.22))
            lh = min(y1 - y0, len(mem) * 22 + 30)
            Z.append(f"          <zone {zbox((x0, y0, x1 - lw, y1))} id='{nid()}' name={A(s.name)} show-title='false'>\n"
                     + plain_style(0, padding=0) + "          </zone>\n")
            Z.append(f"          <zone {zbox((x1 - lw, y0, x1, y0 + lh))} id='{nid()}' name={A(s.name)} param={A(lf)} type-v2='color'>\n"
                     + plain_style(0, padding=2) + "          </zone>\n")
        else:
            Z.append(f"          <zone {zbox((x0, y0, x1, y1))} id='{nid()}' name={A(s.name)} show-title='false'>\n"
                     + plain_style(0, padding=0) + "          </zone>\n")
    story = next(c for c in PG.CARDS[key] if c[0].endswith("_story"))
    sx0, sy0, sx1, sy1 = PG.card_rect("tab", story[3])
    runs = []
    for i, (hdr, body) in enumerate(PG.STORY[key]):
        if i:
            runs.append(("Æ", {}))
        runs += [(hdr.upper(), {"bold": "true", "fontcolor": NHS_BLUE.lower(), "fontname": "Segoe UI Semibold", "fontsize": "9"}), ("Æ", {}),
                 (body, {"fontcolor": TEXT.lower(), "fontsize": "10"}), ("Æ", {})]
    Z.append(free_text(nid(), (sx0 + 18, sy0 + 40, sx1 - 12, sy1 - 10), runs[:-1]))
    inner = "".join(Z)
    inner = inner.replace(">Æ</run>", ">Æ&#10;</run>")
    return (f"    <dashboard name={A(dname)}>\n      <style>\n        <style-rule element='table'>\n"
            f"          <format attr='background-color' value='{PAGE_BG.lower()}' />\n        </style-rule>\n      </style>\n"
            f"      <size maxheight='{DH}' maxwidth='{DW}' minheight='{DH}' minwidth='{DW}' sizing-mode='fixed' />\n"
            + dashboard_deps(filters) +
            "      <zones>\n"
            f"        <zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>\n{inner}"
            + zone_style(0, bg=PAGE_BG.lower()) +
            "        </zone>\n      </zones>\n"
            f"      <simple-id uuid={A(uid('dash', dname))} />\n    </dashboard>")


CARDS = ("      <cards>\n        <edge name='left'>\n          <strip size='160'>\n            <card type='pages' />\n"
         "            <card type='filters' />\n            <card type='marks' />\n          </strip>\n        </edge>\n"
         "        <edge name='top'>\n          <strip size='2147483647'>\n            <card type='columns' />\n          </strip>\n"
         "          <strip size='2147483647'>\n            <card type='rows' />\n          </strip>\n"
         "          <strip size='31'>\n            <card type='title' />\n          </strip>\n        </edge>\n      </cards>\n")

def _palette_xml(name, typ, colours, indent="    "):
    cs = "\n".join(f"{indent}  <color>{c}</color>" for c in colours)
    return f"{indent}<color-palette name={A(name)} type={A(typ)}>\n{cs}\n{indent}</color-palette>\n"


TAB_CAT = list(CATEGORICAL)
CAT_PALETTE = "NHS Categorical"
PREFS = ("  <preferences>\n"
         + _palette_xml(CAT_PALETTE, "regular", TAB_CAT)
         + _palette_xml("NHS Blue Sequential", "ordered-sequential", SEQ_BLUE)
         + _palette_xml("NHS Highlight vs Grey", "regular", [NHS_BLUE, GREY_BAR, NHS_DARK_BLUE])
         + _palette_xml("NHS RAG", "regular", [NHS_GREEN, NHS_ORANGE, NHS_RED])
         + "  </preferences>\n")

STYLE = f"""  <style>
    <style-rule element='all'>
      <format attr='font-family' value='Segoe UI' />
      <format attr='color' value='{TEXT}' />
    </style-rule>
    <style-rule element='worksheet'>
      <format attr='font-family' value='Segoe UI' />
      <format attr='color' value='{TEXT}' />
    </style-rule>
    <style-rule element='header'>
      <format attr='color' value='{NHS_DARK_GREY}' />
    </style-rule>
    <style-rule element='axis'>
      <format attr='color' value='{NHS_DARK_GREY}' />
    </style-rule>
    <style-rule element='gridline'>
      <format attr='stroke-color' value='{BORDER}' />
    </style-rule>
    <style-rule element='title'>
      <format attr='color' value='{NHS_DARK_BLUE}' />
    </style-rule>
    <style-rule element='dash-title'>
      <format attr='font-family' value='Segoe UI Semibold' />
      <format attr='color' value='{NHS_DARK_BLUE}' />
    </style-rule>
  </style>
"""

PARAMS = """    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <aliases enabled='yes' />
      <column caption='What-if threshold (% of live v2.0)' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='100'>
        <calculation class='tableau' formula='100' />
        <range granularity='5' max='200' min='50' />
      </column>
    </datasource>"""
PARAM_COL = ("<column caption='What-if threshold (% of live v2.0)' datatype='integer' name='[Parameter 1]' "
             "param-domain-type='range' role='measure' type='quantitative' value='100'>\n"
             "  <calculation class='tableau' formula='100' />\n  <range granularity='5' max='200' min='50' />\n</column>")




def _members(ds, col):
    with open(os.path.join(TDATA, ds.table + ".csv"), newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        return sorted({r[col] for r in rd if r[col] != ""})


def cat_map(sh):
    """member -> colour for a categorical Color-shelf field (fixed semantic maps first, else TAB_CAT in sorted order)."""
    inst, internal, deriv, typ = sh.inst(sh.color)
    cap = sh.color.split(":", 1)[1] if sh.color.startswith(("d:", "q:")) else sh.color
    m = FIXED_COLOURS.get(cap)
    if not m:
        m = {v: TAB_CAT[i % len(TAB_CAT)] for i, v in enumerate(_members(sh.ds, internal))}
    return m


def palette_encoding(field, m, indent="          "):
    """Exactly how Tableau writes a custom discrete palette: field = column-instance, type='palette', lower-case hex,
    bucket = quoted member (&quot;Camera&quot;); palette= names the workbook's custom palette for any unmapped member."""
    b = "\n".join(f"{indent}  <map to='{col.lower()}'>\n{indent}    <bucket>&quot;{escape(v)}&quot;</bucket>\n{indent}  </map>"
                  for v, col in m.items())
    return f"{indent}<encoding attr='color' field={A(field)} palette={A(CAT_PALETTE)} type='palette'>\n{b}\n{indent}</encoding>"


def colour_maps(D, sheets):
    """Colour encodings stored on each data source (<style><style-rule element='mark'><encoding attr='color' .../>):
    categorical fields get explicit member->colour maps in the Plum & Sky order, measures get a custom sequential ramp."""
    enc = {}
    for sh in sheets:
        if not sh.color:
            continue
        inst, internal, deriv, typ = sh.inst(sh.color)
        key = (sh.ds.table, inst)
        if key in enc:
            continue
        cap = sh.color.split(":", 1)[1] if sh.color.startswith(("d:", "q:")) else sh.color
        if typ == "quantitative":
            ramp = SEQ_BLUE
            cs = "\n".join(f"              <color>{c}</color>" for c in ramp)
            enc[key] = (f"          <encoding attr='color' field={A(inst)} type='interpolated'>\n"
                        f"            <color-palette custom='true' name='' type='ordered-sequential'>\n{cs}\n"
                        "            </color-palette>\n          </encoding>")
        else:
            enc[key] = palette_encoding(inst, cat_map(sh))
    out = {}
    for (t, _), x in enc.items():
        out.setdefault(t, []).append(x)
    return {t: "      <style>\n        <style-rule element='mark'>\n" + "\n".join(v) + "\n        </style-rule>\n      </style>"
            for t, v in out.items()}


def workbook_xml(directory):
    D = {t: DS(t) for t in CALCS}
    sheets = build_sheets(D)
    used = []
    for s in sheets:
        if s.ds.table not in used:
            used.append(s.ds.table)
    cmaps = colour_maps(D, sheets)
    qplan = plan_quick_filters(sheets)
    act_xml, act_report = actions_xml(sheets)
    # the Parameters data source is written only if a sheet actually uses a parameter (none since the what-if went fixed)
    ds_xml = [PARAMS] if any(s.uses_param() for s in sheets) else []
    for t in used:
        x = D[t].xml(directory)
        if drill_xml(t):
            x = x.replace("\n    </datasource>", "\n" + drill_xml(t) + "\n    </datasource>")
        if t in cmaps:
            x = x.replace("\n    </datasource>", "\n" + cmaps[t] + "\n    </datasource>")
        ds_xml.append(x)
    ws_xml = [s.xml() for s in sheets]
    by_dash = {d: [s for s in sheets if s.dash == d] for d in DASH_ORDER}
    db_xml = [dashboard_xml(d, by_dash[d], qplan[d], packaged=(directory == PKG_DIR)) for d in DASH_ORDER]
    win = []
    for d in DASH_ORDER:
        vps = "\n".join(f"        <viewpoint name={A(s.name)}>\n          <zoom type='entire-view' />\n        </viewpoint>" for s in by_dash[d])
        win.append(f"    <window class='dashboard'{' maximized=' + A('true') if d == DASH_ORDER[0] else ''} name={A(d)}>\n"
                   f"      <viewpoints>\n{vps}\n      </viewpoints>\n      <active id='-1' />\n"
                   f"      <simple-id uuid={A(uid('win', d))} />\n    </window>")
    for s in sheets:
        win.append(f"    <window class='worksheet' hidden='true' name={A(s.name)}>\n{CARDS}"
                   "      <viewpoint>\n        <zoom type='entire-view' />\n      </viewpoint>\n"
                   f"      <simple-id uuid={A(uid('win', s.name))} />\n    </window>")
    xml = ("<?xml version='1.0' encoding='utf-8' ?>\n\n"
           "<!-- Calderbrook Teaching Hospitals NHS Trust elective recovery - SYNTHETIC DATA. Generated by scripts/bi/build_tableau.py -->\n"
           "<workbook original-version='18.1' source-build='2024.2.0 (20242.24.0613.0835)' source-platform='win' version='18.1' "
           "xmlns:user='http://www.tableausoftware.com/xml/user'>\n"
           "  <document-format-change-manifest>\n    <_.fcp.MarkAnimation.true...MarkAnimation />\n"
           "    <_.fcp.ObjectModelEncapsulateLegacy.true...ObjectModelEncapsulateLegacy />\n"
           "    <_.fcp.ObjectModelTableType.true...ObjectModelTableType />\n    <_.fcp.SchemaViewerObjectModel.true...SchemaViewerObjectModel />\n"
           "    <SheetIdentifierTracking />\n    <WindowsPersistSimpleIdentifiers />\n  </document-format-change-manifest>\n"
           + PREFS + STYLE +
           "  <datasources>\n" + "\n".join(ds_xml) + "\n  </datasources>\n"
           + ("  <mapsources>\n    <mapsource name='Tableau' />\n  </mapsources>\n" if any(sh.is_map for sh in sheets) else "")
           + act_xml +
           "  <worksheets>\n" + "\n".join(ws_xml) + "\n  </worksheets>\n"
           "  <dashboards>\n" + "\n".join(db_xml) + "\n  </dashboards>\n"
           "  <windows source-height='30'>\n" + "\n".join(win) + "\n  </windows>\n"
           "</workbook>\n")
    workbook_xml.report = (qplan, act_report)
    return xml, D, sheets, used


def main():
    out_dir = os.path.join(ROOT, "tableau")
    twb, D, sheets, used = workbook_xml(WIN_DIR)
    qplan, act_report = workbook_xml.report
    with open(os.path.join(out_dir, "interactivity_report.txt"), "w", encoding="utf-8") as fh:
        for d in DASH_ORDER:
            fh.write(f"## {d}\n")
            for f in qplan[d]:
                fh.write(f"  quick filter {f['label']:6s} on '{f['ds'].caption}': {', '.join(s.name for s in f['sheets'])}\n"
                         f"      not affected: {', '.join(f['skipped']) or '-'}\n")
            for dd, src, fld, tl in act_report:
                if dd == d:
                    fh.write(f"  action {src} -> {fld}: {', '.join(tl)}\n")
    with open(os.path.join(out_dir, STEM + ".twb"), "w", encoding="utf-8") as fh:
        fh.write(twb)
    twb_pkg, *_ = workbook_xml(PKG_DIR)
    twbx = os.path.join(out_dir, STEM + ".twbx")
    with zipfile.ZipFile(twbx, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(STEM + ".twb", twb_pkg)
        for t in used:
            z.write(os.path.join(TDATA, t + ".csv"), f"{PKG_DIR}/{t}.csv")
        for p in PG.PAGES:
            z.write(os.path.join(TIMG, f"tab_{p[0]}.png"), f"Image/tab_{p[0]}.png")
    print(f"images={len(PG.PAGES)} datasources={len(used)} worksheets={len(sheets)} dashboards={len(DASH_ORDER)} "
          f"calcs={sum(len(D[t].calcs) for t in used)} twbx={os.path.getsize(twbx)/1e6:.1f} MB")


if __name__ == "__main__":
    main()
