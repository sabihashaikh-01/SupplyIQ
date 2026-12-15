"""SupplyIQ Streamlit app. Run: streamlit run app.py"""
import os
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from generate_sample_data import generate
from src import cleaning, forecasting, inventory, llm, report, suppliers, theme, costs

st.set_page_config(page_title="SupplyIQ", page_icon=str(theme.ICON), layout="wide")
theme.inject()
st.logo(str(theme.ICON), size="large")
st.markdown(theme.header(), unsafe_allow_html=True)

def secret(name: str) -> str | None:
    if os.getenv(name):
        return os.getenv(name)
    try:
        return st.secrets.get(name)
    except FileNotFoundError:
        return None

@st.cache_data
def run_forecasts(df: pd.DataFrame, holdout: int) -> dict:
    return {p: forecasting.backtest(forecasting.weekly(g), holdout) for p, g in df.groupby("product")}

side = st.sidebar
upload = side.file_uploader("CSV or Excel (blank = synthetic demo)", type=["csv", "xlsx"])
try:
    if upload:
        raw = pd.read_csv(upload) if upload.name.lower().endswith(".csv") else pd.read_excel(upload)
        raw.columns = [cleaning.standardise(c) for c in raw.columns]
        need = [c for c in cleaning.REQUIRED if c not in raw.columns]
        if need:  # let the user map a Kaggle file's column names
            st.info("Match your columns to the fields SupplyIQ needs.")
            mapping = {n: st.selectbox(n, [None, *raw.columns], key=n) for n in need}
            chosen = [v for v in mapping.values() if v]
            if len(chosen) < len(need) or len(set(chosen)) < len(chosen):
                st.stop()
            raw = raw.rename(columns={v: k for k, v in mapping.items()})
    else:
        raw = generate()
    data, log, counts = cleaning.clean(raw)
except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as e:
    st.error(f"Could not read the data: {e}")
    st.stop()
synthetic = "is_synthetic" in data.columns
if synthetic:
    st.warning("SYNTHETIC DATA: generated for demonstration, not real company results.")
if data.empty:
    st.error("No usable rows after cleaning.")
    st.stop()

products = side.multiselect("Products", sorted(data["product"].unique()))
vendors = side.multiselect("Suppliers", sorted(data["supplier"].unique()))
lo, hi = data["date"].min().date(), data["date"].max().date()
dates = side.date_input("Date range", (lo, hi), lo, hi)
service = side.slider("Service level", .80, .99, .95, .01)
holdout = side.slider("Test weeks", 8, 12, 10)
order_cost = side.number_input("Cost per order (your currency)", 1.0, 100000.0, 50.0, 5.0)
holding_rate = side.slider("Annual holding cost %", 5, 50, 20) / 100
side.subheader("Supplier weights")
weights = [side.slider(label, 0, 100, v) for label, v in
           [("On-time", 50), ("Defects", 30), ("Lead time", 20)]]

if len(dates) != 2:
    st.stop()
period = data[data["date"].dt.date.between(*dates)]
view = period
if products:
    view = view[view["product"].isin(products)]
if vendors:  # keep full demand history of products these suppliers provide
    view = view[view["product"].isin(period.loc[period["supplier"].isin(vendors), "product"])]
if view.empty:
    st.warning("No rows match these filters.")
    st.stop()
try:
    scores = suppliers.scorecard(period, *weights)  # ranked against all suppliers
except ValueError as e:
    st.error(str(e))
    st.stop()
shown = scores[scores["supplier"].isin(vendors)] if vendors else scores
inv = inventory.inventory_table(view, service)
fc = run_forecasts(view, holdout)
acc = pd.DataFrame([{"product": p, "model": r["model"], "mape_pct": round(r["mape"], 2),
                     "mae": round(r["mae"], 2)} for p, r in fc.items() if r],
                   columns=["product", "model", "mape_pct", "mae"])

n_reorder = int((inv["status"] == "Reorder now").sum())
mape_avg = acc["mape_pct"].mean() if acc["mape_pct"].notna().any() else None
tiles = [("Products", int(view["product"].nunique()), ""),
         ("Average MAPE", f"{mape_avg:.1f}%" if mape_avg is not None else "n/a", ""),
         ("Reorder now", n_reorder, "r" if n_reorder else "g"),
         ("Best supplier", shown["supplier"].iloc[0] if len(shown) else "n/a", ""),
         ("Worst supplier", shown["supplier"].iloc[-1] if len(shown) else "n/a", "")]
for i, (col, (label, value, tone)) in enumerate(zip(st.columns(5), tiles), 1):
    col.markdown(theme.card(label, value, tone, i), unsafe_allow_html=True)

ct = costs.cost_table(inv, view, order_cost, holding_rate) if (
    "unit_cost" in view.columns and view["unit_cost"].notna().any()) else None
t1, t2, t3, t4, t5, t6 = st.tabs(["Cleaning", "Forecast", "Inventory", "Costs", "Suppliers", "AI & Export"])
with t1:
    st.dataframe(pd.DataFrame(counts))
    for line in log:
        st.write("-", line)
    st.dataframe(view.head(200))
