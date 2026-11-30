from pathlib import Path
import joblib
import pandas as pd
import shap

model_path = Path(__file__).resolve().parents[3] / "ml_training" / "artifacts" / "aml_xgb_model.joblib"

model = joblib.load(model_path)

calibrated_model = model["calibrated_model"]
##probability nikalega
base_xgb = model["base_xgb"]
# raw xgboost trees (shap ke liye)
feature = model["features"]
# column names ka order

base_xgb.set_params(device="cpu")
# gpu se cpu mode par switch kiya
explainer = shap.TreeExplainer(base_xgb)  # shap explainer ek baar RAM mein ready kiya


def build_features(txn: dict) -> pd.DataFrame:
    old_orig = txn["old_balance_orig"]  # Sender ka pehle wala balance
    new_orig = txn["new_balance_orig"]  # Sender ka baad wala balance
    old_dest = txn["old_balance_dest"]  # Receiver ka pehle wala balance
    new_dest = txn["new_balance_dest"]  # Receiver ka baad wala balance
    amount = txn["amount"]  # Transaction amount

    row = {
        "amount": amount,
        "old_balance_orig": old_orig,
        "new_balance_orig": new_orig,
        "old_balance_dest": old_dest,
        "new_balance_dest": new_dest,
        # Text ("TRANSFER") ko 1/0 mein badla — bilkul train_xgboost.py jaisa
        "is_transfer_or_cash_out": (
            1 if txn["txn_type"] in ("TRANSFER", "CASH_OUT") else 0
        ),
        # Account balance ka kitna hissa bheja (+1.0 zero division se bachane ke liye)
        "amount_to_balance_ratio": amount / (old_orig + 1.0),
        # Sender ka account kitna % khali hua
        "balance_drain_pct": (old_orig - new_orig) / (old_orig + 1.0),
        # Receiver ke account mein kitna % balance badha
        "dest_balance_pct": (new_dest - old_dest) / (old_dest + 1.0),
    }
    # [row] ko 1-row DataFrame banaya aur [FEATURE_COLS] se exact training order mein sort kiya
    return pd.DataFrame([row])[feature]

def score_transaction(txn: dict) -> tuple[float, list[dict]]:
    x = build_features(txn)

    risk_score = float(calibrated_model.predict_proba(x)[0, 1])  ## 0th row, 1st column = probability of class 1 (fraud)
    shap_vals = explainer.shap_values(x)[0]  ## explainer.shap_values(x) deta hai [[v0, v1, ..., v8]]; [0] se row 0 ke 9 SHAP impacts nikalte hain

    # Har feature ke liye {feature, impact, value} dict banate hain:
    # - "value" (x.iloc[0][col]): is transaction mein us feature ka actual number
    #     Example: ₹1,60,000 mein se ₹1,50,000 bheje -> amount_to_balance_ratio ki value = 0.9375
    # - "impact" (shap_vals[i]): SHAP TreeExplainer batata hai is feature ne risk score ko kitna upar (+) ya neeche (-) push kiya
    #     Example: balance_drain_pct = 0.9375 -> impact = +2.45 (risk badhaya), PAYMENT hota toh impact = -1.50 (risk kam kiya)
    drivers = []
    for i, col in enumerate(feature):
        drivers.append({
            "feature": col,
            "impact": round(float(shap_vals[i]), 4),
            "value": round(float(x.iloc[0][col]), 4),
        })

    # abs(d["impact"]) ke hisaab se descending sort karke top 3 sabse bade reasons nikalte hain [:3]
    top_3 = sorted(drivers, key=lambda d: abs(d["impact"]), reverse=True)[:3]

    return round(risk_score, 4), top_3