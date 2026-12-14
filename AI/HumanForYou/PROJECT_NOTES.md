# HumanForYou Attrition — What the notebook does and why

Companion to `project.ipynb`. One section per step, in notebook order. For each step: **what** it does, **why** (the choice you defend), **what came out**, and the **examiner questions** to be ready for.

- **Goal:** predict which employees will leave in 2016 from their 2015 data, explain why, and turn that into HR actions.
- **ML task:** supervised binary classification. Target `Attrition` (1 = left, 0 = stayed), 16% leavers, so the classes are imbalanced.
- **Project folder:** `AI/HumanForYou/`
  ```
  project.ipynb            the notebook (run it from this folder)
  PROJECT_NOTES.md         this file
  models/                  saved model bundles (.joblib) — teammates' models go here too
  project-data/            the 3 CSVs + in_time.csv / out_time.csv (from in_out_time.zip)
  project-data/demo/       demo CSVs (high_risk, low_risk, overtime_effect, sample_employees)
  app/                     Streamlit web app (reads models/ and project-data/demo/)
  ```
- **Fixed seed:** `RANDOM_STATE = 42` everywhere, so every number is the same each time you run it.

---

## Part 1 — Building the dataset

### Step 1.1 — Load and merge

| What | Why | Result |
|---|---|---|
| Load `general_data`, `employee_survey_data`, `manager_survey_data` | The HR record holds the target; the surveys add satisfaction/involvement | 4,410 rows each |
| Check `EmployeeID` is unique in each file | A duplicate ID would create extra rows during the merge | 0 duplicates |
| **Left join** from `general` on `EmployeeID` | `general` holds the target, so every employee with a target is kept | 4,410 rows before and after, 29 columns |
| `info()` + missing values | Tells us what to encode and what to impute | 5 columns with gaps (below) |
| Share of leavers | Decides how models are judged | 16.1% left |

Missing values: `WorkLifeBalance` 38, `EnvironmentSatisfaction` 25, `JobSatisfaction` 20, `NumCompaniesWorked` 19, `TotalWorkingYears` 9. **Not filled here**: filled inside the pipeline after the split (step 1.6), so the test set can't leak into training.

**Examiner questions**
- *Why a left join?* `general_data` holds the target; every employee with a target must be kept.
- *How do you know the merge is right?* IDs unique in every file, row count unchanged at 4,410.
- *Are the survey gaps a problem?* The survey was optional, and it was filled in at work "in consultation with their managers". So (1) people who skipped it may be the unhappy ones (gaps not random), and (2) the answers given may be biased upwards. Both are limitations.


**Known limitation — repeated profiles (added in step 1.1).** The 4,410 rows are about **1,470 real profiles, each present 3 times** (IDs 1, 1471, 2941 are the same person, etc.). Copies differ only by a few blanked values and their badge times. The team chose to **keep the random stratified split** and treat this as a limitation: copies of a person can sit in both train and test, so models that memorise rows (tree, forest, k-NN) score higher than they would on genuinely new employees. Logistic regression can't memorise individuals, so it's barely affected.
- *If asked "why not split by person?"*: "We identified it and kept the planned split; a group-aware split (all copies on one side) is the fix we'd apply in production, and we read the tree scores with that in mind."

### Step 1.2 — Features from the badge data

The badge files are 4,410 employees × 261 days, too wide to use raw. We summarised each employee into a few interpretable numbers.

| What | Why |
|---|---|
| Rename the unnamed first column to `EmployeeID`, use it as the index, convert cells to date-times | Lines up in/out employee by employee (checked: same employees, same days); date-times can be subtracted |
| Find the **12 days when nobody badged in** (1 Jan, 26 Jan, 1 May, 25 Dec…) and drop them → 249 working days | Company holidays, not absences. *Not required by the brief and doesn't change the model* (same +12 for everyone), but makes `AbsentDays` a true count of personal absences |
| Hours per day = out − in | Raw material; absent days stay NA and are skipped by averages |

| Feature | How | Result | Kept? |
|---|---|---|---|
| `AvgWorkingHours` | Mean daily hours over days present | 5.95–11.03 h, mean 7.7 | Yes |
| `AbsentDays` | Working days with no badge-in | 1–24 days | Yes |
| `OvertimeRatio` | Share of days over 8 h (8 h = `StandardHours`, the contract) | 0–1; median 0.03 but 75th percentile 0.88 → two groups | Yes |
| `AvgArrivalHour` | Mean badge-in time | Everyone 9:56–10:04 (std ≈ 1 minute) | **Dropped**: nearly constant, no signal |

