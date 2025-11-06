from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
import joblib
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

# ---------- CONFIG ----------
INPUT_XLSX = Path("data/input_data_emp.xlsx")
OUTPUT_XLSX = Path("data/anomalies_emp.xlsx")
CONTAMINATION = 0.03
RANDOM_STATE = 42
N_ESTIMATORS = 200
Z_THRESHOLD = 3.0
SAVE_MODELS = False
MODEL_DIR = Path("models")
# Colors (openpyxl fills)
ROW_OUTLIER_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")  # light red
CELL_FLAG_FILL = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")    # light yellow
# --------------------------

OUTPUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)


if not INPUT_XLSX.exists():
    raise FileNotFoundError(f"Input Excel not found: {INPUT_XLSX}")


xls = pd.read_excel(INPUT_XLSX, sheet_name=None)
if isinstance(xls, dict):

    first_sheet_name = list(xls.keys())[0]
    df_orig = xls[first_sheet_name]
else:
    df_orig = xls

if not isinstance(df_orig, pd.DataFrame):
    raise ValueError("Failed to read a DataFrame from the Excel file")

if df_orig.empty:
    raise ValueError("Input sheet is empty")

df = df_orig.copy()


numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
if not numeric_cols:

    for c in df.columns:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",","").str.strip(), errors="coerce")
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
if not numeric_cols:
    raise ValueError("No numeric columns found in the sheet")


X_raw = df[numeric_cols].copy()

imputer = SimpleImputer(strategy="median")
X_imp = imputer.fit_transform(X_raw)
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_imp)


if SAVE_MODELS:
    joblib.dump(imputer, MODEL_DIR / "imputer.joblib")
    joblib.dump(scaler, MODEL_DIR / "scaler.joblib")

iso = IsolationForest(n_estimators=N_ESTIMATORS,
                      contamination=CONTAMINATION,
                      random_state=RANDOM_STATE)
iso.fit(X_scaled)

if SAVE_MODELS:
    joblib.dump(iso, MODEL_DIR / "isolation_forest.joblib")


labels = iso.predict(X_scaled) 
decision_scores = iso.decision_function(X_scaled) 
anomaly_score = -decision_scores 
outlier_mask = (labels == -1)


z_df = pd.DataFrame(X_scaled, columns=numeric_cols, index=X_raw.index)


flag_mask = z_df.abs() > Z_THRESHOLD


flagged_cells = []
rows, cols = np.where(flag_mask.values)
for r, c in zip(rows, cols):
    flagged_cells.append({
        "row_index": int(X_raw.index[r]),
        "row_position": int(r), 
        "feature": numeric_cols[c],
        "value": X_raw.iat[r, c],
        "z_score": float(z_df.iat[r, c]),
        "anomaly_score": float(anomaly_score[r]),
        "is_outlier_row": bool(outlier_mask[r])
    })
flagged_df = pd.DataFrame(flagged_cells).sort_values(["row_position", "z_score"], ascending=[True, False])

meta_df = pd.DataFrame({
    "row_index": X_raw.index,
    "is_outlier_row": outlier_mask,
    "anomaly_score": anomaly_score
})


with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
    # sheet with original data (unchanged values)
    df_orig.to_excel(writer, sheet_name="data", index=False)
    # sheet with model metadata per row
    meta_df.to_excel(writer, sheet_name="row_metadata", index=False)
    # sheet with flagged cells detail
    if not flagged_df.empty:
        flagged_df.to_excel(writer, sheet_name="flagged_cells", index=False)
    else:
        pd.DataFrame({"info":["no flagged cells exceeded z-threshold"]}).to_excel(writer, sheet_name="flagged_cells", index=False)


wb = load_workbook(OUTPUT_XLSX)
ws = wb["data"]


col_name_to_idx = {name: idx+1 for idx, name in enumerate(df_orig.columns)}


for pos, is_out in enumerate(outlier_mask):
    if is_out:
        excel_row = pos + 2  # header row = 1
        for col_idx in range(1, ws.max_column + 1):
            ws.cell(row=excel_row, column=col_idx).fill = ROW_OUTLIER_FILL


for r_pos, c_pos in zip(rows, cols):
    excel_row = int(r_pos) + 2  # header row = 1
    feature = numeric_cols[c_pos]
    if feature in col_name_to_idx:
        excel_col = col_name_to_idx[feature]
        ws.cell(row=excel_row, column=excel_col).fill = CELL_FLAG_FILL


legend = wb.create_sheet("legend")
legend.append(["Color", "Meaning"])
legend.append(["Light red", "Row-level outlier (IsolationForest)"])
legend.append(["Light yellow", f"Cell-level anomaly (|z| > {Z_THRESHOLD})"])

wb.save(OUTPUT_XLSX)
wb.close()

print(f"Number of outlier rows detected: {int(outlier_mask.sum())} / {len(outlier_mask)}")
print(f"Number of flagged cells: {len(flagged_df)}")