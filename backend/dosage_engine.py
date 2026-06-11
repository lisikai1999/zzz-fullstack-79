"""
用药剂量计算引擎
- 个体化剂量计算 (体重/BSA/eGFR/Child-Pugh)
- 药物相互作用检测
- 一室模型PK计算与贝叶斯反馈调整
"""
import math
from typing import Optional
from pydantic import BaseModel


class PatientParams(BaseModel):
    weight_kg: float
    height_cm: Optional[float] = None
    age: int
    gender: str  # 'male' or 'female'
    scr: Optional[float] = None  # 血清肌酐 mg/dL
    egfr: Optional[float] = None  # mL/min/1.73m²
    child_pugh: Optional[str] = None  # 'A', 'B', 'C' or None
    is_pediatric: bool = False


class DoseCalculationStep(BaseModel):
    step_name: str
    formula: str
    variables: dict
    result: float
    unit: str
    explanation: str


class DoseResult(BaseModel):
    recommended_dose: float
    dose_unit: str
    frequency: str
    steps: list[DoseCalculationStep]
    warnings: list[str]
    final_explanation: str


def calculate_bsa(weight_kg: float, height_cm: float) -> tuple[float, str]:
    """DuBois公式计算体表面积"""
    bsa = 0.007184 * (weight_kg ** 0.425) * (height_cm ** 0.725)
    formula = "BSA = 0.007184 × 体重^0.425 × 身高^0.725"
    return round(bsa, 4), formula


def calculate_egfr_ckdepi(scr: float, age: int, gender: str) -> tuple[float, str]:
    """CKD-EPI公式计算eGFR"""
    if gender == "female":
        if scr <= 0.7:
            egfr = 144 * ((scr / 0.7) ** (-0.329)) * (0.993 ** age)
        else:
            egfr = 144 * ((scr / 0.7) ** (-1.209)) * (0.993 ** age)
        formula = "eGFR = 144 × (Scr/0.7)^α × 0.993^年龄 (女性)"
    else:
        if scr <= 0.9:
            egfr = 141 * ((scr / 0.9) ** (-0.411)) * (0.993 ** age)
        else:
            egfr = 141 * ((scr / 0.9) ** (-1.209)) * (0.993 ** age)
        formula = "eGFR = 141 × (Scr/0.9)^α × 0.993^年龄 (男性)"
    return round(egfr, 2), formula


def calculate_cockcroft_gault(scr: float, age: int, weight_kg: float, gender: str) -> tuple[float, str]:
    """Cockcroft-Gault公式计算肌酐清除率"""
    crcl = ((140 - age) * weight_kg) / (72 * scr)
    if gender == "female":
        crcl *= 0.85
    formula = "CrCl = [(140-年龄) × 体重] / (72 × Scr)" + (" × 0.85" if gender == "female" else "")
    return round(crcl, 2), formula


def get_child_pugh_factor(grade: str) -> tuple[float, str]:
    """Child-Pugh分级对应的剂量调整系数"""
    factors = {
        "A": (1.0, "Child-Pugh A级: 轻度肝功能不全，通常无需调整"),
        "B": (0.5, "Child-Pugh B级: 中度肝功能不全，建议减量50%"),
        "C": (0.25, "Child-Pugh C级: 重度肝功能不全，建议减量75%或避免使用"),
    }
    factor, explanation = factors.get(grade, (1.0, "无肝功能分级信息"))
    return factor, explanation


