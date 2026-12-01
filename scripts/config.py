"""Shared configuration for the Calderbrook elective care & waiting-list recovery portfolio project (healthcare dashboard B).

SYNTHETIC DATA - Calderbrook Teaching Hospitals NHS Trust, its sites, Kirkmoor & Calder ICB and West Moors Cancer Alliance
are fictional. Volumes and performance are calibrated to published NHS England statistics
(see docs/10_data_sources_and_calibration.md). Not NHS data; no real patients.
"""
import os
import sys

SEED = 20260412
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

START, END = "2024-04-01", "2026-10-31"          # FY2024/25, FY2025/26 and FY2026/27 months 1-7
WARMUP_WEEKS = 160                                 # RTT cohort model warm-up before START (discarded)
HUB_WEEKEND = "2025-04-01"                         # Thornsett Surgical Hub: GIRFT accreditation + Saturday lists
CDC_EXTENDED = "2025-10-01"                        # Hebley CDC: 7-day / 12-hour opening
VALIDATION_SPRINT = ("2026-01-05", "2026-02-27")   # waiting-list validation sprint (technical + clinical validation)
PIFU_ROLLOUT = "2025-07-01"                        # patient-initiated follow-up rolled out to 9 specialties
PROJECT_TO = "2027-03-01"                          # what-if projections Nov 2026 - Mar 2027
INDUSTRIAL_ACTION = [("2024-06-27", "2024-07-02"), ("2025-07-25", "2025-07-30"), ("2025-11-14", "2025-11-19"),
                     ("2025-12-17", "2025-12-22")]  # modelled resident-doctor industrial action (elective capacity -35%)

P = {
    "trust": "Calderbrook Teaching Hospitals NHS Trust",
    "trust_short": "Calderbrook TH",
    "icb": "Kirkmoor & Calder Integrated Care Board",
    "alliance": "West Moors Cancer Alliance",
    "project_slug": "healthcare-elective-recovery",
    "file_stem": "CalderbrookElectiveRecovery",
    "model_title": "Calderbrook TH - Elective Care & Waiting List Recovery",
    "theme_file": "NHSCalderbrook.json",
    "data_to": "31 Oct 2026",
}

