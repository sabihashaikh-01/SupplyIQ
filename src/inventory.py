"""Reorder point, safety stock and stock-out risk (weekly units)."""
from statistics import NormalDist
import numpy as np
import pandas as pd
from src.forecasting import weekly

FORMULAS = """Safety stock = z x std dev of weekly demand x sqrt(lead time in weeks)
Reorder point = average weekly demand x lead time in weeks + safety stock
Days of cover = stock on hand / average weekly demand x 7
Stock-out risk = P(demand during lead time > stock on hand), assuming normal demand
Reorder now: stock <= reorder point | Watch: stock <= 1.25 x reorder point | otherwise OK"""

def safety_stock(std: float, lead_weeks: float, service: float = .95) -> float:
    return NormalDist().inv_cdf(service) * std * np.sqrt(lead_weeks)

def reorder_point(mean: float, lead_weeks: float, ss: float) -> float:
    return mean * lead_weeks + ss

def status(stock: float, rop: float) -> str:
    if pd.isna(stock) or pd.isna(rop):
        return "No data"
    return "Reorder now" if stock <= rop else "Watch" if stock <= 1.25 * rop else "OK"

def stockout_risk(stock: float, mean: float, std: float, lead_weeks: float) -> float:
    mu, sd = mean * lead_weeks, std * np.sqrt(lead_weeks)
    if pd.isna(stock) or pd.isna(mu) or pd.isna(sd):
        return float("nan")
    return float(mu > stock) if sd == 0 else 1 - NormalDist(mu, sd).cdf(stock)

def inventory_table(df: pd.DataFrame, service: float = .95) -> pd.DataFrame:
    """One row per product, using the latest recorded stock and supplier."""
    rows = []
    for product, g in df.groupby("product"):
        g, s = g.sort_values("date"), weekly(g)
        mean, std, lead = s.mean(), s.std(), g["lead_time_days"].mean() / 7
        stock = g["stock_on_hand"].iloc[-1]
        ss = safety_stock(std, lead, service)
        rop = reorder_point(mean, lead, ss)
        rows.append({"product": product, "supplier": g["supplier"].iloc[-1], "avg_weekly_demand": mean,
            "std_weekly_demand": std, "lead_time_weeks": lead, "safety_stock": ss,
            "reorder_point": rop, "stock_on_hand": stock,
            "days_of_cover": stock / mean * 7 if mean else np.nan,
            "stockout_risk_pct": stockout_risk(stock, mean, std, lead) * 100,
            "status": status(stock, rop)})
    return pd.DataFrame(rows).round(2)