def renal_dose_adjustment(egfr: float, renal_excretion_ratio: float, default_dose: float) -> tuple[float, list[DoseCalculationStep]]:
    """根据eGFR和肾排泄比例调整剂量"""
    steps = []

    if egfr >= 90:
        adjustment_factor = 1.0
        category = "正常 (≥90)"
    elif egfr >= 60:
        adjustment_factor = 1.0 - (renal_excretion_ratio * 0.25)
        category = "轻度下降 (60-89)"
    elif egfr >= 30:
        adjustment_factor = 1.0 - (renal_excretion_ratio * 0.5)
        category = "中度下降 (30-59)"
    elif egfr >= 15:
        adjustment_factor = 1.0 - (renal_excretion_ratio * 0.75)
        category = "重度下降 (15-29)"
    else:
        adjustment_factor = 1.0 - (renal_excretion_ratio * 0.9)
        category = "肾衰竭 (<15)"

    adjusted_dose = default_dose * adjustment_factor

    steps.append(DoseCalculationStep(
        step_name="肾功能剂量调整",
        formula="调整剂量 = 标准剂量 × [1 - 肾排泄比例 × 损伤系数]",
        variables={
            "eGFR": egfr,
            "eGFR分级": category,
            "肾排泄比例": renal_excretion_ratio,
            "调整系数": round(adjustment_factor, 4),
            "标准剂量": default_dose,
        },
        result=round(adjusted_dose, 2),
        unit="mg",
        explanation=f"eGFR={egfr} mL/min/1.73m² ({category})，肾排泄比例={renal_excretion_ratio}，"
                    f"调整系数={adjustment_factor:.4f}，调整后剂量={adjusted_dose:.2f}mg"
    ))

    return round(adjusted_dose, 2), steps


