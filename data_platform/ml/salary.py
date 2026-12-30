"""Model A: advertised pay (USD per year) for US ads that state pay. Run: python -m data_platform.ml.salary

What it predicts: the pay an employer is likely to ADVERTISE for a similar US ad, not what people earn. Only 3% of US ads state pay, so the labels
are a biased slice (see disclosure_bias in the report). Features come only from the structured fields, the skills read from the text, and the job
title; the ad description is never used, because it often contains the pay itself (target leak).
Split: whole employers go to train, validation or test, so the test score is for employers the model has never seen.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import joblib
import lightgbm as lgb
import mlflow
import numpy as np
import optuna
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import QuantileRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from data_platform.ml import data as D
from data_platform.ml import track
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
SEED = 42
CATS = ["job_field", "job_level", "work_mode", "employment_type", "us_state"]
TOP_SKILLS = 120
warnings.filterwarnings("ignore")
optuna.logging.set_verbosity(optuna.logging.WARNING)


def build() -> tuple[pd.DataFrame, list[str], PCA]:
    df = D.pay_ads()
    sk = D.skills_for(df.ad_key)
    top = sk.skill.value_counts().head(TOP_SKILLS).index.tolist()
    m = pd.crosstab(sk.ad_key, sk.skill).clip(upper=1).reindex(columns=top, fill_value=0)
    df = df.join(m, on="ad_key"); df[top] = df[top].fillna(0).astype(np.int8)
    df["n_skills"] = df[top].sum(axis=1)
    vec = D.role_vectors(df.role_key.dropna())
    V = np.stack([vec.get(k, np.zeros(384, dtype=np.float32)) for k in df.role_key.fillna("")])
    return df, top, V  # type: ignore[return-value]


def metrics(y_log: np.ndarray, p_log: np.ndarray) -> dict:
    y, p = np.exp(y_log), np.exp(p_log)
    return {"mae_usd": round(float(mean_absolute_error(y, p))), "rmse_usd": round(float(np.sqrt(mean_squared_error(y, p)))),
            "r2_usd": round(float(r2_score(y, p)), 3), "r2_log": round(float(r2_score(y_log, p_log)), 3), "mae_log": round(float(mean_absolute_error(y_log, p_log)), 3)}


def main() -> None:
    track.start("salary_us_usd")
    df, top, V = build()
    side = D.group_split(df.employer_key, SEED)
    tr, va, te = side == 0, side == 1, side == 2
    y = np.log(df.yearly.to_numpy())
    print(f"{len(df)} ads, {df.employer_key.nunique()} employers; train {tr.sum()} val {va.sum()} test {te.sum()} (employers never shared)")
    pca = PCA(24, random_state=SEED).fit(V[tr]); T = pca.transform(V)
    tcols = [f"title_vec_{i}" for i in range(24)]
    X = pd.concat([df[CATS + ["n_skills"] + top].reset_index(drop=True), pd.DataFrame(T, columns=tcols)], axis=1)
    for c in CATS: X[c] = X[c].astype("category")
    out: dict = {"ads": len(df), "employers": int(df.employer_key.nunique()), "split": {"train": int(tr.sum()), "validation": int(va.sum()), "test": int(te.sum())}, "models": {}}
    runs = {}

    def log(name, params, res, extra=None):
        with mlflow.start_run(run_name=name):
            mlflow.log_params(params); mlflow.log_metrics({k: v for k, v in res.items() if isinstance(v, (int, float))})
            runs[name] = mlflow.active_run().info.run_id
        out["models"][name] = {**res, **(extra or {})}
        print(name, res, flush=True)

    # 1. baselines
    med = float(np.median(y[tr])); log("median baseline", {}, metrics(y[te], np.full(te.sum(), med)))
    g = pd.DataFrame({"f": df.job_field, "l": df.job_level, "y": y})[tr].groupby(["f", "l"]).y.median()
    gf = pd.DataFrame({"f": df.job_field, "y": y})[tr].groupby("f").y.median()
    gp = np.array([g.get((f, l), gf.get(f, med)) for f, l in zip(df.job_field[te], df.job_level[te])])
    log("median by field and level", {}, metrics(y[te], gp))
    # 2. linear and forest
    num = ["n_skills"] + top + tcols
    pre = ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore", min_frequency=20), CATS), ("n", StandardScaler(), num)])
    for name, est in (("ridge", Ridge(alpha=30.0)), ("random forest", RandomForestRegressor(300, min_samples_leaf=5, max_features=0.3, n_jobs=-1, random_state=SEED))):
        pipe = Pipeline([("pre", pre), ("m", est)]).fit(X[tr], y[tr])
        log(name, {"alpha": 30} if name == "ridge" else {"trees": 300, "min_leaf": 5}, metrics(y[te], pipe.predict(X[te])))
    # 3. LightGBM tuned with Optuna on the validation employers
    def fit(params, q=None):
        return lgb.LGBMRegressor(objective="quantile" if q else "regression_l1", alpha=q or 0.5, n_estimators=2000, verbose=-1, random_state=SEED, **params)

    def objective(t):
        p = {"learning_rate": t.suggest_float("learning_rate", 0.02, 0.15, log=True), "num_leaves": t.suggest_int("num_leaves", 8, 64), "min_child_samples": t.suggest_int("min_child_samples", 10, 80),
             "subsample": t.suggest_float("subsample", 0.6, 1.0), "subsample_freq": 1, "colsample_bytree": t.suggest_float("colsample_bytree", 0.3, 1.0), "reg_lambda": t.suggest_float("reg_lambda", 1e-3, 30, log=True)}
        m = fit(p).fit(X[tr], y[tr], eval_set=[(X[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
        return float(mean_absolute_error(y[va], m.predict(X[va])))
    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=SEED)); study.optimize(objective, n_trials=40)
    best = study.best_params | {"subsample_freq": 1}
    m = fit(best).fit(X[tr], y[tr], eval_set=[(X[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
    n_best = int(m.best_iteration_ or 200)
    log("lightgbm (tuned, 40 Optuna trials)", best | {"trees": n_best}, metrics(y[te], m.predict(X[te])))
    # 3b. XGBoost and CatBoost, each tuned the same way (20 Optuna trials on the validation employers)
    import xgboost as xgb
    from catboost import CatBoostRegressor

    def xgb_obj(t):
        p = {"learning_rate": t.suggest_float("learning_rate", 0.02, 0.15, log=True), "max_depth": t.suggest_int("max_depth", 3, 9), "min_child_weight": t.suggest_int("min_child_weight", 1, 30),
             "subsample": t.suggest_float("subsample", 0.6, 1.0), "colsample_bytree": t.suggest_float("colsample_bytree", 0.3, 1.0), "reg_lambda": t.suggest_float("reg_lambda", 1e-3, 30, log=True)}
        mm = xgb.XGBRegressor(objective="reg:absoluteerror", n_estimators=2000, early_stopping_rounds=50, enable_categorical=True, tree_method="hist", random_state=SEED, **p)
        mm.fit(X[tr], y[tr], eval_set=[(X[va], y[va])], verbose=False)
        return float(mean_absolute_error(y[va], mm.predict(X[va])))
    sx = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=SEED)); sx.optimize(xgb_obj, n_trials=20)
    mx = xgb.XGBRegressor(objective="reg:absoluteerror", n_estimators=2000, early_stopping_rounds=50, enable_categorical=True, tree_method="hist", random_state=SEED, **sx.best_params)
    mx.fit(X[tr], y[tr], eval_set=[(X[va], y[va])], verbose=False)
    log("xgboost (tuned, 20 Optuna trials)", sx.best_params | {"trees": int(mx.best_iteration + 1)}, metrics(y[te], mx.predict(X[te])))
    Xc = X.copy()
    for c in CATS: Xc[c] = Xc[c].astype(str)

    def cat_obj(t):
        p = {"learning_rate": t.suggest_float("learning_rate", 0.03, 0.2, log=True), "depth": t.suggest_int("depth", 4, 8), "l2_leaf_reg": t.suggest_float("l2_leaf_reg", 1, 30, log=True)}
        mm = CatBoostRegressor(loss_function="MAE", iterations=1500, early_stopping_rounds=50, cat_features=CATS, random_seed=SEED, verbose=0, thread_count=4, **p)
        mm.fit(Xc[tr], y[tr], eval_set=(Xc[va], y[va]))
        return float(mean_absolute_error(y[va], mm.predict(Xc[va])))
    sc_ = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=SEED)); sc_.optimize(cat_obj, n_trials=15)
    mc = CatBoostRegressor(loss_function="MAE", iterations=1500, early_stopping_rounds=50, cat_features=CATS, random_seed=SEED, verbose=0, thread_count=4, **sc_.best_params)
    mc.fit(Xc[tr], y[tr], eval_set=(Xc[va], y[va]))
    log("catboost (tuned, 15 Optuna trials)", sc_.best_params | {"trees": int(mc.get_best_iteration() + 1)}, metrics(y[te], mc.predict(Xc[te])))
    # 4. interval: quantile LightGBM 10% and 90% (80% interval), then calibrated on the validation employers
    qm = {q: fit(best, q).set_params(n_estimators=n_best).fit(X[tr], y[tr]) for q in (0.1, 0.9)}
    lo_v, hi_v = qm[0.1].predict(X[va]), qm[0.9].predict(X[va]); lo_t, hi_t = qm[0.1].predict(X[te]), qm[0.9].predict(X[te])
    cover = lambda lo, hi, yy: float(np.mean((yy >= lo) & (yy <= hi)))  # noqa: E731
    score = np.maximum(lo_v - y[va], y[va] - hi_v); k = int(np.ceil((len(score) + 1) * 0.8)); adj = float(np.sort(score)[min(k, len(score)) - 1])
    out["interval_80"] = {"raw_coverage_test": round(cover(lo_t, hi_t, y[te]), 3), "calibrated_coverage_test": round(cover(lo_t - adj, hi_t + adj, y[te]), 3), "calibration_widening_log": round(adj, 3),
                          "median_width_ratio_calibrated": round(float(np.median(np.exp(hi_t + adj - (lo_t - adj)))), 2), "target": 0.8}
    print(out["interval_80"])
    # 5. linear quantile regression (median) on the same features
    Xq = pre.fit_transform(X[tr]); qr = QuantileRegressor(quantile=0.5, alpha=0.001, solver="highs").fit(Xq, y[tr])
    log("linear quantile regression (median)", {"alpha": 0.001}, metrics(y[te], qr.predict(pre.transform(X[te]))))
    # 6. when to stay silent
    pm = m.predict(X[te]); lo_c, hi_c = lo_t - adj, hi_t + adj
    seen_f = df.job_field[tr].value_counts(); seen_s = df.us_state[tr].value_counts()
    ok = (df.job_field[te].map(seen_f).fillna(0).to_numpy() >= 30) & (df.us_state[te].map(seen_s).fillna(0).to_numpy() >= 30) & (np.exp(hi_c - lo_c) <= 3.0) & (df.job_field[te].to_numpy() != "Not classified")
    ae = np.abs(np.exp(pm) - np.exp(y[te]))
    out["suppression"] = {"rule": "job field and state each seen in >= 30 training ads, field known, calibrated interval no wider than 3 times its low end",
                          "share_shown": round(float(ok.mean()), 3), "mae_usd_shown": round(float(ae[ok].mean())) if ok.any() else None, "mae_usd_suppressed": round(float(ae[~ok].mean())) if (~ok).any() else None,
                          "coverage_shown": round(cover(lo_c[ok], hi_c[ok], y[te][ok]), 3) if ok.any() else None}
    # 7. what the model uses
    pi = permutation_importance(m, X[te], y[te], n_repeats=5, random_state=SEED, scoring="neg_mean_absolute_error")
    order = np.argsort(-pi.importances_mean)[:15]
    out["permutation_importance_top15"] = [{"feature": X.columns[i], "mae_log_increase": round(float(pi.importances_mean[i]), 4)} for i in order]
    try:
        import shap
        sv = shap.TreeExplainer(m).shap_values(X[te].sample(min(1500, te.sum()), random_state=SEED))
        mean_abs = np.abs(sv).mean(axis=0); o = np.argsort(-mean_abs)[:15]
        out["shap_top15"] = [{"feature": X.columns[i], "mean_abs_log_effect": round(float(mean_abs[i]), 4)} for i in o]
    except Exception as e:  # noqa: BLE001
        out["shap_top15"] = f"not computed: {e}"
    # 8. error by group
    e_log = np.abs(pm - y[te]); t = df[te].assign(e=e_log)
    out["error_by_field_test"] = {k: {"ads": int(n), "mae_log": round(float(v), 3)} for k, (n, v) in t.groupby("job_field").e.agg(["size", "mean"]).iterrows() if n >= 30}
    out["disclosure_bias"] = disclosure(df)
    # 9. keep the model: refit on train+validation, register
    final = fit(best).set_params(n_estimators=n_best).fit(X[tr | va], y[tr | va])
    q10 = fit(best, 0.1).set_params(n_estimators=n_best).fit(X[tr | va], y[tr | va]); q90 = fit(best, 0.9).set_params(n_estimators=n_best).fit(X[tr | va], y[tr | va])
    d = ROOT / "data/ml/salary"; d.mkdir(parents=True, exist_ok=True)
    joblib.dump({"median": final, "q10": q10, "q90": q90, "widen_log": adj, "pca": pca, "columns": list(X.columns), "categories": {c: list(X[c].cat.categories) for c in CATS}, "skills": top,
                 "seen_field": df.job_field[tr | va].value_counts().to_dict(), "seen_state": df.us_state[tr | va].value_counts().to_dict(), "max_width_ratio": 3.0, "min_seen": 30,
                 "trained_on": "US ads with stated USD pay, employer-written text, repeats counted once"}, d / "model.joblib")
    with mlflow.start_run(run_name="lightgbm final (train+validation)"):
        mlflow.log_params(best | {"trees": n_best}); mlflow.log_metrics({"test_mae_usd_before_refit": out["models"]["lightgbm (tuned, 40 Optuna trials)"]["mae_usd"]})
        mlflow.log_artifact(str(d / "model.joblib")); mlflow.log_dict(out, "salary_eval.json")
        run = mlflow.active_run().info
    try:
        track.register("salary_us_usd", run.run_id, run.artifact_uri + "/model.joblib")
        out["registered_model"] = "salary_us_usd"
    except Exception as e:  # noqa: BLE001
        out["registered_model"] = f"not registered: {e}"
    (ROOT / "reports/ml").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports/ml/salary_eval.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("written reports/ml/salary_eval.json")


def disclosure(df: pd.DataFrame) -> dict:
    """Who states pay? All US employer-written ads against the ones in the pay set, by field, level, state."""
    with connect() as c:
        rows = c.execute("""SELECT tf.job_field, tf.job_level, f.location_raw, a.ad_key IS NOT NULL AS has_pay
            FROM wh.fact_job_ads f JOIN wh.dim_country k USING (country_key) JOIN wh.title_features tf ON tf.title = f.title
            LEFT JOIN marts.mart_pay_ads a ON a.ad_key = f.ad_key AND a.is_plausible AND a.currency = 'USD'
            WHERE k.name = 'United States' AND f.record_type <> 'ai_profile' AND f.text_origin = 'employer' AND random() < 0.25""").fetchall()
    a = pd.DataFrame(rows, columns=["job_field", "job_level", "loc", "has_pay"]); a["us_state"] = a["loc"].map(D.us_state)
    res = {"sample_us_ads": len(a), "share_with_pay": round(float(a.has_pay.mean()), 4)}
    for col in ("job_field", "job_level"):
        t = a.groupby(col).has_pay.agg(["size", "mean"]); res[f"share_with_pay_by_{col}"] = {k: round(float(v["mean"]), 3) for k, v in t[t["size"] >= 200].iterrows()}
    t = a.groupby("us_state").has_pay.agg(["size", "mean"]); t = t[t["size"] >= 500].sort_values("mean", ascending=False)
    res["share_with_pay_by_state_top"] = {k: round(float(v["mean"]), 3) for k, v in t.head(8).iterrows()}; res["share_with_pay_by_state_bottom"] = {k: round(float(v["mean"]), 3) for k, v in t.tail(8).iterrows()}
    return res


if __name__ == "__main__":
    sys.exit(main())
