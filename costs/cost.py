"""Cost view: EOQ, ABC classification and an excess-stock estimate.
Ordering cost and holding rate are assumptions the user sets, so outputs are estimates."""
import numpy as np
import pandas as pd

FORMULAS = """Annual demand = average weekly demand x 52
EOQ = sqrt(2 x annual demand x cost per order / holding cost per unit)
Holding cost per unit = unit cost x annual holding rate
Annual holding cost = (EOQ / 2 + safety stock) x holding cost per unit
Max stock level = reorder point + EOQ
Excess stock = stock on hand above max stock level, valued at unit cost
ABC: A = items making the first 80% of annual value, B = next 15%, C = last 5%"""

def eoq(annual_demand: float, order_cost: float, holding_cost_per_unit: float) -> float:
    """Economic order quantity: the order size that balances ordering and holding cost."""
    vals = [annual_demand, order_cost, holding_cost_per_unit]
    if any(pd.isna(v) or v <= 0 for v in vals):
        return float("nan")
    return float(np.sqrt(2 * annual_demand * order_cost / holding_cost_per_unit))

def abc_class(values: pd.Series) -> pd.Series:
    """Pareto classes from annual value; the item that crosses 80% still counts as A."""
    v = values.fillna(0).sort_values(ascending=False)
    if v.sum() <= 0:
        return pd.Series("C", index=values.index)
    before = (v.cumsum() - v) / v.sum()  # value share of all higher-ranked items
    cls = pd.Series(np.where(before < .80, "A", np.where(before < .95, "B", "C")), index=v.index)
    return cls.reindex(values.index)

def cost_table(inv: pd.DataFrame, df: pd.DataFrame, order_cost: float = 50.0,
               holding_rate: float = .20) -> pd.DataFrame:
    """Per-product cost metrics from the inventory table and the latest unit cost."""
    price = df.sort_values("date").groupby("product")["unit_cost"].last()
    t = inv[["product", "avg_weekly_demand", "safety_stock", "reorder_point", "stock_on_hand"]].copy()
    t["unit_cost"] = t["product"].map(price)
    t["annual_demand"] = t["avg_weekly_demand"] * 52
    t["annual_value"] = t["annual_demand"] * t["unit_cost"]
    t["abc"] = abc_class(t.set_index("product")["annual_value"]).values
    h = t["unit_cost"] * holding_rate
    t["eoq"] = [eoq(d, order_cost, x) for d, x in zip(t["annual_demand"], h)]
    t["orders_per_year"] = t["annual_demand"] / t["eoq"]
    t["annual_ordering_cost"] = t["orders_per_year"] * order_cost
    t["annual_holding_cost"] = (t["eoq"] / 2 + t["safety_stock"]) * h
    t["max_stock"] = t["reorder_point"] + t["eoq"]
    t["excess_units"] = (t["stock_on_hand"] - t["max_stock"]).clip(lower=0)
    t["excess_value"] = t["excess_units"] * t["unit_cost"]
    t["excess_carrying_cost_yr"] = t["excess_value"] * holding_rate
    return t.drop(columns=["avg_weekly_demand", "safety_stock", "reorder_point"]).round(2)
