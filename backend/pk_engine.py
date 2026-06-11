"""
药代动力学计算引擎
一室模型计算负荷剂量和维持剂量
贝叶斯反馈调整
"""
import math
import numpy as np
from scipy.optimize import minimize_scalar
from typing import Optional
from pydantic import BaseModel


class PKParams(BaseModel):
    weight_kg: float
    vd_l_per_kg: float
    half_life_h: float
    target_trough_min: float
    target_trough_max: float
    dosing_interval_h: float = 12.0
    infusion_time_h: float = 1.0
    measured_trough: Optional[float] = None
    measured_trough_time_h: Optional[float] = None
    current_dose_mg: Optional[float] = None


class PKStep(BaseModel):
    step_name: str
    formula: str
    variables: dict
    result: float
    unit: str
    explanation: str


class PKResult(BaseModel):
    loading_dose_mg: float
    maintenance_dose_mg: float
    dosing_interval_h: float
    predicted_peak: float
    predicted_trough: float
    target_trough_range: str
    steps: list[PKStep]
    bayesian_adjustment: Optional[dict] = None
    warnings: list[str]


def one_compartment_pk(params: PKParams) -> PKResult:
    """一室模型药代动力学计算"""
    steps = []
    warnings = []

    # 计算基本PK参数
    vd = params.vd_l_per_kg * params.weight_kg
    ke = math.log(2) / params.half_life_h
    cl = ke * vd

    steps.append(PKStep(
        step_name="基本药代动力学参数计算",
        formula="Vd = Vd(L/kg) × 体重; Ke = ln2 / t½; CL = Ke × Vd",
        variables={
            "Vd(L/kg)": params.vd_l_per_kg,
            "体重(kg)": params.weight_kg,
            "Vd(L)": round(vd, 2),
            "t½(h)": params.half_life_h,
            "Ke(h⁻¹)": round(ke, 4),
            "CL(L/h)": round(cl, 2),
        },
        result=round(vd, 2),
        unit="L",
        explanation=f"分布容积 Vd = {params.vd_l_per_kg} × {params.weight_kg} = {vd:.2f}L, "
                    f"消除速率常数 Ke = ln2/{params.half_life_h} = {ke:.4f} h⁻¹, "
                    f"清除率 CL = {ke:.4f} × {vd:.2f} = {cl:.2f} L/h"
    ))

    # 计算目标谷浓度（取中间值）
    target_trough = (params.target_trough_min + params.target_trough_max) / 2
    tau = params.dosing_interval_h
    t_inf = params.infusion_time_h

    # 负荷剂量计算
    loading_dose = target_trough * vd * (1 + (math.exp(-ke * tau) / (1 - math.exp(-ke * tau))))
    # 简化：负荷剂量 = Css_target × Vd
    loading_dose_simple = target_trough * vd

    steps.append(PKStep(
        step_name="负荷剂量计算",
        formula="负荷剂量 = Css_target × Vd",
        variables={
            "目标谷浓度(mg/L)": target_trough,
            "Vd(L)": round(vd, 2),
        },
        result=round(loading_dose_simple, 2),
        unit="mg",
        explanation=f"负荷剂量 = {target_trough} × {vd:.2f} = {loading_dose_simple:.2f}mg, "
                    f"目的是快速达到稳态浓度"
    ))

    # 维持剂量计算（使稳态谷浓度在目标范围）
    # Css_trough = (Dose / Vd) × [e^(-Ke×(tau-tinf))] / (1 - e^(-Ke×tau))
    # 反推: Dose = Css_trough × Vd × (1 - e^(-Ke×tau)) / e^(-Ke×(tau-tinf))
    numerator = target_trough * vd * (1 - math.exp(-ke * tau))
    denominator = math.exp(-ke * (tau - t_inf))
    maintenance_dose = numerator / denominator

    steps.append(PKStep(
        step_name="维持剂量计算 (一室模型)",
        formula="维持剂量 = Css_trough × Vd × (1-e^(-Ke×τ)) / e^(-Ke×(τ-tinf))",
        variables={
            "Css_trough目标(mg/L)": target_trough,
            "Vd(L)": round(vd, 2),
            "Ke(h⁻¹)": round(ke, 4),
            "τ(给药间隔h)": tau,
            "tinf(输注时间h)": t_inf,
            "1-e^(-Ke×τ)": round(1 - math.exp(-ke * tau), 4),
            "e^(-Ke×(τ-tinf))": round(math.exp(-ke * (tau - t_inf)), 4),
        },
        result=round(maintenance_dose, 2),
        unit="mg",
        explanation=f"为使稳态谷浓度达到{target_trough}mg/L，维持剂量 = {maintenance_dose:.2f}mg q{tau:.0f}h"
    ))

    # 预测稳态峰浓度和谷浓度
    predicted_trough = (maintenance_dose / vd) * math.exp(-ke * (tau - t_inf)) / (1 - math.exp(-ke * tau))
    predicted_peak = (maintenance_dose / vd) / (1 - math.exp(-ke * tau))

    steps.append(PKStep(
        step_name="预测稳态血药浓度",
        formula="Css_peak = Dose/(Vd×(1-e^(-Ke×τ))); Css_trough = Css_peak × e^(-Ke×(τ-tinf))",
        variables={
            "预测峰浓度(mg/L)": round(predicted_peak, 2),
            "预测谷浓度(mg/L)": round(predicted_trough, 2),
            "目标谷浓度范围": f"{params.target_trough_min}-{params.target_trough_max} mg/L",
        },
        result=round(predicted_trough, 2),
        unit="mg/L",
        explanation=f"预测稳态峰浓度 = {predicted_peak:.2f}mg/L, "
                    f"预测稳态谷浓度 = {predicted_trough:.2f}mg/L "
                    f"(目标: {params.target_trough_min}-{params.target_trough_max}mg/L)"
    ))

    # 贝叶斯反馈调整
    bayesian_result = None
    if params.measured_trough is not None and params.current_dose_mg is not None:
        bayesian_result = bayesian_adjustment(
            params, vd, ke, cl, steps, warnings
        )

    # 剂量取整（临床常用规格）
    maintenance_dose_rounded = round_to_clinical_dose(maintenance_dose)
    loading_dose_rounded = round_to_clinical_dose(loading_dose_simple)

    if maintenance_dose_rounded != round(maintenance_dose, 2):
        steps.append(PKStep(
            step_name="临床剂量取整",
            formula="取整至临床常用规格 (250mg整数倍)",
            variables={
                "计算剂量": round(maintenance_dose, 2),
                "取整剂量": maintenance_dose_rounded,
            },
            result=maintenance_dose_rounded,
            unit="mg",
            explanation=f"维持剂量从{maintenance_dose:.2f}mg取整为{maintenance_dose_rounded}mg"
        ))

    if predicted_trough < params.target_trough_min:
        warnings.append(f"预测谷浓度({predicted_trough:.2f})低于目标下限({params.target_trough_min})，建议增加剂量或缩短间隔")
    elif predicted_trough > params.target_trough_max:
        warnings.append(f"预测谷浓度({predicted_trough:.2f})高于目标上限({params.target_trough_max})，建议减少剂量或延长间隔")

    return PKResult(
        loading_dose_mg=loading_dose_rounded,
        maintenance_dose_mg=maintenance_dose_rounded if bayesian_result is None else bayesian_result["adjusted_dose"],
        dosing_interval_h=tau,
        predicted_peak=round(predicted_peak, 2),
        predicted_trough=round(predicted_trough, 2),
        target_trough_range=f"{params.target_trough_min}-{params.target_trough_max}",
        steps=steps,
        bayesian_adjustment=bayesian_result,
        warnings=warnings,
    )


