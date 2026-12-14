"""HumanForYou attrition demo.

Loads a saved model bundle ({"model", "threshold", "columns"}) from ../models/,
reads one or more employee CSVs, and shows each employee's probability of
leaving and risk level.
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

# The app lives in HumanForYou/app/ and reads from the project folders, so a model
# saved by the notebook (or added by a teammate) is picked up without copying it.
PROJECT_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_DIR / "models"
EXAMPLES_DIR = PROJECT_DIR / "project-data" / "demo"

# BusinessTravel is ordinal: the model expects 0/1/2, but text is accepted too.
TRAVEL_CODES = {"Non-Travel": 0, "Travel_Rarely": 1, "Travel_Frequently": 2}

# Columns shown next to the prediction, when present, to make the table readable.
CONTEXT_COLUMNS = ["Age", "JobRole", "MaritalStatus", "YearsAtCompany", "AvgWorkingHours", "OvertimeRatio"]


@st.cache_resource
def load_bundle(model_path):
    bundle = joblib.load(model_path)
    for key in ["model", "threshold", "columns"]:
        if key not in bundle:
            raise ValueError(f"The model file has no '{key}' entry.")
    return bundle


def read_csvs(files):
    """Read several CSVs into one table, remembering which file each row came from."""
    tables = []
    for file in files:
        table = pd.read_csv(file)
        table.insert(0, "Source file", getattr(file, "name", Path(str(file)).name))
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def prepare_inputs(employees, columns):
    """Return the model's input columns in order, or the list of missing columns."""
    missing = [column for column in columns if column not in employees.columns]
    if missing:
        return None, missing

    inputs = employees[columns].copy()
    if not pd.api.types.is_numeric_dtype(inputs["BusinessTravel"]):
        travel = inputs["BusinessTravel"].map(lambda value: TRAVEL_CODES.get(value, value))
        inputs["BusinessTravel"] = pd.to_numeric(travel, errors="coerce")
    return inputs, []


st.set_page_config(page_title="HumanForYou attrition demo", layout="wide")

st.title("HumanForYou: who is at risk of leaving?")
st.write(
    "Upload one or more CSV files of employees (one row per employee). "
    "The model gives each employee a probability of leaving next year and flags those above its threshold."
)

# --- Sidebar: model choice -------------------------------------------------
model_files = sorted(MODELS_DIR.glob("*.joblib"))
if not model_files:
    st.error(f"No model found in {MODELS_DIR}.")
    st.stop()

with st.sidebar:
    st.header("Model")
    model_path = st.selectbox("Model file", model_files, format_func=lambda path: path.name)
    try:
        bundle = load_bundle(str(model_path))
    except Exception as error:
        st.error(f"Could not load this model: {error}")
        st.stop()
    st.metric("Risk threshold", f"{bundle['threshold']:.3f}")
    st.caption(f"{len(bundle['columns'])} input columns expected.")

    st.header("Input format")
    template = pd.DataFrame(columns=bundle["columns"]).to_csv(index=False)
    st.download_button("Download an empty template", template, "template.csv", "text/csv")
    with st.expander("Columns expected"):
        st.write(", ".join(bundle["columns"]))
        st.caption(
            "BusinessTravel can be 0/1/2 or Non-Travel / Travel_Rarely / Travel_Frequently. "
            "Missing values are allowed (the model fills them in). Extra columns are ignored."
        )

# --- Input: uploads or bundled examples -------------------------------------
source = st.radio("Data", ["Upload CSV files", "Use an example"], horizontal=True)

if source == "Upload CSV files":
    uploaded = st.file_uploader("CSV files", type="csv", accept_multiple_files=True)
    if not uploaded:
        st.info("Upload at least one CSV, or choose 'Use an example'.")
        st.stop()
    files = uploaded
else:
    example_files = sorted(EXAMPLES_DIR.glob("*.csv"))
    chosen = st.multiselect("Example files", example_files, default=example_files[:1],
                            format_func=lambda path: path.name)
    if not chosen:
        st.info("Choose at least one example.")
        st.stop()
    files = chosen

try:
    employees = read_csvs(files)
except Exception as error:
    st.error(f"Could not read the CSV: {error}")
    st.stop()

inputs, missing = prepare_inputs(employees, bundle["columns"])
if missing:
    st.error("These columns are missing from your data: " + ", ".join(missing))
    st.stop()

# --- Prediction ----------------------------------------------------------------
try:
    probabilities = bundle["model"].predict_proba(inputs)[:, 1]
except Exception as error:
    st.error(f"The model could not score this data (check the values and their format): {error}")
    st.stop()

results = employees[["Source file"]].copy()
if "Profile" in employees.columns:
    results["Profile"] = employees["Profile"]
for column in CONTEXT_COLUMNS:
    if column in employees.columns:
        results[column] = employees[column]
results["P(leave)"] = probabilities
results["Risk"] = np.where(probabilities >= bundle["threshold"], "HIGH", "low")

high_count = int((results["Risk"] == "HIGH").sum())
col1, col2, col3 = st.columns(3)
col1.metric("Employees scored", len(results))
col2.metric("Flagged HIGH risk", high_count)
col3.metric("Share flagged", f"{high_count / len(results):.0%}")

sort_by_risk = st.checkbox("Sort by risk (highest first)", value=False)
shown = results.sort_values("P(leave)", ascending=False) if sort_by_risk else results

st.dataframe(
    shown,
    hide_index=True,
    width="stretch",
    column_config={
        "P(leave)": st.column_config.ProgressColumn("P(leave)", min_value=0.0, max_value=1.0, format="%.3f"),
    },
)

st.download_button("Download the results", results.to_csv(index=False), "attrition_predictions.csv", "text/csv")

st.divider()
st.caption(
    "Student project (CESI) on fictional data from the Kaggle 'HR Analytics Case Study'. "
    "The model only flags employees: a manager reviews each flag and talks with the person, and any decision is taken by a human "
    "(GDPR Art. 22). The data contains repeated employee profiles, so the model's measured scores overestimate how it would do on new employees."
)
