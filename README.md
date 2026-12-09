# VCPI Studio

Estimate how much a telecom customer feels they're overpaying, from their plan alone, and see which plan changes move it.

The **Value-to-Cost Perception Index (VCPI)** blends cost burden, contract risk and the tone of the customer's written feedback. Most customers never write feedback, so this project trains a model that predicts VCPI from profile and plan fields only. That lets a retention team score the silent majority.

![screenshot](docs/screenshot.png)

## What's in the app

- **Live scoring.** Configure a customer and the VCPI, its 90% range and a band (good value / watch / at risk) update instantly.
- **Population strip.** Each of 100 dots is 1% of the 7,043 customers, so you can see where this customer sits.
- **What moves it.** For every single-step plan change, the model re-scores the customer and lists the biggest movers. Tap one to apply it.
- **Model card.** Metrics, learning curve and known limits, shown on the page.

## Results

| Model (same features) | Test R² | MAE |
|---|---|---|
| Mean baseline | 0.000 | 0.154 |
| Linear regression | 0.841 | 0.060 |
| **Gradient boosting (deployed)** | **0.849** | **0.057** |

5-fold CV R² 0.851 ± 0.006. Train–test gap 0.016.

## Audit of the original notebook (v1 → v2)

| Check | Finding | Action |
|---|---|---|
| Proxy leakage | `Avg_Monthly_Spend = TotalCharges / tenure` correlates **0.996** with `MonthlyCharges`, a column v1 dropped as leakage. | Removed `Avg_Monthly_Spend` and `TotalCharges`. R² unchanged (0.852 → 0.852), so v1's score was not inflated by it. |
| Overfitting | Train/test gap 0.016 (v1: 0.024). Learning curves converge. | Regularised grid (min_samples_leaf 20, lr 0.03). |
| Memorisation | Same model on shuffled targets: CV R² **−0.02**. | No memorisation. |
| VCPI validity | VCPI separates churners from stayers with AUC **0.81**, although churn is not in the formula. Without the sentiment term the AUC is **0.75**. | Reported both: the feedback text was LLM-generated from prompts that included the churn label, so 0.75 is the cleaner figure. |
| Effective weights | Nominal 0.55 / 0.25 / 0.20, but cost drives **59%** of VCPI variance, contract 31% and sentiment only **10%**. | Documented. Re-weighting on standardised components is a possible next step. |
| What the model learns | Monthly charge is 99.9% explained by the service bundle. | Stated honestly: the model mostly learns the price list plus tenure-related contract patterns. |

## Run it

```bash
pip install -r requirements-train.txt
python train/train.py          # rebuilds model/ (about 2 min)
pytest -q                      # API tests + JS/sklearn parity on all 7,043 rows
uvicorn app.main:app --reload  # http://localhost:8000, API docs at /docs
```

### API

```bash
curl -X POST localhost:8000/api/predict -H 'content-type: application/json' \
  -d '[{"tenure": 2, "InternetService": "Fiber optic", "StreamingTV": "Yes"}]'
# [{"vcpi":0.7136,"low":0.5935,"high":0.8336,"band":"At risk"}]
```

## Deploy

**Option A — free static page (GitHub Pages).** `python build_standalone.py` writes `docs/index.html`, one file with the model, fonts and code inlined. The browser scorer is tested to match scikit-learn exactly. In the repo settings, set Pages to serve from `main` / `docs`.

**Option B — API + front end (Render).** Push the repo and create a Render Blueprint; `render.yaml` and the `Dockerfile` handle the rest. Locally: `docker build -t vcpi-studio . && docker run -p 8000:8000 vcpi-studio`.

## Structure

```
app/main.py            FastAPI: /api/predict, /api/metrics, serves the UI
app/static/            front end (HTML/CSS/JS, self-hosted fonts, browser scorer)
train/train.py         reproducible training + audit, exports model/
train/features.py      feature code shared by training and serving
model/                 vcpi_model.joblib, model.json (browser), metrics.json
notebook/VCPI_v2.ipynb coursework notebook with the v2 fixes and Section 6 checks
tests/                 API tests, JS↔sklearn parity test
```

Data: IBM Telco Customer Churn (7,043 customers) with generated customer feedback. Fonts: Bricolage Grotesque and IBM Plex Sans (SIL OFL).

Built by Swayam Mohite.
