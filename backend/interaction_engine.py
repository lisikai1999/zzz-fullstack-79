"""
药物相互作用检测引擎
基于酶抑制/诱导和蛋白置换规则检测药物对之间的相互作用
"""
import json
from database import get_db


class InteractionResult:
    def __init__(self, drug_a: str, drug_b: str, severity: str,
                 mechanism: str, description: str, recommendation: str,
                 source: str = "database"):
        self.drug_a = drug_a
        self.drug_b = drug_b
        self.severity = severity
        self.mechanism = mechanism
        self.description = description
        self.recommendation = recommendation
        self.source = source

    def to_dict(self):
        return {
            "drug_a": self.drug_a,
            "drug_b": self.drug_b,
            "severity": self.severity,
            "severity_label": {
                "contraindicated": "禁忌",
                "severe": "严重",
                "moderate": "注意",
                "minor": "轻微"
            }.get(self.severity, self.severity),
            "mechanism": self.mechanism,
            "description": self.description,
            "recommendation": self.recommendation,
            "source": self.source,
        }


def check_database_interactions(drug_ids: list[int]) -> list[InteractionResult]:
    """从数据库查询已知的药物相互作用"""
    conn = get_db()
    cur = conn.cursor()
    results = []

    for i in range(len(drug_ids)):
        for j in range(i + 1, len(drug_ids)):
            cur.execute("""
                SELECT i.*, da.name as drug_a_name, db.name as drug_b_name
                FROM interactions i
                JOIN drugs da ON i.drug_a_id = da.id
                JOIN drugs db ON i.drug_b_id = db.id
                WHERE (i.drug_a_id = ? AND i.drug_b_id = ?)
                   OR (i.drug_a_id = ? AND i.drug_b_id = ?)
            """, (drug_ids[i], drug_ids[j], drug_ids[j], drug_ids[i]))

            for row in cur.fetchall():
                results.append(InteractionResult(
                    drug_a=row["drug_a_name"],
                    drug_b=row["drug_b_name"],
                    severity=row["severity"],
                    mechanism=row["mechanism"],
                    description=row["description"],
                    recommendation=row["recommendation"],
                    source="database"
                ))

    conn.close()
    return results


def check_enzyme_interactions(drug_ids: list[int]) -> list[InteractionResult]:
    """基于酶效应规则推断药物相互作用"""
    conn = get_db()
    cur = conn.cursor()
    results = []

    cur.execute("""
        SELECT ee.*, d.name as drug_name
        FROM enzyme_effects ee
        JOIN drugs d ON ee.drug_id = d.id
        WHERE ee.drug_id IN ({})
    """.format(",".join("?" * len(drug_ids))), drug_ids)

    effects = cur.fetchall()

    inhibitors = [e for e in effects if e["effect"] == "inhibitor"]
    inducers = [e for e in effects if e["effect"] == "inducer"]
    substrates = [e for e in effects if e["effect"] == "substrate"]

    for inhibitor in inhibitors:
        for substrate in substrates:
            if (inhibitor["drug_id"] != substrate["drug_id"] and
                    inhibitor["enzyme"] == substrate["enzyme"]):
                existing = any(
                    r.drug_a == inhibitor["drug_name"] and r.drug_b == substrate["drug_name"]
                    for r in results
                )
                if not existing:
                    severity = "severe" if inhibitor["strength"] == "strong" else "moderate"
                    results.append(InteractionResult(
                        drug_a=inhibitor["drug_name"],
                        drug_b=substrate["drug_name"],
                        severity=severity,
                        mechanism=f"{inhibitor['enzyme']}酶抑制",
                        description=f"{inhibitor['drug_name']}是{inhibitor['strength']} {inhibitor['enzyme']}抑制剂，"
                                    f"会升高{substrate['drug_name']}血药浓度",
                        recommendation=f"建议{substrate['drug_name']}减量或监测血药浓度",
                        source="enzyme_rule"
                    ))

    for inducer in inducers:
        for substrate in substrates:
            if (inducer["drug_id"] != substrate["drug_id"] and
                    inducer["enzyme"] == substrate["enzyme"]):
                existing = any(
                    r.drug_a == inducer["drug_name"] and r.drug_b == substrate["drug_name"]
                    for r in results
                )
                if not existing:
                    severity = "severe" if inducer["strength"] == "strong" else "moderate"
                    results.append(InteractionResult(
                        drug_a=inducer["drug_name"],
                        drug_b=substrate["drug_name"],
                        severity=severity,
                        mechanism=f"{inducer['enzyme']}酶诱导",
                        description=f"{inducer['drug_name']}是{inducer['strength']} {inducer['enzyme']}诱导剂，"
                                    f"会降低{substrate['drug_name']}血药浓度",
                        recommendation=f"建议{substrate['drug_name']}增量或更换方案",
                        source="enzyme_rule"
                    ))

    conn.close()
    return results


def check_protein_binding_interactions(drug_ids: list[int]) -> list[InteractionResult]:
    """高蛋白结合率药物的置换效应检测"""
    conn = get_db()
    cur = conn.cursor()
    results = []

    cur.execute("""
        SELECT id, name, protein_binding
        FROM drugs
        WHERE id IN ({}) AND protein_binding >= 0.90
    """.format(",".join("?" * len(drug_ids))), drug_ids)

    high_binding_drugs = cur.fetchall()

    if len(high_binding_drugs) >= 2:
        for i in range(len(high_binding_drugs)):
            for j in range(i + 1, len(high_binding_drugs)):
                d1 = high_binding_drugs[i]
                d2 = high_binding_drugs[j]
                results.append(InteractionResult(
                    drug_a=d1["name"],
                    drug_b=d2["name"],
                    severity="moderate",
                    mechanism="蛋白结合置换",
                    description=f"{d1['name']}(蛋白结合率{d1['protein_binding']*100:.0f}%)与"
                                f"{d2['name']}(蛋白结合率{d2['protein_binding']*100:.0f}%)可能发生蛋白结合位点竞争，"
                                f"导致游离药物浓度升高",
                    recommendation="监测两药疗效和不良反应，必要时调整剂量",
                    source="protein_binding_rule"
                ))

    conn.close()
    return results


def check_all_interactions(drug_ids: list[int]) -> list[dict]:
    """综合检查所有类型的药物相互作用"""
    all_results = []

    db_interactions = check_database_interactions(drug_ids)
    all_results.extend(db_interactions)

    enzyme_interactions = check_enzyme_interactions(drug_ids)
    db_pairs = {(r.drug_a, r.drug_b) for r in db_interactions}
    db_pairs.update({(r.drug_b, r.drug_a) for r in db_interactions})
    for ei in enzyme_interactions:
        if (ei.drug_a, ei.drug_b) not in db_pairs and (ei.drug_b, ei.drug_a) not in db_pairs:
            all_results.append(ei)
            db_pairs.add((ei.drug_a, ei.drug_b))

    protein_interactions = check_protein_binding_interactions(drug_ids)
    existing_pairs = {(r.drug_a, r.drug_b) for r in all_results}
    existing_pairs.update({(r.drug_b, r.drug_a) for r in all_results})
    for pi in protein_interactions:
        if (pi.drug_a, pi.drug_b) not in existing_pairs and (pi.drug_b, pi.drug_a) not in existing_pairs:
            all_results.append(pi)
            existing_pairs.add((pi.drug_a, pi.drug_b))

    all_results.sort(key=lambda x: {
        "contraindicated": 0, "severe": 1, "moderate": 2, "minor": 3
    }.get(x.severity, 4))

    return [r.to_dict() for r in all_results]
