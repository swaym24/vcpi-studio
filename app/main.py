"""VCPI Studio API: serves the trained model and the front end."""
import json
from pathlib import Path
from typing import Literal
import joblib, pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "train"))
from features import engineer  # same feature code as training, no drift

MODEL = joblib.load(ROOT / "model" / "vcpi_model.joblib")
METRICS = json.loads((ROOT / "model" / "metrics.json").read_text())
YN = Literal["Yes", "No"]
ADDON = Literal["Yes", "No", "No internet service"]

class Customer(BaseModel):
    gender: Literal["Male", "Female"] = "Female"
    SeniorCitizen: int = Field(0, ge=0, le=1)
    Partner: YN = "No"
    Dependents: YN = "No"
    tenure: int = Field(12, ge=0, le=72)
    PhoneService: YN = "Yes"
    MultipleLines: Literal["Yes", "No", "No phone service"] = "No"
    InternetService: Literal["DSL", "Fiber optic", "No"] = "Fiber optic"
    OnlineSecurity: ADDON = "No"
    OnlineBackup: ADDON = "No"
    DeviceProtection: ADDON = "No"
    TechSupport: ADDON = "No"
    StreamingTV: ADDON = "No"
    StreamingMovies: ADDON = "No"
    PaperlessBilling: YN = "Yes"
    PaymentMethod: Literal["Electronic check", "Mailed check", "Bank transfer (automatic)",
                           "Credit card (automatic)"] = "Electronic check"

def band(v: float) -> str:
    p = METRICS["vcpi_percentiles"]
    rank = sum(1 for q in p[1:] if q <= v)
    return "Good value" if rank < 33 else "Watch" if rank < 67 else "At risk"

app = FastAPI(title="VCPI Studio", version="2.0",
              description="Predicts the Value-to-Cost Perception Index of a telecom customer from their plan profile.")

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/metrics")
def metrics():
    return METRICS

@app.post("/api/predict")
def predict(customers: list[Customer]):
    df = engineer(pd.DataFrame([c.model_dump() for c in customers]))
    preds = MODEL.predict(df)
    h = METRICS["interval_90_halfwidth"]
    return [{"vcpi": round(float(v), 4), "low": round(float(v - h), 4), "high": round(float(v + h), 4),
             "band": band(float(v))} for v in preds]

@app.get("/model/{name}")
def model_file(name: Literal["model.json", "metrics.json"]):
    return FileResponse(ROOT / "model" / name, media_type="application/json")

app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")

@app.get("/")
def index():
    return FileResponse(ROOT / "app" / "static" / "index.html")