SITES = [  # site_id, name, short, role, lat, lon, theatres (elective-capable)
    ("CRI", "Calderbrook Royal Infirmary", "Royal Infirmary", "Major acute (teaching)", 53.7090, -1.8650, 10),
    ("EGH", "Ellerby General Hospital", "Ellerby General", "Acute", 53.6180, -1.5640, 6),
    ("TSH", "Thornsett Surgical Hub", "Thornsett Hub", "Elective surgical hub (GIRFT)", 53.7520, -1.6110, 6),
    ("HCD", "Hebley Community Diagnostic Centre", "Hebley CDC", "Community diagnostic centre", 53.6630, -1.9520, 0),
]
# RTT treatment functions: name, short, code, list share, admitted share of clock stops, surgical (theatres), hub eligible,
# capacity tightness (extra long-wait propensity), outpatient follow-up ratio
FUNCTIONS = [
    ("Trauma & Orthopaedics", "T&O", "110", .130, .30, True, True, 1.55, 1.9),
    ("Ophthalmology", "Ophthalmology", "130", .105, .28, True, True, 0.75, 2.6),
    ("ENT", "ENT", "120", .080, .18, True, True, 1.35, 1.6),
    ("General Surgery", "Gen Surgery", "100", .085, .32, True, True, 1.10, 1.4),
    ("Gynaecology", "Gynaecology", "502", .085, .22, True, True, 1.40, 1.5),
    ("Urology", "Urology", "101", .065, .30, True, True, 1.00, 2.0),
    ("Gastroenterology", "Gastro", "301", .075, .10, False, False, 1.10, 2.1),
    ("Dermatology", "Dermatology", "330", .070, .05, False, False, 1.25, 1.7),
    ("Cardiology", "Cardiology", "320", .060, .08, False, False, 0.70, 2.3),
    ("Respiratory", "Respiratory", "340", .045, .04, False, False, 0.60, 2.2),
    ("Oral Surgery", "Oral Surgery", "140", .040, .25, True, False, 1.50, 1.2),
    ("Other", "Other", "X01", .160, .10, False, False, 0.85, 1.9),
]
AGE_BANDS = ["0-17", "18-39", "40-64", "65-79", "80+"]
IMD_Q = ["Q1 most deprived", "Q2", "Q3", "Q4", "Q5 least deprived"]
# BADS-style day-case procedures: procedure, specialty, share of the specialty's cases, BADS day-case ambition, tariff GBP
PROCEDURES = [
    ("Cataract surgery", "Ophthalmology", .80, .99, 1050), ("Knee arthroscopy", "Trauma & Orthopaedics", .14, .95, 1600),
    ("Hip replacement", "Trauma & Orthopaedics", .20, .10, 6400), ("Knee replacement", "Trauma & Orthopaedics", .22, .10, 6700),
    ("Carpal tunnel release", "Trauma & Orthopaedics", .18, .99, 900), ("Bunion correction", "Trauma & Orthopaedics", .10, .85, 2300),
    ("Laparoscopic cholecystectomy", "General Surgery", .30, .75, 3600), ("Inguinal hernia repair", "General Surgery", .32, .90, 2400),
    ("Tonsillectomy", "ENT", .30, .85, 1800), ("Septoplasty", "ENT", .22, .85, 2000),
    ("Hysteroscopy", "Gynaecology", .40, .95, 1100), ("Laparoscopic hysterectomy", "Gynaecology", .18, .30, 4300),
    ("TURBT (bladder tumour)", "Urology", .25, .60, 2300), ("Cystoscopy", "Urology", .40, .95, 700),
    ("Dental extraction (GA)", "Oral Surgery", .70, .95, 900),
]
DIAG_TESTS = [  # DM01 test, modality group, monthly referrals (trust), base 6+ week share, CDC eligible
    ("MRI", "Imaging", 2900, .16, True), ("CT", "Imaging", 4100, .07, True), ("Non-obstetric ultrasound", "Imaging", 6200, .21, True),
    ("DEXA scan", "Imaging", 520, .30, True), ("Echocardiography", "Physiological measurement", 1150, .34, True),
    ("Audiology assessments", "Physiological measurement", 640, .27, False), ("Sleep studies", "Physiological measurement", 210, .38, False),
    ("Urodynamics", "Physiological measurement", 90, .46, False), ("Colonoscopy", "Endoscopy", 820, .30, False),
    ("Flexi sigmoidoscopy", "Endoscopy", 260, .28, False), ("Gastroscopy", "Endoscopy", 760, .27, False),
    ("Cystoscopy (diagnostic)", "Endoscopy", 330, .25, False),
]
TUMOURS = [  # tumour group, monthly urgent referrals, conversion rate, base FDS, base 62-day
    ("Skin", 640, .05, .88, .90), ("Breast", 560, .07, .86, .85), ("Lower GI", 690, .03, .67, .58), ("Urological", 360, .10, .70, .58),
    ("Lung", 150, .20, .78, .66), ("Upper GI", 260, .06, .76, .67), ("Gynaecological", 300, .05, .72, .62),
    ("Head & Neck", 250, .05, .80, .66), ("Haematological", 70, .14, .82, .75), ("Other", 180, .06, .78, .70),
]
CANC_REASONS = ["Patient unfit / cancelled", "No ward bed", "List overrun", "Patient did not attend", "Equipment / staffing"]
TARGETS = {
    "rtt_18w_mar26": 0.65, "rtt_18w_mar27": 0.70, "rtt_18w_mar29": 0.92, "rtt_52w_share": 0.01,
    "dm01_6w_2627": 0.14, "dm01_6w_constitutional": 0.01, "fds": 0.80, "cwt_31d": 0.94, "cwt_62d_mar26": 0.75, "cwt_62d_mar27": 0.80,
    "theatre_util": 0.85, "day_case": 0.85, "dna_local": 0.05, "pifu": 0.05, "virtual_local": 0.25,
}
BANK_HOLIDAYS = ["2024-05-06", "2024-05-27", "2024-08-26", "2024-12-25", "2024-12-26", "2025-01-01", "2025-04-18",
                 "2025-04-21", "2025-05-05", "2025-05-26", "2025-08-25", "2025-12-25", "2025-12-26", "2026-01-01",
                 "2026-04-03", "2026-04-06", "2026-05-04", "2026-05-25", "2026-08-31"]

RAW = os.path.join(ROOT, "data", "raw")
PROC = os.path.join(ROOT, "data", "processed")
SAMPLE = os.path.join(ROOT, "data", "sample")
DOCS = os.path.join(ROOT, "docs")
REPORTS = os.path.join(ROOT, "reports")
