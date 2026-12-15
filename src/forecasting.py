"""Weekly demand forecasting with a hold-out backtest."""
import warnings
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

def mape(actual, forecast) -> float:
    """Mean absolute % error. Zero-demand weeks are skipped (division by zero)."""
    a, f = np.asarray(actual, float), np.asarray(forecast, float)
    keep = a != 0
    return float(np.mean(np.abs((a[keep] - f[keep]) / a[keep])) * 100) if keep.any() else float("nan")

def mae(actual, forecast) -> float:
    """Average miss in units."""
    return float(np.mean(np.abs(np.asarray(actual, float) - np.asarray(forecast, float))))

def weekly(df: pd.DataFrame) -> pd.Series:
    """Weekly totals for one product. Weeks with no rows count as zero demand."""
    daily = df.groupby("date")["quantity"].sum()
    s = daily.resample("W-SUN").sum()
    if daily.index.to_series().diff().median() < pd.Timedelta(days=7):
        # daily input: drop incomplete first and last weeks
        s = s[(s.index - pd.Timedelta(days=6) >= daily.index.min()) & (s.index <= daily.index.max())]
    return s

def predict(train: pd.Series, h: int, model: str) -> np.ndarray:
    """Forecast h weeks ahead with the named model."""
    if model == "Moving average":
        return np.repeat(train.tail(4).mean(), h)
    if model == "Exponential smoothing":
        fit = SimpleExpSmoothing(train, initialization_method="estimated").fit()
    else:
        seasonal = "add" if model == "Holt-Winters" else None
        fit = ExponentialSmoothing(train, trend="add", seasonal=seasonal,
              seasonal_periods=52 if seasonal else None, initialization_method="estimated").fit()
    return np.clip(np.asarray(fit.forecast(h)), 0, None)

def backtest(series: pd.Series, holdout: int = 10) -> dict | None:
    """Compare models on the last `holdout` weeks. None if history is too short."""
    if len(series) < holdout + 12:
        return None
    train, test = series.iloc[:-holdout], series.iloc[-holdout:]
    # Seasonality needs two full yearly cycles of training data
    hw = "Holt-Winters" if len(train) >= 104 else "Holt (trend only)"
    results = {}
    for name in ["Moving average", "Exponential smoothing", hw]:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                pred = predict(train, holdout, name)
            if np.isfinite(pred).all():
                results[name] = (mape(test, pred), mae(test, pred), pred)
        except (ValueError, np.linalg.LinAlgError):
            continue
    best = min(results, key=lambda k: (np.nan_to_num(results[k][0], nan=np.inf), results[k][1]))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        future = predict(series, holdout, best)  # refit on all history
    dates = pd.date_range(series.index[-1], periods=holdout + 1, freq="W-SUN")[1:]
    return {"model": best, "mape": results[best][0], "mae": results[best][1],
            "test": pd.Series(results[best][2], index=test.index),
            "future": pd.Series(future, index=dates)}