After merging: still 4,410 rows, 0 missing, **32 columns**.

**Examiner questions**
- *Why not use the raw 261 columns?* Too many columns for the rows, and impossible to explain to HR.
- *How did you treat holidays?* A day when nobody came in is a holiday, not an absence, so it was removed before counting.
- *Why 8 hours for overtime?* `StandardHours` = 8 for everyone: it is the contract length.
- *How did you check the features?* Min/max are realistic (6–11 h/day, 1–24 absences), nothing like 0 or 24 h.

### Step 1.3 — Drop useless and sensitive columns

| Column | Why it goes |
|---|---|
| `EmployeeCount` (always 1), `Over18` (always Y), `StandardHours` (always 8) | One value for everyone → zero information (checked in code with `nunique()`) |
| `EmployeeID` | Identifier, not a property of the person; only needed for merging |
| `Gender` | Protected attribute; risk of discriminatory predictions; HR AI is high-risk under the EU AI Act. Team ethics decision |

Kept on purpose: `Age`, `MaritalStatus` (career stage / life situation, plausibly linked to leaving; the model only flags, a human decides).

Result: 32 → **27 columns** (26 features + target).

### Step 1.4 — Target and encoding

| What | Why | Result |
|---|---|---|
| `Attrition`: Yes → 1, No → 0 | Models need a numeric target; 1 = leaver makes leavers the "positive" class, so recall/precision measure how well we catch leavers | 711 leavers, 3,699 stayers (≈ 1 : 5) |
| `BusinessTravel`: Non-Travel 0, Rarely 1, Frequently 2 | Real order → numbers keep it; one-hot would lose the order and add columns | 450 / 3,129 / 831, no NA |
| List remaining text columns | These are nominal (no order); encoded **inside the pipeline** (step 1.6), not now | `Department`, `EducationField`, `JobRole`, `MaritalStatus` |

**Examiner questions**
- *Why one-hot for JobRole but numbers for Education?* JobRole has no order; Education does (1 pre-college → 5 PhD).
- *Why are these two mappings done before the split, but one-hot after?* Fixed mappings learn nothing from the data, so they can't leak. The one-hot encoder learns the categories, so it must be fitted on training data only.

### Step 1.5 — Quick exploratory analysis

| Chart | Why | What it shows |
|---|---|---|
| Attrition count | Class balance decides the evaluation | 16% leavers → accuracy is misleading (always "stays" = 84% and catches nobody); use recall/precision/F1/ROC-AUC + stratified split |
| Attrition **rate** by group | Rates are fair between groups of different sizes | Travel 8% → 15% → **25%**; Single **25.5%** vs Married 12.5% / Divorced 10%; Job role 11% (Manufacturing Director) → **24%** (Research Director); Seniority **35%** in years 0–1 → 8% after 11+ |
| Box plots of hours / overtime by Attrition | Checks the badge features carry signal | Leavers median **8.2 h/day** vs 7.3; median leaver does overtime on **73%** of days vs **1%** |
| Correlation heatmap | Links with the target + redundant pairs | Strongest links: `OvertimeRatio` +0.23, `AvgWorkingHours` +0.20, `TotalWorkingYears` −0.17, `Age` −0.16, `YearsWithCurrManager` −0.16, satisfaction −0.10. Redundant: hours/overtime 0.91, YearsAtCompany/YearsWithCurrManager 0.77, SalaryHike/PerformanceRating 0.77, Age/TotalWorkingYears 0.68 |

Caveats to say out loud:
- These are **associations, not causes** (single employees are also younger and newer; the model has to separate the effects).
- Redundant pairs kept for now (trees cope well); candidates for feature selection in part 4.
- `YearsSinceLastPromotion` is barely linked to leaving (−0.03). Note: the brief defines it as years since the last **pay increase**, not promotion. Don't propose a "promotion" action unless feature importance supports it.

**Examiner questions**
- *Why call 0.23 a strong link?* Each factor explains only part of leaving; the model combines them.
- *Why not drop one of each redundant pair now?* Trees aren't hurt by redundancy; we test removing them in part 4.

### Step 1.6 — Split, then preprocess inside a pipeline

