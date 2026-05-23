import yfinance as yf
import pandas as pd
import numpy as np


def fetch_stock_data(ticker: str) -> dict:
    """Fetch all financial data for a ticker from yfinance."""
    stock = yf.Ticker(ticker)

    info = stock.info or {}
    income_stmt = stock.income_stmt
    balance_sheet = stock.balance_sheet
    cash_flow = stock.cashflow
    history = stock.history(period="1y")
    quarterly_income = stock.quarterly_income_stmt
    quarterly_balance = stock.quarterly_balance_sheet
    quarterly_cashflow = stock.quarterly_cashflow

    return {
        "info": info,
        "income_stmt": income_stmt,
        "balance_sheet": balance_sheet,
        "cash_flow": cash_flow,
        "history": history,
        "quarterly_income": quarterly_income,
        "quarterly_balance": quarterly_balance,
        "quarterly_cashflow": quarterly_cashflow,
        "ticker": ticker.upper(),
    }


def safe_get(df: pd.DataFrame, row: str, col_idx: int = 0):
    """Safely retrieve a value from a DataFrame by row label and column index."""
    try:
        if df is None or df.empty:
            return None
        if row not in df.index:
            return None
        val = df.iloc[:, col_idx].get(row)
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return None
        return float(val)
    except Exception:
        return None


def safe_info(info: dict, key: str):
    """Safely retrieve a value from the info dict."""
    val = info.get(key)
    if val is None:
        return None
    try:
        f = float(val)
        return None if np.isnan(f) else f
    except (TypeError, ValueError):
        return val


def pct(value):
    """Convert decimal to percentage, return None if None."""
    return round(value * 100, 2) if value is not None else None


def ratio(numerator, denominator, decimals=2):
    """Safe division returning rounded result or None."""
    if numerator is None or denominator is None or denominator == 0:
        return None
    return round(numerator / denominator, decimals)
