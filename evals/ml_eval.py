from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "ml_training" / "transaction.csv"
MODEL_PATH = ROOT / "ml_training" / "artifacts" / "aml_xgb_model.joblib"


def evaluate_model() -> None:
    use_cols = [
        "type",
        "amount",
        "oldbalanceOrg",
        "newbalanceOrig",
        "oldbalanceDest",
        "newbalanceDest",
        "isFraud",
    ]
    df = pd.read_csv(CSV_PATH, usecols=use_cols)
    df = df.rename(
        columns={
            "type": "txn_type",
            "oldbalanceOrg": "old_balance_orig",
            "newbalanceOrig": "new_balance_orig",
            "oldbalanceDest": "old_balance_dest",
            "newbalanceDest": "new_balance_dest",
            "isFraud": "is_fraud",
        }
    )

    df["is_transfer_or_cash_out"] = df["txn_type"].isin(["TRANSFER", "CASH_OUT"]).astype(int)
    df["amount_to_balance_ratio"] = df["amount"] / (df["old_balance_orig"] + 1.0)
    df["balance_drain_pct"] = (df["old_balance_orig"] - df["new_balance_orig"]) / (df["old_balance_orig"] + 1.0)
    df["dest_balance_pct"] = (df["new_balance_dest"] - df["old_balance_dest"]) / (df["old_balance_dest"] + 1.0)

    bundle = joblib.load(MODEL_PATH)
    feature_cols = bundle["features"]
    calibrated_model = bundle["calibrated_model"]

    X = df[feature_cols]
    y = df["is_fraud"]

    _, X_test, _, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    y_prob = calibrated_model.predict_proba(X_test)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)

    roc_auc = roc_auc_score(y_test, y_prob)
    pr_auc = average_precision_score(y_test, y_prob)
    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, pos_label=1, zero_division=0)
    rec = recall_score(y_test, y_pred, pos_label=1, zero_division=0)
    f1 = f1_score(y_test, y_pred, pos_label=1, zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()

    print("=== FinSentinel XGBoost AML Model Evaluation (Holdout Test Split) ===")
    print(f"Test Rows      : {len(y_test):,} (Fraud: {int(y_test.sum()):,})")
    print(f"ROC-AUC        : {roc_auc:.4f}")
    print(f"PR-AUC         : {pr_auc:.4f}")
    print(f"Accuracy       : {acc:.6f} ({acc * 100:.4f}%)")
    print(f"Precision (1)  : {prec:.4f} ({prec * 100:.2f}%)")
    print(f"Recall    (1)  : {rec:.4f} ({rec * 100:.2f}%)")
    print(f"F1-Score  (1)  : {f1:.4f} ({f1 * 100:.2f}%)")
    print(f"Confusion Mat  : TN={tn:,} | FP={fp:,} | FN={fn:,} | TP={tp:,}")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, target_names=["Legitimate (0)", "Fraud (1)"], digits=4))


if __name__ == "__main__":
    evaluate_model()