| What | Why | Result |
|---|---|---|
| `X` = all columns except `Attrition`, `y` = `Attrition` | The target must never be an input | X 4,410 × 26 |
| `train_test_split(test_size=0.2, stratify=y, random_state=42)` | **Split first** so nothing from the test set leaks; `stratify` keeps 16% leavers in both sets; fixed seed | Train 3,528, test 882, both 16.1% leavers |
| Column lists | Numeric and text need different preparation | 22 numeric, 4 nominal |
| Numeric → `SimpleImputer(median)` + `StandardScaler` | Median: robust to outliers (skewed income) and keeps survey scores on the 1–4 scale. Scaling: needed by logistic regression, k-NN, SVM; harmless for trees | — |
| Nominal → `SimpleImputer(most_frequent)` + `OneHotEncoder(handle_unknown="ignore")` | One 0/1 column per category; imputer makes it safe for new data; `ignore` = an unseen category won't crash a prediction | — |
| `ColumnTransformer` → `preprocessor` | Sends each column to the right preparation; **one object reused for every model** (fair comparison) | — |
| Test fit on `X_train` only | Check it works: no NaN left, readable names | 26 → **43** columns (22 numeric + 21 one-hot), 0 missing, names like `nominal__JobRole_Research Director` |

**Examiner questions**
- *How did you avoid data leakage?* Split first; imputation, scaling and encoding sit inside a Pipeline fitted on training data only (and again inside each cross-validation fold).
- *Why median, not mean?* Robust to outliers and keeps survey scores valid (1–4).
- *Does a random forest need scaling?* No, trees split on thresholds; scaling is there for the linear and distance-based models.
- *Why `handle_unknown="ignore"`?* So a category never seen in training doesn't break the model in the demo or in production.

**Part 1 complete:** one clean table, a stratified split, and a leakage-safe preprocessor ready for the models.

---

## Part 2 — Choice of algorithms

Each model = `Pipeline([("prep", preprocessor), ("model", ...)])`, all with **default settings** (part 4 improves the best one), same split, same preprocessor → fair comparison.

| Model | Why include it | Weakness |
|---|---|---|
| Dummy (always "stays") | Floor; proves accuracy misleads | Catches nobody |
| Logistic regression | Interpretable baseline; signed coefficients | Straight-line boundary |
| k-NN | Different family (distance-based) | Weak with many one-hot columns |
| Decision tree | Readable rules | Overfits if deep |
| Random forest | Strongest on tabular data; feature importance | Less readable |
| SVM | Fourth family (margin); strong on medium data | No feature importance; slower |

**SVM is not optional in the brief** — the brief names no models. The breakdown doc marked it optional; we included it because it's in the course and cheap to run.

**Not used:** Naive Bayes (assumes independent features — false here), perceptron (no probabilities), neural networks (too little tabular data, black box for HR).

Why the preprocessor is *inside* each pipeline: it's refitted on the training part of every CV fold → no leakage.

## Part 3 — Results and metrics

5-fold **stratified** cross-validation on the **training set only** (test set untouched). Scores on the leavers class. `zero_division=0` so the dummy's precision is 0, not a warning.

| Model | Accuracy | Precision | Recall | F1 (± std) | ROC-AUC |
|---|---|---|---|---|---|
| Random forest | 0.978 | 0.991 | 0.873 | **0.928** ± 0.015 | 0.990 |
| Decision tree | 0.959 | 0.882 | 0.865 | 0.872 ± 0.022 | 0.921 |
| SVM | 0.908 | 0.918 | 0.476 | 0.626 ± 0.043 | 0.922 |
| k-NN | 0.859 | 0.629 | 0.320 | 0.421 ± 0.036 | 0.878 |
| Logistic regression | 0.862 | 0.662 | 0.302 | 0.414 ± 0.034 | 0.823 |
| Dummy | 0.839 | 0 | 0 | 0 | 0.500 |

Reading it:
- Dummy: **84% accuracy, 0 leavers caught** → why we don't use accuracy.
- LogReg / k-NN: catch ~30% of leavers. ROC-AUC much better than recall → they rank leavers fairly well, but at threshold 0.5 with 16% leavers they rarely say "leaves".
- SVM: precise (92%) but misses half.
- Trees far ahead; forest best. Small std → stable ranking.
- **Caution:** tree scores partly inflated by the repeated profiles.

Overfitting (train vs validation F1):

