"""Create SYNTHETIC weekly supply chain data (not real company data)."""
from pathlib import Path
import numpy as np
import pandas as pd

def generate(seed: int = 42, weeks: int = 130) -> pd.DataFrame:
    """24 products, 8 suppliers, 130 weeks, with deliberately dirty rows."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-07", periods=weeks, freq="W-SUN")
    late = rng.uniform(.03, .30, 8)      # each supplier's chance of being late
    defect = rng.uniform(.005, .06, 8)   # each supplier's defect probability
    promised = rng.integers(5, 21, 8)
    rows = []
    for p in range(24):
        s, base = p % 8, rng.uniform(40, 300)
        season = 1 + .25 * np.sin(2 * np.pi * (np.arange(weeks) + rng.integers(52)) / 52)
        demand = rng.poisson(base * season * np.linspace(1, rng.uniform(.85, 1.3), weeks))
        final_stock = int(base * rng.uniform(.5, 6))
        price = round(float(rng.uniform(5, 400)), 2)
        for i, d in enumerate(dates):
            lead = promised[s] + (rng.integers(1, 7) if rng.random() < late[s] else -rng.integers(0, 2))
            received = int(demand[i])
            rows.append({"date": d.strftime("%Y-%m-%d"), "product": f"SKU-{p+1:03d}",
                "supplier": f"Supplier {chr(65+s)}", "quantity": received,
                "stock_on_hand": final_stock if i == weeks - 1 else int(base * rng.uniform(1, 5)),
                "lead_time_days": int(lead), "promised_lead_days": int(promised[s]),
                "units_received": received, "defective_units": int(rng.binomial(received, defect[s])),
                "unit_cost": price, "is_synthetic": 1})
    df = pd.DataFrame(rows).astype({"quantity": object})
    idx = rng.choice(len(df), 90, replace=False)
    df.loc[idx[:30], "quantity"] = np.nan
    df.loc[idx[30:60], "quantity"] = [f" {int(v):,} units " for v in df.loc[idx[30:60], "quantity"]]
    df.loc[idx[60:70], "quantity"] = 5000   # outliers
    df.loc[idx[70:], "product"] = "  " + df.loc[idx[70:], "product"] + " "
    return pd.concat([df, df.sample(18, random_state=seed)], ignore_index=True)

if __name__ == "__main__":
    out = Path(__file__).parent / "data" / "synthetic_supply_data.csv"
    generate().to_csv(out, index=False)
    print(f"Wrote SYNTHETIC data to {out}")
