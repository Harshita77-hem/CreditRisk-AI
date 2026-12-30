"""Retrain with monotonic constraints. Run: python train.py"""
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (brier_score_loss, confusion_matrix, f1_score, precision_recall_curve,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

df = pd.read_csv("credit_risk_dataset.csv").drop_duplicates()
df = df[df.person_age.between(18, 100) & df.person_emp_length.between(0, 60)]
df = df[(df.person_emp_length <= df.person_age - 18) & (df.loan_amnt > 0)].copy()
# same ratio formula as the API
df["loan_percent_income"] = df.loan_amnt / df.person_income

X, y = df.drop(columns="loan_status"), df.loan_status
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

# reuse the tuned pipeline, adding only the constraints
pipe = clone(joblib.load("old_model.pkl").calibrated_classifiers_[0].estimator)
# +1: risk cannot fall as the value rises, -1: cannot rise, 0: free
rules = {"person_income": -1, "person_emp_length": -1, "loan_amnt": 1,
         "loan_int_rate": 1, "loan_percent_income": 1}
names = pipe[:-1].fit(X_train).get_feature_names_out()
pipe[-1].set_params(monotone_constraints=tuple(rules.get(n.split("__")[1], 0) for n in names))

model = CalibratedClassifierCV(pipe, method="sigmoid", cv=5)

# threshold comes from out-of-fold TRAINING predictions, never from the test set
folds = StratifiedKFold(5, shuffle=True, random_state=42)
oof = cross_val_predict(model, X_train, y_train, cv=folds, method="predict_proba")[:, 1]
precision, recall, thresholds = precision_recall_curve(y_train, oof)
f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
threshold = float(thresholds[np.argmax(f1[:-1])])

model.fit(X_train, y_train)
p = model.predict_proba(X_test)[:, 1]
h = p >= threshold
print("threshold", threshold)
print("auc", roc_auc_score(y_test, p), "precision", precision_score(y_test, h),
      "recall", recall_score(y_test, h), "f1", f1_score(y_test, h),
      "accuracy", (h == y_test).mean(), "brier", brier_score_loss(y_test, p))
print(confusion_matrix(y_test, h))

joblib.dump(model, "credit_risk_model.pkl")
joblib.dump(threshold, "best_threshold.pkl")