with t2:
    if acc.empty:
        st.info("Not enough history to forecast.")
    else:
        p = st.selectbox("Product", acc["product"])
        actual = forecasting.weekly(view[view["product"] == p])
        fig = go.Figure()
        for name, s in [("Actual", actual), ("Test forecast", fc[p]["test"]), ("Future", fc[p]["future"])]:
            fig.add_scatter(x=s.index, y=s.values, name=name)
        st.plotly_chart(theme.style(fig), use_container_width=True)
        st.dataframe(acc, hide_index=True)
        st.caption("The model is chosen on the test weeks, so its MAPE is likely optimistic.")
with t3:
    st.code(inventory.FORMULAS, language=None)
    tone = {"Reorder now": "color:#B91C1C;font-weight:600", "Watch": "color:#B45309;font-weight:600",
            "OK": "color:#15803D"}
    ev = st.dataframe(inv.style.map(lambda v: tone.get(v, ""), subset=["status"]), hide_index=True,
        on_select="rerun", selection_mode="single-row", column_config={
        "stockout_risk_pct": st.column_config.ProgressColumn("stockout risk", min_value=0, max_value=100, format="%.0f%%"),
        "days_of_cover": st.column_config.ProgressColumn("days of cover", min_value=0,
            max_value=float(max(inv["days_of_cover"].max(skipna=True), 1)), format="%.0f")})
    if ev.selection.rows:  # click a row to see stock against its reorder point
        r = inv.iloc[ev.selection.rows[0]]
        ratio = r["stock_on_hand"] / (2 * r["reorder_point"]) if r["reorder_point"] else 0
        st.progress(float(min(max(ratio, 0), 1)) if pd.notna(ratio) else 0.0,
                    text=f"{r['product']}: stock {r['stock_on_hand']:.0f} | reorder point {r['reorder_point']:.0f} (bar full = 2x reorder point)")
    else:
        st.caption("Click a row to compare its stock with the reorder point.")
with t4:
    if ct is None:
        st.info("Add a unit_cost column (price per unit) to unlock EOQ, ABC and excess-stock analysis.")
    else:
        k = st.columns(3)
        k[0].metric("Annual demand value", f"{ct['annual_value'].sum():,.0f}")
        k[1].metric("Excess stock value", f"{ct['excess_value'].sum():,.0f}")
        k[2].metric("Yearly carrying cost of excess", f"{ct['excess_carrying_cost_yr'].sum():,.0f}")
        p = ct.sort_values("annual_value", ascending=False)
        fig = go.Figure([go.Bar(x=p["product"], y=p["annual_value"], name="Annual value")])
        fig.add_scatter(x=p["product"], y=p["annual_value"].cumsum() / p["annual_value"].sum() * 100,
                        name="Cumulative %", yaxis="y2")
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 100]))
        st.plotly_chart(theme.style(fig).update_xaxes(rangeslider_visible=False), use_container_width=True)
        st.dataframe(ct, hide_index=True)
        st.code(costs.FORMULAS, language=None)
        st.caption("Order cost and holding rate are your sidebar assumptions, so these are estimates, not proven savings.")

with t5:
    n = len(scores)
    def colour(row):
        c = "#c6efce" if row["rank"] <= 3 else "#ffc7ce" if row["rank"] > n - 3 else ""
        return [f"background-color:{c};color:black" if c else ""] * len(row)
    st.dataframe(shown.style.apply(colour, axis=1).format(precision=2), hide_index=True, column_config={
        "score": st.column_config.ProgressColumn("score", min_value=0, max_value=100, format="%.1f"),
        "on_time_pct": st.column_config.ProgressColumn("on time %", min_value=0, max_value=100, format="%.1f")})
    st.caption("Green = top 3, red = bottom 3. Score is relative (0-100) across suppliers.")
with t6:
    kind = st.radio("Explain a", ["product", "supplier"], horizontal=True)
    table = inv if kind == "product" else shown
    if len(table):
        pick = st.selectbox("Select", table[kind])
        if st.button("AI Explain"):
            summary = table[table[kind] == pick].iloc[0].to_dict()
            if kind == "product" and fc.get(pick):
                summary.update(model=fc[pick]["model"], mape_pct=round(fc[pick]["mape"], 2))
            with st.spinner("Analysing aggregates..."):
                text, source = llm.explain(summary, secret("GROQ_API_KEY"), secret("GEMINI_API_KEY"))
            st.toast(f"Explanation ready ({source})")
            st.write_stream(theme.typewriter(text))
            st.caption(f"Source: {source}. Check AI text against the tables.")
    meta = pd.DataFrame({"item": ["Data type", "Rows after cleaning", "Date range", *["Change"] * len(log)],
        "value": ["SYNTHETIC" if synthetic else "Uploaded", len(view), f"{dates[0]} to {dates[1]}", *log]})
    long = pd.DataFrame([{"product": p, "week": d.date(), "forecast": round(float(v), 2)}
                         for p, r in fc.items() if r for d, v in r["future"].items()],
                        columns=["product", "week", "forecast"]).merge(acc, on="product", how="left")
    st.download_button("Download Excel report", report.build_report(meta, long, inv, shown, ct),
                       "supplyiq_report.xlsx")