def calculate_individualized_dose(patient: PatientParams, drug: dict) -> DoseResult:
    """个体化剂量计算主函数"""
    steps = []
    warnings = []
    current_dose = drug["default_dose_mg"]

    # Step 1: 儿童剂量计算
    if patient.is_pediatric and drug.get("pediatric_dose_per_kg"):
        weight_based_dose = patient.weight_kg * drug["pediatric_dose_per_kg"]
        capped_dose = min(weight_based_dose, drug.get("pediatric_max_dose", weight_based_dose))

        steps.append(DoseCalculationStep(
            step_name="儿童体重剂量计算",
            formula="剂量 = 体重(kg) × 每公斤剂量(mg/kg)",
            variables={
                "体重": patient.weight_kg,
                "每公斤剂量": drug["pediatric_dose_per_kg"],
                "计算剂量": round(weight_based_dose, 2),
                "最大剂量限制": drug.get("pediatric_max_dose"),
            },
            result=round(capped_dose, 2),
            unit="mg",
            explanation=f"儿童体重 {patient.weight_kg}kg × {drug['pediatric_dose_per_kg']}mg/kg = {weight_based_dose:.2f}mg"
                        + (f"，超过最大剂量{drug['pediatric_max_dose']}mg，取最大剂量" if weight_based_dose > capped_dose else "")
        ))

        # BSA校正
        if patient.height_cm:
            bsa, bsa_formula = calculate_bsa(patient.weight_kg, patient.height_cm)
            bsa_factor = bsa / 1.73
            bsa_adjusted = capped_dose * bsa_factor

            steps.append(DoseCalculationStep(
                step_name="体表面积校正 (DuBois公式)",
                formula=bsa_formula,
                variables={
                    "体重": patient.weight_kg,
                    "身高": patient.height_cm,
                    "BSA": bsa,
                    "标准BSA": 1.73,
                    "校正系数": round(bsa_factor, 4),
                },
                result=round(bsa_adjusted, 2),
                unit="mg",
                explanation=f"BSA={bsa}m², 校正系数=BSA/1.73={bsa_factor:.4f}，"
                            f"校正后剂量={bsa_adjusted:.2f}mg"
            ))
            current_dose = bsa_adjusted
        else:
            current_dose = capped_dose
    else:
        steps.append(DoseCalculationStep(
            step_name="成人标准剂量",
            formula="采用成人标准剂量",
            variables={"标准剂量": drug["default_dose_mg"]},
            result=drug["default_dose_mg"],
            unit="mg",
            explanation=f"成人标准剂量: {drug['default_dose_mg']}mg"
        ))

    # Step 2: 肾功能调整
    egfr = patient.egfr
    if egfr is None and patient.scr and patient.scr > 0:
        egfr, egfr_formula = calculate_egfr_ckdepi(patient.scr, patient.age, patient.gender)
        steps.append(DoseCalculationStep(
            step_name="eGFR计算 (CKD-EPI)",
            formula=egfr_formula,
            variables={
                "血清肌酐(Scr)": patient.scr,
                "年龄": patient.age,
                "性别": patient.gender,
            },
            result=egfr,
            unit="mL/min/1.73m²",
            explanation=f"根据CKD-EPI公式计算eGFR = {egfr} mL/min/1.73m²"
        ))

    if egfr is not None and drug["renal_excretion_ratio"] > 0.3:
        adjusted_dose, renal_steps = renal_dose_adjustment(
            egfr, drug["renal_excretion_ratio"], current_dose
        )
        steps.extend(renal_steps)
        current_dose = adjusted_dose

        if egfr < 30:
            warnings.append(f"严重肾功能不全(eGFR={egfr})，建议监测血药浓度")

    # Step 3: 肝功能调整
    if patient.child_pugh and drug["hepatic_metabolism_ratio"] > 0.3:
        factor, explanation = get_child_pugh_factor(patient.child_pugh)
        hepatic_adjusted = current_dose * factor

        steps.append(DoseCalculationStep(
            step_name="肝功能剂量调整",
            formula="调整剂量 = 当前剂量 × Child-Pugh调整系数",
            variables={
                "Child-Pugh分级": patient.child_pugh,
                "肝代谢比例": drug["hepatic_metabolism_ratio"],
                "调整系数": factor,
                "调整前剂量": current_dose,
            },
            result=round(hepatic_adjusted, 2),
            unit="mg",
            explanation=explanation + f"，剂量从{current_dose}mg调整为{hepatic_adjusted:.2f}mg"
        ))

        current_dose = hepatic_adjusted
        if patient.child_pugh == "C":
            warnings.append("重度肝功能不全，建议考虑替代药物或密切监测")

    # Step 4: 剂量范围检查（儿童不套成人下限）
    if patient.is_pediatric:
        dose_max = drug.get("pediatric_max_dose") or drug["max_dose_mg"]
        final_dose = min(current_dose, dose_max)
        if final_dose != current_dose:
            steps.append(DoseCalculationStep(
                step_name="儿童剂量上限限制",
                formula=f"限制不超过儿童最大剂量 {dose_max} mg",
                variables={
                    "计算剂量": round(current_dose, 2),
                    "儿童最大剂量": dose_max,
                },
                result=round(final_dose, 2),
                unit="mg",
                explanation=f"计算剂量{current_dose:.2f}mg超过儿童最大剂量，限制为{final_dose:.2f}mg"
            ))
            warnings.append(f"计算剂量超过儿童最大剂量，已限制为{final_dose}mg")
    else:
        final_dose = max(drug["min_dose_mg"], min(current_dose, drug["max_dose_mg"]))
        if final_dose != current_dose:
            steps.append(DoseCalculationStep(
                step_name="剂量范围限制",
                formula=f"限制在 [{drug['min_dose_mg']}, {drug['max_dose_mg']}] mg 范围内",
                variables={
                    "计算剂量": round(current_dose, 2),
                    "最小剂量": drug["min_dose_mg"],
                    "最大剂量": drug["max_dose_mg"],
                },
                result=round(final_dose, 2),
                unit="mg",
                explanation=f"计算剂量{current_dose:.2f}mg超出范围，限制为{final_dose:.2f}mg"
            ))
            warnings.append(f"计算剂量超出范围，已限制为{final_dose}mg")

    return DoseResult(
        recommended_dose=round(final_dose, 2),
        dose_unit=drug["dose_unit"],
        frequency=drug["frequency"],
        steps=steps,
        warnings=warnings,
        final_explanation=f"推荐剂量: {final_dose:.2f}{drug['dose_unit']} {drug['frequency']}"
    )
