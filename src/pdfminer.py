from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTChar, LTAnno
import pandas as pd
from pathlib import Path
import re

def words_from_layout(page_layout):
    words = []
    for element in page_layout:
        if isinstance(element, LTTextContainer):
            for line in element:
                # line may contain LTChar and LTAnno; simple join
                text = line.get_text().strip()
                if not text:
                    continue
                # approximate bbox for the line
                x0, y0, x1, y1 = line.bbox
                # split into words (you may refine using character positions)
                for w in re.split(r"\s+", text):
                    if not w:
                        continue
                    words.append({"text": w, "x0": x0, "x1": x1, "top": y0, "bottom": y1})
    return words

def cluster_into_table(words, x_tol=10, y_tol=6):
    if not words:
        return pd.DataFrame()
    # cluster x positions into columns
    xs = sorted({int(w['x0']) for w in words})
    cols = []
    for x in xs:
        if not cols or abs(x - cols[-1]) > x_tol:
            cols.append(x)
    def nearest_col(x):
        return min(range(len(cols)), key=lambda i: abs(x - cols[i]))
    # assign words to (row_bucket, col_idx)
    rows = {}
    for w in words:
        col = nearest_col(w['x0'])
        row_key = int(round(w['top'] / y_tol))
        rows.setdefault(row_key, {}).setdefault(col, []).append(w['text'])
    # build matrix
    ordered_rows = [rows[k] for k in sorted(rows.keys())]
    table = []
    for r in ordered_rows:
        row = []
        for c in range(len(cols)):
            cell = " ".join(r.get(c, []))
            row.append(cell)
        table.append(row)
    df = pd.DataFrame(table)
    # optionally set first row as header if it looks like header
    if len(df) >= 2 and df.iloc[0].str.len().sum() > df.iloc[1].str.len().sum():
        df.columns = df.iloc[0].fillna("").astype(str).tolist()
        df = df[1:].reset_index(drop=True)
    else:
        df.columns = [f"col{i+1}" for i in range(df.shape[1])]
    return df

def extract_tables_from_pdf(pdf_path, out_xlsx):
    pages_tables = []
    for page_layout in extract_pages(pdf_path):
        words = words_from_layout(page_layout)
        df = cluster_into_table(words)
        if not df.empty:
            pages_tables.append(df)
    # write all tables to an xlsx workbook
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as w:
        for i, df in enumerate(pages_tables, start=1):
            sheet = f"table_{i}"
            df.to_excel(w, sheet_name=sheet, index=False)

# Usage
extract_tables_from_pdf("data/asi_data.pdf", "output/asi_data_tables.xlsx")