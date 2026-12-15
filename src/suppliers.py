"""Weighted supplier scorecard."""
import pandas as pd

def scale(s: pd.Series, higher_is_better: bool) -> pd.Series:
    """Min-max to 0-100 across suppliers. Missing metrics get a neutral 50."""
    if s.max() == s.min():
        return pd.Series(100.0, index=s.index).where(s.notna(), 50)
    x = (s - s.min()) / (s.max() - s.min()) * 100
    return (x if higher_is_better else 100 - x).fillna(50)

def scorecard(df: pd.DataFrame, w_time: float = .5, w_defect: float = .3,
              w_lead: float = .2) -> pd.DataFrame:
    """Rank suppliers. Scores are relative to the other suppliers in the data."""
    total = w_time + w_defect + w_lead
    if total <= 0:
        raise ValueError("At least one weight must be above zero.")
    rows = []
    for name, g in df.groupby("supplier"):
        d = g.dropna(subset=["lead_time_days", "promised_lead_days"])
        q = g.dropna(subset=["units_received", "defective_units"])
        rows.append({"supplier": name,
            "on_time_pct": (d["lead_time_days"] <= d["promised_lead_days"]).mean() * 100,
            "defect_pct": q["defective_units"].sum() / q["units_received"].sum() * 100
                          if q["units_received"].sum() else float("nan"),
            "avg_lead_days": g["lead_time_days"].mean()})
    t = pd.DataFrame(rows)
    t["score"] = (w_time * scale(t["on_time_pct"], True) + w_defect * scale(t["defect_pct"], False)
                  + w_lead * scale(t["avg_lead_days"], False)) / total
    t = t.sort_values("score", ascending=False).reset_index(drop=True).round(2)
    t.insert(0, "rank", range(1, len(t) + 1))
    return t