def bayesian_adjustment(params: PKParams, vd: float, ke: float, cl: float,
                        steps: list, warnings: list) -> dict:
    """贝叶斯反馈调整：根据实测浓度调整个体PK参数"""
    measured = params.measured_trough
    current_dose = params.current_dose_mg
    tau = params.dosing_interval_h
    t_inf = params.infusion_time_h

    # 根据实测谷浓度反推个体Ke
    # Css_trough = (Dose/Vd) × e^(-Ke×(τ-tinf)) / (1-e^(-Ke×τ))
    # 用数值方法求解个体Ke
    def objective(ke_ind):
        predicted = (current_dose / vd) * math.exp(-ke_ind * (tau - t_inf)) / (1 - math.exp(-ke_ind * tau))
        return (predicted - measured) ** 2

    result = minimize_scalar(objective, bounds=(0.001, 2.0), method='bounded')
    ke_individual = result.x
    half_life_individual = math.log(2) / ke_individual
    cl_individual = ke_individual * vd

    # 贝叶斯加权：群体参数和个体参数的加权平均
    # 权重根据测量次数调整，单次测量: population 0.4, individual 0.6
    w_pop = 0.4
    w_ind = 0.6
    ke_bayesian = w_pop * ke + w_ind * ke_individual

    # 用贝叶斯Ke重新计算维持剂量
    target_trough = (params.target_trough_min + params.target_trough_max) / 2
    new_numerator = target_trough * vd * (1 - math.exp(-ke_bayesian * tau))
    new_denominator = math.exp(-ke_bayesian * (tau - t_inf))
    new_dose = new_numerator / new_denominator
    new_dose_rounded = round_to_clinical_dose(new_dose)

    new_predicted_trough = (new_dose_rounded / vd) * math.exp(-ke_bayesian * (tau - t_inf)) / (1 - math.exp(-ke_bayesian * tau))

    steps.append(PKStep(
        step_name="贝叶斯反馈调整",
        formula="Ke_bayesian = w_pop × Ke_pop + w_ind × Ke_ind; 新剂量 = Css_target × Vd × (1-e^(-Ke_bay×τ)) / e^(-Ke_bay×(τ-tinf))",
        variables={
            "实测谷浓度(mg/L)": measured,
            "当前剂量(mg)": current_dose,
            "群体Ke(h⁻¹)": round(ke, 4),
            "个体Ke(h⁻¹)": round(ke_individual, 4),
            "个体t½(h)": round(half_life_individual, 2),
            "贝叶斯Ke(h⁻¹)": round(ke_bayesian, 4),
            "群体权重": w_pop,
            "个体权重": w_ind,
            "调整后剂量(mg)": new_dose_rounded,
            "调整后预测谷浓度": round(new_predicted_trough, 2),
        },
        result=new_dose_rounded,
        unit="mg",
        explanation=f"实测谷浓度{measured}mg/L，反推个体Ke={ke_individual:.4f}h⁻¹(t½={half_life_individual:.2f}h)。"
                    f"贝叶斯加权Ke={ke_bayesian:.4f}h⁻¹，调整后剂量={new_dose_rounded}mg，"
                    f"预测新谷浓度={new_predicted_trough:.2f}mg/L"
    ))

    if measured > params.target_trough_max:
        warnings.append(f"实测谷浓度({measured}mg/L)高于目标上限，建议减量")
    elif measured < params.target_trough_min:
        warnings.append(f"实测谷浓度({measured}mg/L)低于目标下限，建议增量")

    return {
        "measured_trough": measured,
        "individual_ke": round(ke_individual, 4),
        "individual_half_life": round(half_life_individual, 2),
        "bayesian_ke": round(ke_bayesian, 4),
        "adjusted_dose": new_dose_rounded,
        "predicted_new_trough": round(new_predicted_trough, 2),
    }


def round_to_clinical_dose(dose: float) -> float:
    """取整到临床常用剂量规格（250mg整数倍）"""
    if dose <= 0:
        return 250.0
    return round(dose / 250) * 250 if dose > 100 else round(dose, 1)
