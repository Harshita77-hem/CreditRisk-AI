# CreditAI

**Know the risk before the loan is made.**

A credit risk app that uses a calibrated XGBoost model to estimate loan default probability, then shows how that estimate moves under what-if changes and financial stress.

`Python` · `FastAPI` · `scikit-learn` · `XGBoost` · `pandas` · `Vanilla JS`

> **Demo project.** CreditAI is not a bank, lender or credit bureau. Results are model estimates for demonstration and decision-support only.

---

## Table of contents

1. [The problem](#the-problem)
2. [What the app does](#what-the-app-does)
3. [How it works](#how-it-works)
4. [Dashboard sections explained](#dashboard-sections-explained)
5. [Scenario definitions](#scenario-definitions)
6. [Input fields](#input-fields)
7. [Model and results](#model-and-results)
8. [API](#api)
9. [Project structure](#project-structure)
10. [Run locally](#run-locally)
11. [Deploy on Render](#deploy-on-render)
12. [Configuration notes](#configuration-notes)
13. [Known limitations](#known-limitations)
14. [Disclaimer](#disclaimer)

---

## The problem

A lender deciding on a loan needs to know how likely the borrower is to default. A single probability is useful, but it leaves three questions open:

1. **Is this applicant a default risk?** (current risk)
2. **How does the estimate change if a detail of the profile changes?** (what-if analysis)
3. **Would the applicant still be safe if their finances got worse?** (stress testing)

CreditAI answers all three from one form, using one trained model.

## What the app does

- Scores an applicant with a pre-trained ML classifier and compares the default probability with a saved decision threshold.
- Re-scores the same applicant under 8 hypothetical what-if changes.
- Re-scores them under 4 adverse stress scenarios plus 1 combined stress scenario.
- Summarises everything in one decision dashboard.
- Calculates loan-to-income automatically and warns when the profile looks unusual.

The frontend only collects inputs and displays results. **All risk calculations happen in the backend.** JavaScript only calculates loan-to-income for display, and the backend recalculates it.

## How it works

```text
Browser (HTML/CSS/JS)  ──POST /risk-analysis──▶  FastAPI  ──▶  credit_risk_model.pkl
        ▲                                                  │  best_threshold.pkl
        └────────── JSON: prediction, what-if,  ◀──────────┘
                     stress tests, decision summary
```

1. The user fills in 10 applicant, loan and credit-history fields. Loan-to-income, the 11th model feature, is calculated.
2. The backend recalculates `loan_percent_income = loan_amnt / person_income` so it can never be inconsistent.
3. The model returns the default probability for the applicant.
4. For every scenario the backend changes the relevant fields, **recalculates the loan-to-income ratio again**, and re-scores with the same model.
5. The frontend renders the returned values as a gauge, bars and cards.

## Dashboard sections explained

| Section | What it shows | Question it answers |
|---|---|---|
| **Current Risk** | Animated gauge with the default probability, the decision threshold marker, the risk band and the predicted class | How risky is this applicant right now? |
| **Applicant Summary** | Income, loan amount, rate, loan-to-income (×), grade, intent, employment, credit history, previous default | Which profile was scored? |
| **What-If Risk Analysis** | Eight single-change scenarios with the resulting risk and the change in percentage points (pp). Highlights the largest increase and largest reduction | Which changes move the model's estimate most? |
| **Financial Stress Testing** | Four adverse scenarios as bars against the threshold line, plus a **Combined Stress Scenario** card | Does the estimate stay acceptable if finances worsen? |
| **Risk Decision Dashboard** | Current decision, risk band, what drives the risk, and stress exposure in one view | What is the overall picture? |

**Risk band vs predicted class.** These are separate:

- *Risk band* comes from the probability alone: below 10% Low, below 30% Moderate, below 60% High, otherwise Very High.
- *Predicted class* comes from the saved threshold: probability at or above the threshold is **Predicted Default**, otherwise **Predicted Non-Default**.

So an applicant can sit in the High Risk band and still be Predicted Non-Default if the threshold is higher.

## Scenario definitions

**What-If (counterfactual), one change at a time**

| Scenario | Change |
|---|---|
| Loan Amount +10% / +20% | `loan_amnt` × 1.10 / × 1.20 |
| Income +10% / +20% | `person_income` × 1.10 / × 1.20 |
| Interest Rate +1% / +2% | `loan_int_rate` + 1 / + 2 |
| Employment −1 / −2 years | `person_emp_length` − 1 / − 2 (minimum 0) |

**Stress tests**

| Scenario | Change |
|---|---|
| Income −10% / −20% | `person_income` × 0.90 / × 0.80 |
| Interest Rate +2% | `loan_int_rate` + 2 |
| Loan Amount +10% | `loan_amnt` × 1.10 |
| **Combined stress** | Income −20%, interest rate +2, loan amount +10% together |

These are model-based what-ifs. They do **not** claim that a change causes default.

## Input fields

| Field | Description |
|---|---|
| `person_age` | Age in years |
| `person_income` | Annual income (must be > 0) |
| `person_home_ownership` | RENT, OWN, MORTGAGE, OTHER |
| `person_emp_length` | Years of employment |
| `loan_intent` | PERSONAL, EDUCATION, MEDICAL, VENTURE, HOMEIMPROVEMENT, DEBTCONSOLIDATION |
| `loan_grade` | A to G |
| `loan_amnt` | Loan amount |
| `loan_int_rate` | Interest rate (%) |
| `loan_percent_income` | **Automatic**: `loan_amnt / person_income`, shown as e.g. `0.22×`; read-only |
| `cb_person_default_on_file` | Y or N |
| `cb_person_cred_hist_length` | Credit history length in years |

If the loan-to-income ratio exceeds 1×, the UI warns that the profile may be outside typical training patterns and results may be less reliable.

## Model and results

**Data:** `credit_risk_dataset.csv` has 32,581 rows and 12 columns (11 features and the target `loan_status`, where 1 means default). After removing duplicates and unrealistic values, 23,742 rows remain. About 22% of the original rows are defaults.

**Training** (exploration in `loan_cleaned.ipynb`, final model built by `train.py`): stratified 80/20 split; median imputation and one-hot encoding inside a scikit-learn pipeline; four algorithms compared and tuned; class imbalance handled with class weights; the final XGBoost model calibrated with sigmoid calibration (5 folds). `train.py` adds monotonic constraints (higher income or employment length cannot raise risk; higher loan amount, interest rate or loan-to-income cannot lower it) and selects the decision threshold using out-of-fold training predictions.

**Tuned models on the test set (threshold 0.5, before calibration and monotonic constraints, from the notebook)**

| Model | Precision | Recall | F1 |
|---|---|---|---|
| Logistic Regression | 0.59 | 0.81 | 0.68 |
| AdaBoost | 0.83 | 0.69 | 0.75 |
| **XGBoost** | 0.86 | 0.81 | 0.83 |
| Random Forest | 0.95 | 0.75 | 0.84 |

XGBoost was chosen over Random Forest for its higher recall (fewer missed defaulters), with a very close F1.

**Final calibrated model (threshold 0.7216, 4,749 test rows)**

| ROC-AUC | Precision | Recall | F1 | Accuracy | Brier score |
|---|---|---|---|---|---|
| 0.933 | 0.966 | 0.743 | 0.840 | 0.936 | 0.061 |

| | Predicted Non-Default | Predicted Default |
|---|---|---|
| **Actual Non-Default** | 3,647 | 28 |
| **Actual Default** | 276 | 798 |

Monotonic constraints encourage the model to behave consistently with the specified feature directions. These metrics are from the held-out test set; the threshold was selected using out-of-fold training predictions.

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/risk-analysis` | Full analysis (used by the dashboard), values in percent |
| `POST` | `/predict` | Basic prediction only, probability from 0 to 1 |
| `GET` | `/` | Health message |

Interactive API docs are available at `/docs`. Both `POST` endpoints expect all 11 fields. The server overwrites `loan_percent_income` with its own calculation.

`/risk-analysis` returns `prediction`, `counterfactual`, `stress_testing` and `decision_summary`. Scenario entries contain `scenario`, `risk` (%, 2 decimals) and `risk_change` (percentage points, 4 decimals).

## Project structure

```text
CreditRisk-AI/
├── main.py                   # FastAPI backend
├── index.html                # page and form
├── script.js                 # API call and result rendering
├── style.css                 # styling
├── train.py                  # model training script
├── loan_cleaned.ipynb         # cleaning, training, evaluation, SHAP
├── credit_risk_dataset.csv   # training data
├── credit_risk_model.pkl     # calibrated model pipeline
├── best_threshold.pkl        # saved decision threshold
├── requirements.txt
├── .python-version
└── README.md
```

## Run locally

```bash
git clone https://github.com/Harshita77-hem/CreditRisk-AI.git
cd CreditRisk-AI

python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Run it from the repo root because the model files are loaded from the project directory.

Open the frontend at:

```text
http://127.0.0.1:8000/app/
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

The saved model and threshold are loaded by the backend. The training script is separate from normal application startup.

## Deploy on Render

**Backend (Web Service)**

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

**Frontend**

The FastAPI application serves the frontend from the project root at `/app/`. Deploy the backend service and use its URL to access the application.

## Configuration notes

- **Python version:** `.python-version` specifies 3.13.
- **Dependencies:** `scikit-learn` is pinned to 1.6.1. `xgboost` is pinned to 3.5.0, the version used to train the saved model.
- **CORS:** all origins are allowed. For production, list only your frontend URL if the frontend is hosted separately.
- **Free-tier cold starts:** Render free services sleep when idle, so the first request can take a while.

## Known limitations

- **Sharp steps:** risk now moves in the expected direction with income, loan amount and interest rate, but a small change can still cause a large jump.
- **Strict cleaning rule:** `person_emp_length <= person_age - 18`, together with the other filters, removes a large share of rows.
- **No fairness check** across groups such as age or home ownership.
- **No authentication, rate limiting, automated tests or monitoring.**

## Disclaimer

CreditAI provides model estimates for demonstration and decision-support purposes only. What-if and stress-test results are hypothetical simulations. They are not causal predictions, financial advice, guaranteed outcomes or lending decisions.