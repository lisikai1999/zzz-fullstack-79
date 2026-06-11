import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "drugs.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS drugs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        generic_name TEXT,
        category TEXT,
        default_dose_mg REAL,
        max_dose_mg REAL,
        min_dose_mg REAL,
        dose_unit TEXT DEFAULT 'mg',
        route TEXT DEFAULT 'oral',
        frequency TEXT DEFAULT 'q12h',
        renal_excretion_ratio REAL DEFAULT 0.0,
        hepatic_metabolism_ratio REAL DEFAULT 0.0,
        metabolism_enzymes TEXT DEFAULT '[]',
        protein_binding REAL DEFAULT 0.0,
        vd_l_per_kg REAL DEFAULT 0.0,
        half_life_h REAL DEFAULT 0.0,
        therapeutic_range_min REAL,
        therapeutic_range_max REAL,
        pediatric_dose_per_kg REAL,
        pediatric_max_dose REAL,
        notes TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS interactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        drug_a_id INTEGER NOT NULL,
        drug_b_id INTEGER NOT NULL,
        severity TEXT NOT NULL CHECK(severity IN ('contraindicated', 'severe', 'moderate', 'minor')),
        mechanism TEXT NOT NULL,
        description TEXT NOT NULL,
        recommendation TEXT NOT NULL,
        FOREIGN KEY (drug_a_id) REFERENCES drugs(id),
        FOREIGN KEY (drug_b_id) REFERENCES drugs(id)
    );

    CREATE TABLE IF NOT EXISTS enzyme_effects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        drug_id INTEGER NOT NULL,
        enzyme TEXT NOT NULL,
        effect TEXT NOT NULL CHECK(effect IN ('inhibitor', 'inducer', 'substrate')),
        strength TEXT DEFAULT 'moderate' CHECK(strength IN ('strong', 'moderate', 'weak')),
        FOREIGN KEY (drug_id) REFERENCES drugs(id)
    );
    """)

    conn.commit()
    _seed_data(conn)
    conn.close()


def _seed_data(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM drugs")
    if cur.fetchone()[0] > 0:
        return

    drugs = [
        {
            "name": "万古霉素",
            "generic_name": "Vancomycin",
            "category": "糖肽类抗生素",
            "default_dose_mg": 1000,
            "max_dose_mg": 2000,
            "min_dose_mg": 500,
            "dose_unit": "mg",
            "route": "iv",
            "frequency": "q12h",
            "renal_excretion_ratio": 0.9,
            "hepatic_metabolism_ratio": 0.1,
            "metabolism_enzymes": "[]",
            "protein_binding": 0.55,
            "vd_l_per_kg": 0.7,
            "half_life_h": 6.0,
            "therapeutic_range_min": 10.0,
            "therapeutic_range_max": 20.0,
            "pediatric_dose_per_kg": 15.0,
            "pediatric_max_dose": 1000.0,
            "notes": "需监测血药浓度，谷浓度目标10-20mg/L"
        },
        {
            "name": "环孢素",
            "generic_name": "Cyclosporine",
            "category": "免疫抑制剂",
            "default_dose_mg": 200,
            "max_dose_mg": 500,
            "min_dose_mg": 50,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "q12h",
            "renal_excretion_ratio": 0.06,
            "hepatic_metabolism_ratio": 0.94,
            "metabolism_enzymes": json.dumps(["CYP3A4"]),
            "protein_binding": 0.90,
            "vd_l_per_kg": 3.5,
            "half_life_h": 8.4,
            "therapeutic_range_min": 100.0,
            "therapeutic_range_max": 300.0,
            "pediatric_dose_per_kg": 5.0,
            "pediatric_max_dose": 200.0,
            "notes": "CYP3A4底物，注意药物相互作用"
        },
        {
            "name": "酮康唑",
            "generic_name": "Ketoconazole",
            "category": "抗真菌药",
            "default_dose_mg": 200,
            "max_dose_mg": 400,
            "min_dose_mg": 200,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "qd",
            "renal_excretion_ratio": 0.13,
            "hepatic_metabolism_ratio": 0.87,
            "metabolism_enzymes": json.dumps(["CYP3A4"]),
            "protein_binding": 0.99,
            "vd_l_per_kg": 2.4,
            "half_life_h": 8.0,
            "therapeutic_range_min": None,
            "therapeutic_range_max": None,
            "pediatric_dose_per_kg": 3.3,
            "pediatric_max_dose": 200.0,
            "notes": "强效CYP3A4抑制剂"
        },
        {
            "name": "利福平",
            "generic_name": "Rifampin",
            "category": "抗结核药",
            "default_dose_mg": 600,
            "max_dose_mg": 600,
            "min_dose_mg": 300,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "qd",
            "renal_excretion_ratio": 0.15,
            "hepatic_metabolism_ratio": 0.85,
            "metabolism_enzymes": json.dumps(["CYP3A4", "CYP2C9"]),
            "protein_binding": 0.80,
            "vd_l_per_kg": 0.97,
            "half_life_h": 3.5,
            "therapeutic_range_min": None,
            "therapeutic_range_max": None,
            "pediatric_dose_per_kg": 10.0,
            "pediatric_max_dose": 600.0,
            "notes": "强效CYP3A4诱导剂，加速其他药物代谢"
        },
        {
            "name": "华法林",
            "generic_name": "Warfarin",
            "category": "抗凝药",
            "default_dose_mg": 5,
            "max_dose_mg": 10,
            "min_dose_mg": 1,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "qd",
            "renal_excretion_ratio": 0.02,
            "hepatic_metabolism_ratio": 0.98,
            "metabolism_enzymes": json.dumps(["CYP2C9", "CYP3A4"]),
            "protein_binding": 0.99,
            "vd_l_per_kg": 0.14,
            "half_life_h": 40.0,
            "therapeutic_range_min": None,
            "therapeutic_range_max": None,
            "pediatric_dose_per_kg": 0.1,
            "pediatric_max_dose": 5.0,
            "notes": "窄治疗窗，高蛋白结合率，注意置换效应"
        },
        {
            "name": "地高辛",
            "generic_name": "Digoxin",
            "category": "强心苷",
            "default_dose_mg": 0.25,
            "max_dose_mg": 0.5,
            "min_dose_mg": 0.0625,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "qd",
            "renal_excretion_ratio": 0.70,
            "hepatic_metabolism_ratio": 0.30,
            "metabolism_enzymes": "[]",
            "protein_binding": 0.25,
            "vd_l_per_kg": 7.3,
            "half_life_h": 36.0,
            "therapeutic_range_min": 0.8,
            "therapeutic_range_max": 2.0,
            "pediatric_dose_per_kg": 0.01,
            "pediatric_max_dose": 0.25,
            "notes": "肾排泄为主，肾功能不全需减量"
        },
        {
            "name": "氨氯地平",
            "generic_name": "Amlodipine",
            "category": "钙通道阻滞剂",
            "default_dose_mg": 5,
            "max_dose_mg": 10,
            "min_dose_mg": 2.5,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "qd",
            "renal_excretion_ratio": 0.10,
            "hepatic_metabolism_ratio": 0.90,
            "metabolism_enzymes": json.dumps(["CYP3A4"]),
            "protein_binding": 0.93,
            "vd_l_per_kg": 21.0,
            "half_life_h": 35.0,
            "therapeutic_range_min": None,
            "therapeutic_range_max": None,
            "pediatric_dose_per_kg": 0.1,
            "pediatric_max_dose": 5.0,
            "notes": "CYP3A4底物"
        },
        {
            "name": "阿莫西林",
            "generic_name": "Amoxicillin",
            "category": "青霉素类抗生素",
            "default_dose_mg": 500,
            "max_dose_mg": 3000,
            "min_dose_mg": 250,
            "dose_unit": "mg",
            "route": "oral",
            "frequency": "q8h",
            "renal_excretion_ratio": 0.60,
            "hepatic_metabolism_ratio": 0.40,
            "metabolism_enzymes": "[]",
            "protein_binding": 0.17,
            "vd_l_per_kg": 0.3,
            "half_life_h": 1.5,
            "therapeutic_range_min": None,
            "therapeutic_range_max": None,
            "pediatric_dose_per_kg": 25.0,
            "pediatric_max_dose": 500.0,
            "notes": "肾排泄为主"
        },
    ]

    for drug in drugs:
        cur.execute("""
            INSERT INTO drugs (name, generic_name, category, default_dose_mg, max_dose_mg,
                min_dose_mg, dose_unit, route, frequency, renal_excretion_ratio,
                hepatic_metabolism_ratio, metabolism_enzymes, protein_binding,
                vd_l_per_kg, half_life_h, therapeutic_range_min, therapeutic_range_max,
                pediatric_dose_per_kg, pediatric_max_dose, notes)
            VALUES (:name, :generic_name, :category, :default_dose_mg, :max_dose_mg,
                :min_dose_mg, :dose_unit, :route, :frequency, :renal_excretion_ratio,
                :hepatic_metabolism_ratio, :metabolism_enzymes, :protein_binding,
                :vd_l_per_kg, :half_life_h, :therapeutic_range_min, :therapeutic_range_max,
                :pediatric_dose_per_kg, :pediatric_max_dose, :notes)
        """, drug)

    conn.commit()

    enzyme_effects = [
        {"drug_name": "酮康唑", "enzyme": "CYP3A4", "effect": "inhibitor", "strength": "strong"},
        {"drug_name": "利福平", "enzyme": "CYP3A4", "effect": "inducer", "strength": "strong"},
        {"drug_name": "利福平", "enzyme": "CYP2C9", "effect": "inducer", "strength": "strong"},
        {"drug_name": "环孢素", "enzyme": "CYP3A4", "effect": "substrate", "strength": "moderate"},
        {"drug_name": "华法林", "enzyme": "CYP2C9", "effect": "substrate", "strength": "moderate"},
        {"drug_name": "华法林", "enzyme": "CYP3A4", "effect": "substrate", "strength": "weak"},
        {"drug_name": "氨氯地平", "enzyme": "CYP3A4", "effect": "substrate", "strength": "moderate"},
    ]

    for ee in enzyme_effects:
        cur.execute("SELECT id FROM drugs WHERE name = ?", (ee["drug_name"],))
        row = cur.fetchone()
        if row:
            cur.execute("""
                INSERT INTO enzyme_effects (drug_id, enzyme, effect, strength)
                VALUES (?, ?, ?, ?)
            """, (row[0], ee["enzyme"], ee["effect"], ee["strength"]))

    interactions = [
        {
            "drug_a": "酮康唑",
            "drug_b": "环孢素",
            "severity": "severe",
            "mechanism": "CYP3A4酶抑制",
            "description": "酮康唑是强效CYP3A4抑制剂，会显著升高环孢素血药浓度，增加肾毒性风险",
            "recommendation": "环孢素减量50%，密切监测血药浓度"
        },
        {
            "drug_a": "利福平",
            "drug_b": "环孢素",
            "severity": "severe",
            "mechanism": "CYP3A4酶诱导",
            "description": "利福平强效诱导CYP3A4，会显著降低环孢素血药浓度，可能导致排斥反应",
            "recommendation": "避免合用；如必须合用，环孢素需增量2-3倍并密切监测"
        },
        {
            "drug_a": "酮康唑",
            "drug_b": "华法林",
            "severity": "severe",
            "mechanism": "CYP3A4酶抑制 + 蛋白置换",
            "description": "酮康唑抑制华法林代谢并可能置换蛋白结合位点，显著增加出血风险",
            "recommendation": "华法林减量30-50%，增加INR监测频率"
        },
        {
            "drug_a": "利福平",
            "drug_b": "华法林",
            "severity": "severe",
            "mechanism": "CYP2C9/CYP3A4酶诱导",
            "description": "利福平诱导华法林代谢酶，显著降低华法林抗凝效果",
            "recommendation": "华法林需增量2-3倍，密切监测INR"
        },
        {
            "drug_a": "酮康唑",
            "drug_b": "氨氯地平",
            "severity": "moderate",
            "mechanism": "CYP3A4酶抑制",
            "description": "酮康唑抑制氨氯地平代谢，可能升高血药浓度导致低血压",
            "recommendation": "氨氯地平从低剂量开始，监测血压"
        },
    ]

    for inter in interactions:
        cur.execute("SELECT id FROM drugs WHERE name = ?", (inter["drug_a"],))
        a_row = cur.fetchone()
        cur.execute("SELECT id FROM drugs WHERE name = ?", (inter["drug_b"],))
        b_row = cur.fetchone()
        if a_row and b_row:
            cur.execute("""
                INSERT INTO interactions (drug_a_id, drug_b_id, severity, mechanism, description, recommendation)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (a_row[0], b_row[0], inter["severity"], inter["mechanism"],
                  inter["description"], inter["recommendation"]))

    conn.commit()
