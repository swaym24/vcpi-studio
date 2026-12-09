"""Browser scorer (JS) must match the sklearn pipeline to 1e-6 on every row of the dataset."""
import json, subprocess, sys
from pathlib import Path
import joblib, pandas as pd, numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "train"))
from features import engineer

def test_js_matches_sklearn():
    df = pd.read_csv(ROOT / "data" / "telco_churn_with_all_feedback.csv")
    X = engineer(df)
    py = joblib.load(ROOT / "model" / "vcpi_model.joblib").predict(X)
    rows = df[["gender","SeniorCitizen","Partner","Dependents","tenure","PhoneService","MultipleLines","InternetService",
               "OnlineSecurity","OnlineBackup","DeviceProtection","TechSupport","StreamingTV","StreamingMovies",
               "PaperlessBilling","PaymentMethod"]].to_dict("records")
    js = """
      const m=require(process.argv[1]+'/model/model.json'); const s=require(process.argv[1]+'/app/static/vcpi-model.js');
      let d='';process.stdin.on('data',c=>d+=c).on('end',()=>console.log(JSON.stringify(JSON.parse(d).map(r=>s.predict(m,r)))));"""
    out = subprocess.run(["node", "-e", js, str(ROOT)], input=json.dumps(rows), capture_output=True, text=True, check=True)
    diff = np.abs(np.array(json.loads(out.stdout)) - py).max()
    assert diff < 1e-6, diff
    print("max |js - sklearn| =", diff)

if __name__ == "__main__":
    test_js_matches_sklearn()
