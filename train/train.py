"""Train the VCPI regressor end to end and export artefacts for the API and the browser.

Run from the repo root:  python train/train.py
Outputs (in model/): vcpi_model.joblib, model.json (browser inference), metrics.json
"""
import json, warnings
from pathlib import Path
import numpy as np, pandas as pd, joblib, nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer
from sklearn.model_selection import train_test_split, GridSearchCV, KFold, cross_validate, learning_curve
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.dummy import DummyRegressor
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error, roc_auc_score

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "telco_churn_with_all_feedback.csv"
OUT = ROOT / "model"; OUT.mkdir(exist_ok=True)
SEED = 42

# ---------------------------------------------------------------- 1. VCPI target (unchanged formula)
CONTRACT_RISK = {"Month-to-month": 1.0, "One year": 0.5, "Two year": 0.1}
W_NEG, W_COST, W_CONTRACT = 0.20, 0.55, 0.25

def compute_vcpi(df, sia, max_monthly):
    compound = df["CustomerFeedback"].astype(str).apply(lambda t: sia.polarity_scores(t)["compound"])
    neg = (1 - compound) / 2
    return W_NEG * neg + W_COST * df["MonthlyCharges"] / max_monthly + W_CONTRACT * df["Contract"].map(CONTRACT_RISK), neg

# ---------------------------------------------------------------- 2. Features (see features.py)
from features import engineer, NUM, CAT

def make_pipeline(model):
    pre = ColumnTransformer([
        ("num", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", MinMaxScaler())]), NUM),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT),
    ])
    return Pipeline([("preprocessor", pre), ("model", model)])

def metrics(y, p):
    return {"r2": r2_score(y, p), "mae": mean_absolute_error(y, p), "rmse": float(np.sqrt(mean_squared_error(y, p)))}

def main():
    nltk.download("vader_lexicon", quiet=True)
    sia = SentimentIntensityAnalyzer()
    df = pd.read_csv(DATA)
    max_monthly = float(df["MonthlyCharges"].max())
    df["VCPI"], df["NLP_Negativity"] = compute_vcpi(df, sia, max_monthly)

    X, y = engineer(df), df["VCPI"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=SEED)
    kf = KFold(5, shuffle=True, random_state=SEED)

    # Baselines
    base = {}
    for name, m in [("mean_baseline", DummyRegressor()), ("linear_regression", LinearRegression())]:
        p = make_pipeline(m).fit(X_tr, y_tr)
        base[name] = metrics(y_te, p.predict(X_te))

    # Tuned gradient boosting (5-fold CV, regularised grid)
    grid = GridSearchCV(
        make_pipeline(GradientBoostingRegressor(random_state=SEED, subsample=0.8)),
        {"model__n_estimators": [150, 250, 400], "model__learning_rate": [0.03, 0.05],
         "model__max_depth": [3, 4], "model__min_samples_leaf": [10, 20]},
        cv=kf, scoring="r2", n_jobs=-1, return_train_score=True)
    grid.fit(X_tr, y_tr)
    best = grid.best_estimator_
    i = grid.best_index_
    train_m, test_m = metrics(y_tr, best.predict(X_tr)), metrics(y_te, best.predict(X_te))

    # Overfitting / memorisation checks
    cv = cross_validate(make_pipeline(GradientBoostingRegressor(random_state=SEED, subsample=0.8,
                        **{k.split("__")[1]: v for k, v in grid.best_params_.items()})),
                        X, y, cv=kf, scoring="r2", return_train_score=True)
    shuffled = cross_validate(make_pipeline(GradientBoostingRegressor(random_state=SEED, subsample=0.8,
                        **{k.split("__")[1]: v for k, v in grid.best_params_.items()})),
                        X, y.sample(frac=1, random_state=1).values, cv=kf, scoring="r2")
    sizes, lc_tr, lc_va = learning_curve(best, X_tr, y_tr, cv=kf, scoring="r2",
                                         train_sizes=np.linspace(0.1, 1.0, 6), n_jobs=-1)

    # VCPI construct validity against churn (churn is NOT in the formula)
    churn = (df["Churn"] == "Yes").astype(int)
    struct_only = W_COST * df["MonthlyCharges"] / max_monthly + W_CONTRACT * df["Contract"].map(CONTRACT_RISK)
    comps = pd.DataFrame({"sentiment": W_NEG * df["NLP_Negativity"], "cost": W_COST * df["MonthlyCharges"] / max_monthly,
                          "contract": W_CONTRACT * df["Contract"].map(CONTRACT_RISK)})
    eff = (comps.apply(lambda s: s.cov(y)) / y.var()).round(3).to_dict()

    # 90% conformal-style interval half-width from held-out residuals
    resid = np.abs(y_te - best.predict(X_te))
    half90 = float(np.quantile(resid, 0.9))

    # Refit final model on ALL data for deployment
    final = make_pipeline(GradientBoostingRegressor(random_state=SEED, subsample=0.8,
                          **{k.split("__")[1]: v for k, v in grid.best_params_.items()})).fit(X, y)
    joblib.dump(final, OUT / "vcpi_model.joblib")

    report = {
        "best_params": {k.split("__")[1]: v for k, v in grid.best_params_.items()},
        "cv_r2_mean": float(grid.cv_results_["mean_test_score"][i]), "cv_r2_std": float(grid.cv_results_["std_test_score"][i]),
        "cv_train_r2_mean": float(grid.cv_results_["mean_train_score"][i]),
        "holdout_train": train_m, "holdout_test": test_m, "gap_r2": train_m["r2"] - test_m["r2"],
        "full_5fold_r2": {"train": float(cv["train_score"].mean()), "test": float(cv["test_score"].mean()),
                          "test_std": float(cv["test_score"].std())},
        "shuffled_target_cv_r2": float(shuffled["test_score"].mean()),
        "learning_curve": {"sizes": sizes.tolist(), "train": lc_tr.mean(1).tolist(), "val": lc_va.mean(1).tolist()},
        "baselines": base,
        "vcpi_validity": {"auc_vs_churn": roc_auc_score(churn, y), "auc_without_text": roc_auc_score(churn, struct_only),
                          "effective_variance_share": eff},
        "interval_90_halfwidth": half90,
        "vcpi_percentiles": np.quantile(y, np.linspace(0, 1, 101)).round(5).tolist(),
        "n_rows": int(len(df)), "max_monthly": max_monthly,
    }
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2))
    export_browser_model(final, report)
    print(json.dumps({k: report[k] for k in ["best_params", "cv_r2_mean", "holdout_train", "holdout_test", "gap_r2",
                                             "full_5fold_r2", "shuffled_target_cv_r2", "baselines", "vcpi_validity",
                                             "interval_90_halfwidth"]}, indent=2, default=float))

