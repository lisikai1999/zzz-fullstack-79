"""
用药决策辅助系统 - FastAPI 主文件
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import json

from database import init_db, get_db
from dosage_engine import PatientParams, calculate_individualized_dose, DoseResult
from interaction_engine import check_all_interactions
from pk_engine import PKParams, one_compartment_pk, PKResult

app = FastAPI(title="用药决策辅助系统", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


# --- 药品相关 API ---

@app.get("/api/drugs")
def list_drugs(keyword: Optional[str] = None):
    conn = get_db()
    cur = conn.cursor()
    if keyword:
        cur.execute(
            "SELECT * FROM drugs WHERE name LIKE ? OR generic_name LIKE ? OR category LIKE ?",
            (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")
        )
    else:
        cur.execute("SELECT * FROM drugs")
    drugs = [dict(row) for row in cur.fetchall()]
    conn.close()
    return {"drugs": drugs}


@app.get("/api/drugs/{drug_id}")
def get_drug(drug_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM drugs WHERE id = ?", (drug_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="药品未找到")
    return dict(row)


# --- 剂量计算 API ---

class DoseCalculationRequest(BaseModel):
    drug_id: int
    patient: PatientParams


@app.post("/api/calculate-dose", response_model=DoseResult)
def calculate_dose(req: DoseCalculationRequest):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM drugs WHERE id = ?", (req.drug_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="药品未找到")

    drug = dict(row)
    result = calculate_individualized_dose(req.patient, drug)
    return result


# --- 药物相互作用 API ---

class InteractionCheckRequest(BaseModel):
    drug_ids: list[int]


@app.post("/api/check-interactions")
def check_interactions(req: InteractionCheckRequest):
    if len(req.drug_ids) < 2:
        return {"interactions": [], "message": "至少需要2种药物才能检查相互作用"}

    conn = get_db()
    cur = conn.cursor()
    placeholders = ",".join("?" * len(req.drug_ids))
    cur.execute(f"SELECT id FROM drugs WHERE id IN ({placeholders})", req.drug_ids)
    valid_ids = [row["id"] for row in cur.fetchall()]
    conn.close()

    if len(valid_ids) < 2:
        raise HTTPException(status_code=400, detail="有效药品不足2种")

    interactions = check_all_interactions(valid_ids)
    return {
        "interactions": interactions,
        "total": len(interactions),
        "severe_count": sum(1 for i in interactions if i["severity"] in ("contraindicated", "severe")),
    }


# --- PK计算 API ---

class PKCalculationRequest(BaseModel):
    drug_id: int
    patient_weight_kg: float
    dosing_interval_h: float = 12.0
    infusion_time_h: float = 1.0
    measured_trough: Optional[float] = None
    measured_trough_time_h: Optional[float] = None
    current_dose_mg: Optional[float] = None


@app.post("/api/pk-calculation", response_model=PKResult)
def pk_calculation(req: PKCalculationRequest):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM drugs WHERE id = ?", (req.drug_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="药品未找到")

    drug = dict(row)
    if not drug["therapeutic_range_min"] or not drug["therapeutic_range_max"]:
        raise HTTPException(status_code=400, detail="该药物无治疗浓度范围数据，不支持PK计算")

    pk_params = PKParams(
        weight_kg=req.patient_weight_kg,
        vd_l_per_kg=drug["vd_l_per_kg"],
        half_life_h=drug["half_life_h"],
        target_trough_min=drug["therapeutic_range_min"],
        target_trough_max=drug["therapeutic_range_max"],
        dosing_interval_h=req.dosing_interval_h,
        infusion_time_h=req.infusion_time_h,
        measured_trough=req.measured_trough,
        measured_trough_time_h=req.measured_trough_time_h,
        current_dose_mg=req.current_dose_mg,
    )

    result = one_compartment_pk(pk_params)
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
