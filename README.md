# SupplyIQ
Demand forecasting, inventory flags and supplier scorecards in Streamlit.

## Run (Python 3.11)
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python generate_sample_data.py
    pytest
    streamlit run app.py

Optional AI keys: set `GROQ_API_KEY` / `GEMINI_API_KEY` as environment variables or in
`.streamlit/secrets.toml` (never commit it). `GROQ_MODEL` and `GEMINI_MODEL` override the models.
Without keys, the explanation is rule-based.

## Data
**The bundled demo data is SYNTHETIC.** For Kaggle data, save it in `data/`, upload it in the app,
map the columns, and record here: **Source:** ___  **Licence:** ___
Each row needs: date (YYYY-MM-DD is safest), product, supplier, quantity, stock_on_hand,
lead_time_days, promised_lead_days, units_received, defective_units.

## Excel macro
1. Download the report from the "AI & Export" tab and open it in Excel desktop.
2. Press Alt+F11, then File > Import File > `vba/report_refresh.bas`.
3. Close the editor, press Alt+F8, choose `RefreshReport`, Run.
4. To keep the macro, Save As "Excel Macro-Enabled Workbook (.xlsm)".

## Interview notes
- **Median fill:** less affected by spikes than the mean. It uses all dates, including test weeks (slight leakage).
- **Outliers:** flagged, not deleted, because a spike may be a real promotion.
- **MAPE vs MAE:** MAPE compares products in %, but is unstable at low demand and skips zeros. MAE is in units.
- **Models:** moving average is the baseline; smoothing weights recent weeks; Holt-Winters adds trend and
  yearly season (needs 104 training weeks, otherwise trend only).
- **Safety stock:** buffer for demand variation. A higher service level means more stock.
  The formula ignores lead-time variation.
- **Supplier score:** min-max scaled, so it ranks suppliers against each other, not against a target.
  Small real differences can look large.

## Limits
- Portfolio project, not production-tested; backtest on one dataset.
- The best model is picked on the test weeks, so reported MAPE is optimistic. A separate validation set would fix this.
- Std dev includes trend and seasonality, which can inflate safety stock.
- Missing weeks count as zero demand. On-time means actual lead time <= promised.
- Reorder logic ignores stock already on order.

## Interface
Modern light theme (`src/theme.py`, `.streamlit/config.toml`): animated KPI tiles that count up, fade-in tabs, hover lift, in-table progress bars, click-a-row stock check, chart range slider and word-by-word AI text. Animations are CSS and switch off if the browser asks for reduced motion.
Count-up needs a recent Chrome, Edge or Safari; other browsers show the final number.

## Branding
Logo: `assets/logo.svg` (also the browser-tab icon). Font: Inter for text, JetBrains Mono for formulas, loaded from Google Fonts (needs internet; falls back to system fonts offline).

## Cost view (optional)
Add a `unit_cost` column to unlock the Costs tab: EOQ, ABC classification, annual ordering and holding cost,
and an excess-stock estimate. Cost per order and holding rate are sidebar assumptions, so treat results as
estimates. Formulas are shown in the app. For a write-up, use `docs/CASE_STUDY.md`.

## API key setup
Local: copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste your key (git-ignored).
Streamlit Cloud: Manage app > Settings > Secrets, paste `GROQ_API_KEY = "your-key"`.