def export_browser_model(pipe, report):
    """Serialise preprocessing + every tree so the front end can score offline with identical results."""
    pre, gb = pipe.named_steps["preprocessor"], pipe.named_steps["model"]
    num_pipe, ohe = pre.named_transformers_["num"], pre.named_transformers_["cat"]
    sc, imp = num_pipe.named_steps["scaler"], num_pipe.named_steps["imputer"]
    trees = []
    for est in gb.estimators_[:, 0]:
        t = est.tree_
        trees.append({"l": t.children_left.tolist(), "r": t.children_right.tolist(), "f": t.feature.tolist(),
                      "t": [round(float(v), 10) for v in t.threshold], "v": [float(v) for v in t.value[:, 0, 0]]})
    model = {
        "num": NUM, "cat": CAT, "num_median": imp.statistics_.tolist(), "num_scale": sc.scale_.tolist(), "num_min": sc.min_.tolist(),
        "cat_levels": [c.tolist() for c in ohe.categories_], "init": float(gb.init_.constant_.ravel()[0]),
        "lr": float(gb.learning_rate), "trees": trees,
        "meta": {"interval90": report["interval_90_halfwidth"], "percentiles": report["vcpi_percentiles"],
                 "test_r2": report["holdout_test"]["r2"], "test_mae": report["holdout_test"]["mae"],
                 "cv_r2": report["cv_r2_mean"], "n_rows": report["n_rows"]},
    }
    (OUT / "model.json").write_text(json.dumps(model, separators=(",", ":")))

if __name__ == "__main__":
    main()
