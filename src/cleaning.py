"""Data cleaning with a plain-English change log. The input is never modified."""
import re
import pandas as pd

REQUIRED = ["date", "product", "supplier", "quantity", "stock_on_hand", "lead_time_days",
            "promised_lead_days", "units_received", "defective_units"]
NUMERIC = REQUIRED[3:]
OPTIONAL = ["unit_cost"]  # enables the cost view when present

def standardise(name: str) -> str:
    """' Lead Time (Days) ' -> 'lead_time_days'."""
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")

def to_number(s: pd.Series) -> pd.Series:
    """Convert text such as '1,200 units' or 'Rs. 45' to a number."""
    text = s.astype(str).str.replace(",", "", regex=False)
    return pd.to_numeric(text.str.extract(r"(-?\d+(?:\.\d+)?)")[0], errors="coerce")

def iqr_outliers(s: pd.Series) -> pd.Series:
    """True where a value is more than 1.5 IQR outside the middle 50%."""
    q1, q3 = s.quantile(.25), s.quantile(.75)
    return (s < q1 - 1.5 * (q3 - q1)) | (s > q3 + 1.5 * (q3 - q1))

def stats(df: pd.DataFrame) -> dict:
    return {"rows": len(df), "columns": df.shape[1], "missing_cells": int(df.isna().sum().sum())}

def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[str], dict]:
    """Return (clean data, change log, before/after counts)."""
    if raw.empty:
        raise ValueError("The file has no data rows.")
    df = raw.copy()
    df.columns = [standardise(c) for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    log = ["Standardised column names."]
    for c in ["product", "supplier"]:
        df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    for c in NUMERIC + [c for c in OPTIONAL if c in df.columns]:
        was_text = int(df[c].map(lambda v: isinstance(v, str)).sum())
        df[c] = to_number(df[c]).mask(lambda x: x < 0)  # negatives are invalid
        if was_text:
            log.append(f"Converted {was_text} text values to numbers in {c}.")
    n = len(df)
    df = df.drop_duplicates()
    log.append(f"Removed {n - len(df)} duplicate rows.")
    n = len(df)
    df = df.dropna(subset=["date", "product", "supplier"]).copy()
    log.append(f"Removed {n - len(df)} rows with no valid date, product or supplier.")
    gaps = int(df["quantity"].isna().sum())
    df["quantity"] = df["quantity"].fillna(df.groupby("product")["quantity"].transform("median"))
    df = df.dropna(subset=["quantity"])
    log.append(f"Filled {gaps} missing or invalid quantities with the product median "
               "(rows dropped if a product had none). Other gaps stay blank and are skipped in metrics.")
    df["is_outlier"] = df.groupby("product")["quantity"].transform(iqr_outliers).astype(bool)
    log.append(f"Flagged {int(df['is_outlier'].sum())} quantity outliers (IQR rule); none deleted.")
    return df.sort_values(["product", "date"]).reset_index(drop=True), log, {
        "before": stats(raw), "after": stats(df)}
