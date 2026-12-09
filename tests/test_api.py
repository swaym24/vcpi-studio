import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}

def test_predict_orders_profiles_sensibly():
    streamer = {"tenure": 2, "InternetService": "Fiber optic", "StreamingTV": "Yes", "StreamingMovies": "Yes"}
    loyal = {"tenure": 60, "InternetService": "DSL", "OnlineSecurity": "Yes", "TechSupport": "Yes",
             "PaymentMethod": "Bank transfer (automatic)", "PaperlessBilling": "No", "Partner": "Yes"}
    a, b = client.post("/api/predict", json=[streamer, loyal]).json()
    assert 0 <= b["vcpi"] < a["vcpi"] <= 1
    assert a["low"] < a["vcpi"] < a["high"]

def test_rejects_bad_input():
    assert client.post("/api/predict", json=[{"tenure": 500}]).status_code == 422
    assert client.post("/api/predict", json=[{"InternetService": "5G"}]).status_code == 422

def test_model_file_not_exposed():
    assert client.get("/model/vcpi_model.joblib").status_code == 422
    assert client.get("/model/model.json").status_code == 200