| Model | Train F1 | Val F1 | Gap | Reading |
|---|---|---|---|---|
| Logistic regression | 0.438 | 0.414 | 0.02 | No overfit, but **underfits** (too simple) |
| k-NN | 0.746 | 0.421 | 0.33 | Largest gap (k = 5 leans on few neighbours) |
| Decision tree | 1.000 | 0.872 | 0.13 | Memorised training set — classic overfitting |
| Random forest | 1.000 | 0.928 | 0.07 | Smallest gap of the strong models: averaging trees cancels memorisation |
| SVM | 0.801 | 0.626 | 0.18 | In between |

Bridge to part 4: the forest leads, but recall (0.87) < precision (0.99) — it still misses ~1 leaver in 8 at the default threshold.

**Examiner questions**
- *Why cross-validation instead of the test set?* One split can be lucky; 5 folds give a mean and a spread. The test set is kept for the single final check.
- *Why is logistic regression so weak?* Linear boundary + imbalance at threshold 0.5. Its ROC-AUC (0.82) shows it still ranks reasonably.
- *Isn't 0.99 ROC-AUC suspicious?* Yes — partly the repeated profiles; we say so.
- *Why does the tree score 1.00 on training?* No depth limit: it grows until every leaf is pure, i.e. it memorises.

---

## Part 4 — Improving the model (random forest)

All on the training set with the same 5-fold CV. Goal: **more recall** (catch leavers), precision kept acceptable.

| Step | What | Why |
|---|---|---|
| 4.1 | `class_weight="balanced"` | ~5 stayers per leaver → model leans to "stays". Balanced makes a mistake on a leaver cost ~5× more. One argument, no new rows → no leakage (unlike oversampling) |
| 4.2 | `GridSearchCV`: `n_estimators` [200, 400], `max_depth` [None, 10, 20], `min_samples_leaf` [1, 3, 5] → 18 combos × 5 folds = 90 fits, chosen on **F1** | F1 balances recall and precision. `model__` prefix routes the setting to the pipeline step named `model`. `n_jobs=-1` = all cores, same results |
| 4.3 | `cross_val_predict(..., method="predict_proba")` → `precision_recall_curve` → rule: **recall ≥ 0.90 with the best precision** | Probabilities for employees each fold didn't train on; done on train, **not test**, so the final test stays honest. A written rule makes the threshold reproducible |

Best grid settings: **200 trees, no depth limit, 1 employee per leaf** (the most flexible). Depth 10 or leaf 3–5 drop F1 to ~0.89. Honest reading: the grid rewards memorising, which fits the repeated profiles; on truly new employees a shallower forest might generalise better.

Chosen threshold: **0.435** (instead of 0.5).

| Version | Recall | Precision | F1 | ROC-AUC |
|---|---|---|---|---|
| Random forest, default | 0.873 | 0.991 | 0.928 | 0.990 |
| + class_weight balanced | 0.887 | 0.968 | 0.926 | 0.988 |
| + GridSearchCV | 0.889 | 0.976 | 0.930 | 0.987 |
| + threshold 0.435 | **0.902** | 0.946 | 0.923 | 0.986 |

In people (569 leavers in train): catches ~513 instead of ~497; false alarms ~29 instead of ~5 → **~25 extra conversations for 16 extra leavers caught**. F1 / ROC-AUC barely move: same model ability, different trade-off chosen for HR. The last row is computed on all CV predictions pooled (not fold-averaged), so it can differ slightly.

**Examiner questions**
- *Why class weights rather than oversampling?* No synthetic rows, no leakage risk, one parameter.
- *Why score the grid on F1 and not recall?* Recall alone would reward flagging everyone; F1 keeps precision in check. Recall is then pushed by the threshold, where we control it explicitly.
- *Why 0.90 recall as the target?* HR priority: missing a leaver costs more than a conversation; 0.90 keeps precision ~0.95, so HR's time isn't wasted.
- *Why not tune the threshold on the test set?* Then the test score would no longer be an honest estimate of performance on new data.
- *The gains are small — did part 4 work?* The default was already strong (partly the duplicates). The method is the point: weight the rare class, tune with CV, set the threshold from the business priority.

---

## Part 5 — Final model

**Choice:** tuned random forest (class weights + grid search) at threshold **0.435**. Criteria in order: business fit (recall, precision acceptable) → performance (best CV F1 / ROC-AUC) → explainability (feature importance in part 6; logistic regression kept to show direction).

**The only use of the test set** (882 employees never used for training, tuning or the threshold):

