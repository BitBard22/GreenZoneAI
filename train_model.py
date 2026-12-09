from pathlib import Path
import pandas as pd
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

BASE = Path(__file__).parent
df = pd.read_csv(BASE / "data" / "site_suitability.csv")
features = ["site_type","usable_area_m2","temperature_c","aqi","water_availability"]
target = "suitability_label"
if not set(features+[target]).issubset(df.columns):
    raise ValueError("Check required columns in site_suitability.csv")
if df[target].nunique() < 2:
    raise ValueError("Need at least two suitability classes.")

X, y = df[features], df[target]
prep = ColumnTransformer([
    ("categorical", OneHotEncoder(handle_unknown="ignore"), ["site_type","water_availability"]),
    ("numeric", "passthrough", ["usable_area_m2","temperature_c","aqi"])
])
model = Pipeline([("prep",prep),("rf",RandomForestClassifier(n_estimators=100,random_state=42,class_weight="balanced"))])
stratify = y if len(df) >= 20 and y.value_counts().min() >= 2 else None
X_train,X_test,y_train,y_test = train_test_split(X,y,test_size=0.25,random_state=42,stratify=stratify)
model.fit(X_train,y_train)
pred = model.predict(X_test)
print("Held-out accuracy (demo labels are not scientifically valid):", round(accuracy_score(y_test,pred),3))
print(classification_report(y_test,pred,zero_division=0))
joblib.dump(model, BASE/"model.joblib")
print("Saved model.joblib. Replace demonstration labels with credible labelled data before real-world claims.")
