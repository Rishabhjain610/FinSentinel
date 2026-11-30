from pathlib import Path#folders banata hai and files ke paths ko manage karta hai

import joblib #trained ml model ko ek.joblib file mein save aur load karne ke liye
import numpy as np #numerical operations ke liye
import pandas as pd #data manipulation ke liye excel csv ke liye dataframe

from sklearn.calibration import CalibratedClassifierCV #XGBoost ke output ko probability mein convert karne ke liye 0 to 1


from sklearn.frozen import FrozenEstimator #XGBoost model ko freeze karne ke liye taaki future mein retraining na ho

from sklearn.metrics import roc_auc_score

from sklearn.model_selection import train_test_split

from xgboost import XGBClassifier #XGBoost model ke liye

csv_path = Path(__file__).parent / "transaction.csv" #transactions.csv ka path

use_cols=[
    "type",
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
    "isFraud"
]
df=pd.read_csv(csv_path, usecols=use_cols) #transactions.csv ko read karke dataframe mein convert kar diya

df=df.rename(columns={
    "type":"txn_type",
    "oldbalanceOrg":"old_balance_orig",
    "newbalanceOrig":"new_balance_orig",
    "oldbalanceDest":"old_balance_dest",
    "newbalanceDest":"new_balance_dest",
    "isFraud":"is_fraud",
})

##feature engineering raw columns se fraud pakadne wale signals nikalne hai

##ml transfer nahi samjahta toh transfer/cash_out ko 1 aur baaki ko 0 banaya 
df["is_transfer_or_cash_out"]=df["txn_type"].isin(["TRANSFER","CASH_OUT"]).astype(int)

##sender ke balance ke mukable kitna bada amount bheja +1 zero divison error se bachne ke liye
##ratio of kitna hai and kitna send kiya
df["amount_to_balance_ratio"]=df["amount"]/(df["old_balance_orig"]+1.0)
##sender ka account kitna khali hua
df["balance_drain_pct"]=(df["old_balance_orig"]-df["new_balance_orig"])/(df["old_balance_orig"]+1.0)
##receiver ke account ka balance kitna badha
df["dest_balance_pct"]=(df["new_balance_dest"]-df["old_balance_dest"])/(df["old_balance_dest"]+1.0)
##exacr 9 features ki list -fastapi ka scorer.py bhi isi exact order mein feature banayega

feature_cols=[
    
    "amount",
    "old_balance_orig",
    "new_balance_orig",
    "old_balance_dest",
    "new_balance_dest",
    "is_transfer_or_cash_out",
    "amount_to_balance_ratio",
    "balance_drain_pct",
    "dest_balance_pct"
    
]

X=df[feature_cols] #XGBoost ke liye features
y=df["is_fraud"] #XGBoost ke liye target variable
print(f"Loaded {len(df)} transactions from {csv_path}. Fraudulent transactions: {y.sum()} ")

X_train,X_test,y_train,y_test=train_test_split(X,y,test_size=0.2,random_state=42,stratify=y) #train test split 80-20 strategy with stratification on target variable


##fraud ratio paysim ka data hai usme fraud kam hai agar aesa hua toh model 99.8% sahi he bolegea toh hum fraud ratio nikalenge matlab total sahi transactions upon kitne hai fraud 

##fraud y_train =1 se fraud milenge usko total ke length se minus karnge  diveided by fraud no

fraud_ratio=(len(y_train)-y_train.sum())/max(y_train.sum(),1) #fraud ratio calculate kiya 1 isliye taki 0 na rahe denominator mein


base_xgb=XGBClassifier(
    n_estimators=100,##100 se 100 trees banayega
    max_depth=4,## max depth 4 rakha taaki overfitting na ho
    learning_rate=0.1,##har tree ka contribution 0.1 rakha taaki model stable ho mtlab 10% step se sudhrega
    scale_pos_weight=fraud_ratio, #imbalance data ke liye fraud ratio ka use kiya
    tree_method="hist",##histogram based tree method use kiya taaki fast ho
    device="cuda",
    eval_metric="logloss",##log loss metric use kiya taaki probability output mile
    random_state=42,
    
)
base_xgb.fit(X_train,y_train)

calibrated_model=CalibratedClassifierCV(FrozenEstimator(base_xgb),method="sigmoid")##isotonic regression se probability output ko calibrate kiya
calibrated_model.fit(X_test,y_test)##test data se calibrate kiya



train_preds = calibrated_model.predict_proba(X_train)[:, 1]
test_preds = calibrated_model.predict_proba(X_test)[:, 1]
print(f"Train ROC-AUC: {roc_auc_score(y_train, train_preds):.4f}")
print(f"Test  ROC-AUC: {roc_auc_score(y_test, test_preds):.4f}")
# Test data (X_test) par calibrated_model se predictions nikal rahe hain
# Example: predict_proba(X_test) aisa 2D array deta hai: [[0.98, 0.02], [0.11, 0.89]]
# [:, 1] har row ka index 1 (fraud prob) uthata hai -> result: [0.02, 0.89]
preds = calibrated_model.predict_proba(X_test)[:, 1]

# roc_auc_score(y_test, preds): asli labels [0, 1] ko predicted scores [0.02, 0.89] se compare karta hai
# Example: agar score 0.9942381 aaya toh :.4f usse "0.9942" print karega (1.0 = best, 0.5 = random)
print(f"ROC-AUC Score: {roc_auc_score(y_test, preds):.4f}")

# Path(__file__).parent = "ml_training" folder; / "artifacts" banata hai "ml_training/artifacts"
out_dir = Path(__file__).parent / "artifacts"

# Folder disk par create karta hai:
# - parents=True: agar parent folder missing ho toh woh bhi bana de
# - exist_ok=True: agar "ml_training/artifacts" pehle se bana ho toh FileExistsError mat do
out_dir.mkdir(parents=True, exist_ok=True)

# Final saved model file path: "ml_training/artifacts/aml_xgb_model.joblib"
out_path = out_dir / "aml_xgb_model.joblib"

# joblib.dump(): trained model ko disk par freeze karta hai taaki FastAPI 10ms mein load kar sake
# Example: dictionary ke 3 parts:
# 1. "calibrated_model" -> FastAPI mein risk_score (jaise 0.89) dene ke liye
# 2. "base_xgb"         -> SHAP TreeExplainer ke liye (e.g. amount_to_balance_ratio: +0.42)
# 3. "features"         -> Exact column order ["amount", "old_balance_orig", ...] lock rakhne ke liye
joblib.dump(
    {
        "calibrated_model": calibrated_model,
        "base_xgb": base_xgb,
        "features": feature_cols,
    },
    out_path,
)

# Confirmation message terminal mein print hoga
print(f"Saved model to {out_path}")