| | Predicted stays | Predicted leaves |
|---|---|---|
| Actually stayed (740) | 740 | 0 |
| Actually left (142) | 3 | 139 |

Recall 0.979, precision 1.000, ROC-AUC 0.995 — **better than CV, which is suspicious.**

**Why (cell in part 5):** 843 of 882 test employees (96%) have a copy of their profile in training (compared on the HR columns that are identical between copies). The forest mostly **recognises** them. On the 39 test employees with no copy: 3 leavers, **0 caught** (tiny sample, but a warning).

**How to say it:** "Our test score overestimates real performance because of the repeated profiles. The method — pipeline, class weights, tuning, threshold from the business priority — is valid; before real use, we'd re-evaluate with a group-aware split so all copies of a person stay on one side."

**Saved for the demo / website:**
- `models/attrition_model.joblib` = `{"model": fitted pipeline, "threshold": 0.435, "columns": [26 input columns]}`. Reload check: identical predictions.
- `project-data/demo/sample_employees.csv` = 10 test employees in the exact input format (no target).
- Input format = `X` **before** the pipeline: text categories as text, `BusinessTravel` as 0/1/2, the 3 badge features (`AvgWorkingHours`, `AbsentDays`, `OvertimeRatio`). Missing values are allowed (the pipeline imputes them).

**Examiner questions**
- *Why is the test score higher than CV?* Repeated profiles: 96% of test employees have a copy in training. We checked and say it.
- *So is the model useless?* No: the pipeline and the method transfer. The level of the scores is uncertain until re-evaluated with a group-aware split.
- *Why save the threshold with the model?* So every prediction (demo, website) uses the threshold we chose, not the default 0.5.

---

## Part 6 — Step 6.3: Demo (done first; steps 6.1–6.2 come next)

The demo uses **only the saved file** `models/attrition_model.joblib`, never notebook variables — that's how the model is used for real, and a teammate's model can be swapped in by changing one file name.

**Team bundle format (so models are swappable):**
- a dict `{"model": ..., "threshold": ..., "columns": [...]}`
- `model` = full `Pipeline` **including preprocessing** (accepts raw columns)
- inputs = the 26 columns of `X` (text categories as text, `BusinessTravel` 0/1/2, the 3 badge features)
- same scikit-learn version (1.9.1)
- only load `.joblib` files made by the team: loading one can run code stored inside it

**Demo CSVs** (`project-data/demo/`; the `Profile` column is just a label, ignored by the model):

| File | Profile | Result |
|---|---|---|
| `high_risk.csv` | 28, single, Lab Technician, level 1, travels frequently, 1 year, low satisfaction & work-life balance, 9.8 h/day, overtime 75% | **0.845 HIGH** |
| `low_risk.csv` | 45, married, Manufacturing Director, 12 years, very satisfied, 7.2 h/day, no overtime | **0.02 low** |
| `overtime_effect.csv` | Same single Research Scientist, only hours/overtime change | **0.685 HIGH → 0.085 low**; switches between 9 and 8.5 h/day |
| `sample_employees.csv` | 10 real test employees | very confident scores (most have a copy in training) |

For the high-risk profile, the same overtime change only goes 0.85 → ~0.68: other factors (travel, single, new) keep the risk high.

`run_demo(model_file, csv_file)`: loads the bundle → checks columns (names any missing) → keeps the model's columns in order (extra columns ignored) → P(leave) + HIGH/low using the bundle's own threshold.

Closing message: the model **flags**, a manager **talks** to the person, a human decides (GDPR Art. 22).

**Web app** (`app/app.py`, Streamlit): choose a model from `models/`, upload one or several CSVs or pick demo files, see P(leave) + risk per employee, download results, empty template download. `BusinessTravel` accepted as 0/1/2 or text. No `.joblib` upload on the site (security). Run locally from `AI/HumanForYou/`: `streamlit run app/app.py`.

**Examiner questions**
- *What if a teammate's model is better?* Drop its `.joblib` in `models/`, same bundle format; nothing else changes.
- *Why read the threshold from the file?* Each model is used with the threshold chosen for it, never a silent 0.5.
- *Does the overtime demo prove overtime causes leaving?* No — it shows how the **model** reacts; the data shows association, not causation.

---

## Next

Part 6.1–6.2 — factors (forest importance + logistic regression direction) and one HR action per factor shown. Then hosting the app.
