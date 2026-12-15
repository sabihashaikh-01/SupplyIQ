from io import BytesIO
from unittest.mock import MagicMock, patch
import numpy as np
import pandas as pd
import pytest
import requests
from openpyxl import load_workbook
from src import cleaning, forecasting as f, inventory as inv, llm, report, suppliers

def row(**kw):
    base = dict(date="2025-01-05", product="A", supplier="S", quantity=10, stock_on_hand=5,
                lead_time_days=7, promised_lead_days=7, units_received=100, defective_units=2)
    return {**base, **kw}

def test_column_names():
    assert cleaning.standardise(" Lead Time (Days) ") == "lead_time_days"

def test_text_numbers():
    assert cleaning.to_number(pd.Series(["1,200 units", "Rs. 45", "x"])).tolist()[:2] == [1200, 45]

def test_duplicates_removed_and_logged():
    df, log, _ = cleaning.clean(pd.DataFrame([row(), row()]))
    assert len(df) == 1 and "Removed 1 duplicate rows." in log

def test_missing_quantity_uses_median_without_mutating_input():
    raw = pd.DataFrame([row(quantity=10), row(date="2025-01-12", quantity=None),
                        row(date="2025-01-19", quantity=30)])
    df, _, _ = cleaning.clean(raw)
    assert df["quantity"].tolist() == [10, 20, 30] and raw["quantity"].isna().sum() == 1

def test_outliers_flagged():
    assert cleaning.iqr_outliers(pd.Series([10, 11, 12, 11, 500])).tolist() == [False] * 4 + [True]

@pytest.mark.parametrize("bad", [pd.DataFrame(), pd.DataFrame({"date": ["2025-01-01"]})])
def test_bad_files_rejected(bad):
    with pytest.raises(ValueError):
        cleaning.clean(bad)

def test_mape_and_mae():
    assert f.mape([100, 200], [110, 180]) == pytest.approx(10)
    assert f.mae([100, 200], [110, 180]) == 15

def test_mape_skips_zero_actuals():
    assert f.mape([0, 100], [5, 90]) == pytest.approx(10)
    assert np.isnan(f.mape([0], [1]))

def test_backtest_constant_series_and_short_history():
    s = pd.Series(50.0, index=pd.date_range("2025-01-05", periods=40, freq="W-SUN"))
    assert f.backtest(s, 8)["mape"] == pytest.approx(0, abs=.1)
    assert f.backtest(s.head(10), 8) is None

def test_safety_stock_and_reorder_point():
    assert inv.safety_stock(10, 4, .95) == pytest.approx(32.897, abs=.001)
    assert inv.reorder_point(100, 4, 32.9) == pytest.approx(432.9)

@pytest.mark.parametrize("stock,expected", [(100, "Reorder now"), (120, "Watch"), (130, "OK")])
def test_status(stock, expected):
    assert inv.status(stock, 100) == expected

def test_supplier_ranking():
    df = pd.DataFrame([row(supplier="Good", defective_units=0),
                       row(supplier="Bad", lead_time_days=12, defective_units=10)])
    t = suppliers.scorecard(df)
    assert t["supplier"].tolist() == ["Good", "Bad"] and t["score"].tolist() == [100, 0]

def test_zero_weights():
    with pytest.raises(ValueError):
        suppliers.scorecard(pd.DataFrame([row()]), 0, 0, 0)

def response(payload):
    return MagicMock(json=MagicMock(return_value=payload))

def test_groq_success():
    with patch("requests.post", return_value=response({"choices": [{"message": {"content": "hi"}}]})):
        assert llm.explain({}, "k", "k") == ("hi", "Groq")

def test_gemini_fallback():
    ok = response({"candidates": [{"content": {"parts": [{"text": "yo"}]}}]})
    with patch("requests.post", side_effect=[requests.Timeout(), ok]):
        assert llm.explain({}, "k", "k") == ("yo", "Gemini")

def test_rule_fallback():
    with patch("requests.post", side_effect=requests.ConnectionError()):
        assert llm.explain({"status": "OK"}, "k", "k")[1] == "Rule-based"
    assert llm.explain({"status": "OK"})[1] == "Rule-based"

def test_report_blocks_formula_injection():
    i = pd.DataFrame({"product": ["=1+1"], "supplier": ["S"], "status": ["OK"]})
    wb = load_workbook(BytesIO(report.build_report(i, i, i, i)))
    assert wb["Inventory"]["A2"].data_type == "s" and "Pivot Summary" in wb.sheetnames

def test_card_escapes_uploaded_text_and_counts_up():
    from src import theme
    assert "<script>" not in theme.card("x", "<script>alert(1)</script>")
    assert "--to:7" in theme.card("Reorder now", 7, "r", 3)

def test_eoq_formula():
    from src import costs
    assert costs.eoq(1000, 50, 2) == pytest.approx(223.607, abs=.001)
    assert np.isnan(costs.eoq(0, 50, 2))

def test_abc_classes():
    from src import costs
    assert costs.abc_class(pd.Series({"a": 80, "b": 15, "c": 5})).tolist() == ["A", "B", "C"]

def test_excess_stock_only_above_max_level():
    from src import costs
    base = pd.DataFrame({"product": ["A"], "avg_weekly_demand": [100.0], "safety_stock": [20.0],
                         "reorder_point": [300.0], "stock_on_hand": [1000.0]})
    t = costs.cost_table(base, pd.DataFrame([row(unit_cost=10.0)]), 50, .2)
    assert t["excess_units"][0] == pytest.approx(190.1, abs=.1)   # 1000 - (300 + EOQ 509.9)
    assert costs.cost_table(base.assign(stock_on_hand=100.0), pd.DataFrame([row(unit_cost=10.0)]))["excess_units"][0] == 0
