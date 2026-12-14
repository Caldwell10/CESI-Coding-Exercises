# HumanForYou attrition demo app

A Streamlit page that scores employees with a saved attrition model: upload one or several CSV files (one row per employee) and get each employee's probability of leaving and a risk level (HIGH if at or above the model's threshold).

Student project (CESI), fictional data from the Kaggle "HR Analytics Case Study". The model only flags employees; a human reviews every flag and decides (GDPR Art. 22).

## Run it locally

From `AI/HumanForYou/`:

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

## Where it reads from

- **Models:** every `.joblib` file in `../models/` appears in the sidebar.
- **Examples:** every CSV in `../project-data/demo/` can be loaded with "Use an example".

## Adding a teammate's model

Save it from the notebook in the same bundle format and put the file in `models/`:

```python
joblib.dump({"model": pipeline, "threshold": 0.435, "columns": list(X.columns)}, "models/my_model.joblib")
```

- `model` must be a full scikit-learn `Pipeline` **including the preprocessing**, so it accepts raw columns.
- Save it with the same scikit-learn version as `requirements.txt` (1.9.1).
- Only add files made by the team: loading a `.joblib` file can run code stored inside it. For that reason the app does not accept model uploads.

## Input format

The 26 columns of `X` before the pipeline (an empty template can be downloaded from the sidebar). Text categories stay as text, `BusinessTravel` is 0/1/2 or `Non-Travel` / `Travel_Rarely` / `Travel_Frequently`, and the badge features `AvgWorkingHours`, `AbsentDays`, `OvertimeRatio` must already be computed. Missing values are allowed; extra columns (such as `Profile`) are ignored.
