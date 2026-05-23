"""
Comprehensive financial ratio calculations.
All ratios return None when data is unavailable rather than raising exceptions.
"""
import numpy as np
import pandas as pd
from data import safe_get, safe_info, pct, ratio


# ---------------------------------------------------------------------------
# VALUATION RATIOS
# ---------------------------------------------------------------------------

def get_valuation_ratios(data: dict) -> dict:
    info = data["info"]
    bs = data["balance_sheet"]
    inc = data["income_stmt"]
    cf = data["cash_flow"]

    price = safe_info(info, "currentPrice") or safe_info(info, "regularMarketPrice")
    shares = safe_info(info, "sharesOutstanding")
    market_cap = safe_info(info, "marketCap")

    eps_ttm = safe_info(info, "trailingEps")
    eps_fwd = safe_info(info, "forwardEps")

    # Book value per share
    total_equity = safe_get(bs, "Stockholders Equity") or safe_get(bs, "Common Stock Equity")
    bvps = ratio(total_equity, shares)

    # Revenue
    revenue = safe_get(inc, "Total Revenue")
    revenue_ps = ratio(revenue, shares)

    # EBITDA
    ebitda = safe_info(info, "ebitda")
    if ebitda is None:
        op_income = safe_get(inc, "Operating Income") or safe_get(inc, "EBIT")
        da = safe_get(cf, "Depreciation And Amortization") or safe_get(cf, "Depreciation")
        if op_income and da:
            ebitda = op_income + da

    # Enterprise Value
    ev = safe_info(info, "enterpriseValue")
    total_debt = safe_get(bs, "Total Debt")
    cash = safe_get(bs, "Cash And Cash Equivalents") or safe_get(bs, "Cash")
    if ev is None and market_cap and total_debt and cash:
        ev = market_cap + total_debt - cash

    # FCF
    op_cf = safe_get(cf, "Operating Cash Flow") or safe_get(cf, "Cash Flow From Continuing Operating Activities")
    capex = safe_get(cf, "Capital Expenditure")
    fcf = None
    if op_cf is not None and capex is not None:
        fcf = op_cf + capex  # capex is negative in yfinance
    fcf_ps = ratio(fcf, shares)

    # Dividend yield — compute from dividendRate/price to avoid yfinance unit ambiguity
    div_rate = safe_info(info, "dividendRate")
    div_yield_pct = round(div_rate / price * 100, 2) if (div_rate and price) else None

    return {
        "P/E (Trailing)": ratio(price, eps_ttm),
        "P/E (Forward)": ratio(price, eps_fwd),
        "P/B": safe_info(info, "priceToBook") or ratio(price, bvps),
        "P/S": ratio(market_cap, revenue),
        "P/FCF": ratio(price, fcf_ps),
        "EV/EBITDA": safe_info(info, "enterpriseToEbitda") or ratio(ev, ebitda),
        "EV/Revenue": safe_info(info, "enterpriseToRevenue") or ratio(ev, revenue),
        "EV/EBIT": ratio(ev, safe_get(inc, "Operating Income") or safe_get(inc, "EBIT")),
        "PEG Ratio": safe_info(info, "pegRatio"),
        "Dividend Yield (%)": div_yield_pct,
        "Dividend Rate": div_rate,
        "Market Cap": market_cap,
        "Enterprise Value": ev,
    }


# ---------------------------------------------------------------------------
# PROFITABILITY RATIOS
# ---------------------------------------------------------------------------

def get_profitability_ratios(data: dict) -> dict:
    info = data["info"]
    inc = data["income_stmt"]
    bs = data["balance_sheet"]
    cf = data["cash_flow"]

    revenue = safe_get(inc, "Total Revenue")
    gross_profit = safe_get(inc, "Gross Profit")
    op_income = safe_get(inc, "Operating Income") or safe_get(inc, "EBIT")
    net_income = safe_get(inc, "Net Income")
    ebit = safe_get(inc, "EBIT") or op_income

    total_assets = safe_get(bs, "Total Assets")
    total_equity = safe_get(bs, "Stockholders Equity") or safe_get(bs, "Common Stock Equity")

    # Prev year equity for avg calculation
    total_equity_prev = safe_get(bs, "Stockholders Equity", 1) or safe_get(bs, "Common Stock Equity", 1)
    avg_equity = None
    if total_equity and total_equity_prev:
        avg_equity = (total_equity + total_equity_prev) / 2

    total_assets_prev = safe_get(bs, "Total Assets", 1)
    avg_assets = None
    if total_assets and total_assets_prev:
        avg_assets = (total_assets + total_assets_prev) / 2

    # EBITDA
    da = safe_get(cf, "Depreciation And Amortization") or safe_get(cf, "Depreciation")
    ebitda = None
    if op_income is not None and da is not None:
        ebitda = op_income + da

    # Invested capital for ROIC
    total_debt = safe_get(bs, "Total Debt")
    invested_capital = None
    if total_equity is not None and total_debt is not None:
        invested_capital = total_equity + total_debt

    # NOPAT for ROIC
    tax_rate = None
    income_tax = safe_get(inc, "Tax Provision") or safe_get(inc, "Income Tax Expense")
    pretax_income = safe_get(inc, "Pretax Income")
    if income_tax is not None and pretax_income and pretax_income != 0:
        tax_rate = income_tax / pretax_income
    nopat = None
    if ebit is not None and tax_rate is not None:
        nopat = ebit * (1 - tax_rate)

    return {
        "Gross Margin (%)": pct(ratio(gross_profit, revenue)),
        "Operating Margin (%)": pct(ratio(op_income, revenue)),
        "Net Profit Margin (%)": pct(ratio(net_income, revenue)),
        "EBITDA Margin (%)": pct(ratio(ebitda, revenue)),
        "ROE (%)": pct(ratio(net_income, avg_equity or total_equity)),
        "ROA (%)": pct(ratio(net_income, avg_assets or total_assets)),
        "ROIC (%)": pct(ratio(nopat, invested_capital)),
        "ROCE (%)": pct(ratio(ebit, (total_assets or 0) - (safe_get(bs, "Current Liabilities") or 0) or None)),
        "Return on Revenue (%)": pct(ratio(net_income, revenue)),
        "Tax Rate (%)": pct(tax_rate),
    }


# ---------------------------------------------------------------------------
# LIQUIDITY RATIOS
# ---------------------------------------------------------------------------

def get_liquidity_ratios(data: dict) -> dict:
    bs = data["balance_sheet"]
    info = data["info"]

    current_assets = safe_get(bs, "Current Assets")
    current_liabilities = safe_get(bs, "Current Liabilities")
    cash = safe_get(bs, "Cash And Cash Equivalents") or safe_get(bs, "Cash")
    inventory = safe_get(bs, "Inventory")
    receivables = safe_get(bs, "Accounts Receivable") or safe_get(bs, "Net Receivables")

    quick_assets = None
    if current_assets is not None and inventory is not None:
        quick_assets = current_assets - inventory

    cash_and_equiv = cash
    short_term_inv = safe_get(bs, "Other Short Term Investments") or safe_get(bs, "Short Term Investments")
    if cash_and_equiv is not None and short_term_inv is not None:
        cash_and_equiv += short_term_inv

    return {
        "Current Ratio": safe_info(info, "currentRatio") or ratio(current_assets, current_liabilities),
        "Quick Ratio": safe_info(info, "quickRatio") or ratio(quick_assets, current_liabilities),
        "Cash Ratio": ratio(cash_and_equiv, current_liabilities),
        "Cash & Equivalents": cash,
        "Current Assets": current_assets,
        "Current Liabilities": current_liabilities,
        "Working Capital": (current_assets - current_liabilities) if (current_assets and current_liabilities) else None,
    }


# ---------------------------------------------------------------------------
# LEVERAGE / SOLVENCY RATIOS
# ---------------------------------------------------------------------------

def get_leverage_ratios(data: dict) -> dict:
    bs = data["balance_sheet"]
    inc = data["income_stmt"]
    cf = data["cash_flow"]
    info = data["info"]

    total_debt = safe_get(bs, "Total Debt")
    long_term_debt = safe_get(bs, "Long Term Debt")
    total_equity = safe_get(bs, "Stockholders Equity") or safe_get(bs, "Common Stock Equity")
    total_assets = safe_get(bs, "Total Assets")
    total_liabilities = safe_get(bs, "Total Liabilities Net Minority Interest") or safe_get(bs, "Total Liabilities")

    op_income = safe_get(inc, "Operating Income") or safe_get(inc, "EBIT")
    interest_expense = safe_get(inc, "Interest Expense")
    if interest_expense is not None:
        interest_expense = abs(interest_expense)

    da = safe_get(cf, "Depreciation And Amortization") or safe_get(cf, "Depreciation")
    ebitda = None
    if op_income is not None and da is not None:
        ebitda = op_income + da

    net_income = safe_get(inc, "Net Income")
    op_cf = safe_get(cf, "Operating Cash Flow") or safe_get(cf, "Cash Flow From Continuing Operating Activities")

    return {
        "Debt-to-Equity": safe_info(info, "debtToEquity") or ratio(total_debt, total_equity),
        "Debt-to-Assets": ratio(total_debt, total_assets),
        "Debt-to-Capital": ratio(total_debt, (total_debt + total_equity) if (total_debt and total_equity) else None),
        "Long-term Debt/Equity": ratio(long_term_debt, total_equity),
        "Total Liabilities/Equity": ratio(total_liabilities, total_equity),
        "Interest Coverage": ratio(op_income, interest_expense),
        "EBITDA/Interest": ratio(ebitda, interest_expense),
        "Net Debt/EBITDA": ratio((total_debt or 0) - (safe_get(bs, "Cash And Cash Equivalents") or 0), ebitda),
        "Debt/EBITDA": ratio(total_debt, ebitda),
        "Cash Flow/Debt": ratio(op_cf, total_debt),
        "Equity Multiplier": ratio(total_assets, total_equity),
    }


# ---------------------------------------------------------------------------
# EFFICIENCY / ACTIVITY RATIOS
# ---------------------------------------------------------------------------

def get_efficiency_ratios(data: dict) -> dict:
    inc = data["income_stmt"]
    bs = data["balance_sheet"]
    cf = data["cash_flow"]

    revenue = safe_get(inc, "Total Revenue")
    cogs = safe_get(inc, "Cost Of Revenue")
    total_assets = safe_get(bs, "Total Assets")
    total_assets_prev = safe_get(bs, "Total Assets", 1)
    avg_assets = (total_assets + total_assets_prev) / 2 if (total_assets and total_assets_prev) else total_assets

    inventory = safe_get(bs, "Inventory")
    inventory_prev = safe_get(bs, "Inventory", 1)
    avg_inventory = (inventory + inventory_prev) / 2 if (inventory and inventory_prev) else inventory

    receivables = safe_get(bs, "Accounts Receivable") or safe_get(bs, "Net Receivables")
    receivables_prev = safe_get(bs, "Accounts Receivable", 1) or safe_get(bs, "Net Receivables", 1)
    avg_receivables = (receivables + receivables_prev) / 2 if (receivables and receivables_prev) else receivables

    payables = safe_get(bs, "Accounts Payable")
    payables_prev = safe_get(bs, "Accounts Payable", 1)
    avg_payables = (payables + payables_prev) / 2 if (payables and payables_prev) else payables

    fixed_assets = safe_get(bs, "Net PPE") or safe_get(bs, "Net Property Plant Equipment")
    fixed_assets_prev = safe_get(bs, "Net PPE", 1) or safe_get(bs, "Net Property Plant Equipment", 1)
    avg_fixed = (fixed_assets + fixed_assets_prev) / 2 if (fixed_assets and fixed_assets_prev) else fixed_assets

    inv_turnover = ratio(cogs, avg_inventory)
    rec_turnover = ratio(revenue, avg_receivables)
    pay_turnover = ratio(cogs, avg_payables)

    days_inventory = ratio(365, inv_turnover) if inv_turnover else None
    days_sales = ratio(365, rec_turnover) if rec_turnover else None
    days_payable = ratio(365, pay_turnover) if pay_turnover else None
    cash_conversion = None
    if days_inventory is not None and days_sales is not None and days_payable is not None:
        cash_conversion = round(days_inventory + days_sales - days_payable, 2)

    return {
        "Asset Turnover": ratio(revenue, avg_assets),
        "Fixed Asset Turnover": ratio(revenue, avg_fixed),
        "Inventory Turnover": inv_turnover,
        "Receivables Turnover": rec_turnover,
        "Payables Turnover": pay_turnover,
        "Days Inventory Outstanding": days_inventory,
        "Days Sales Outstanding (DSO)": days_sales,
        "Days Payable Outstanding (DPO)": days_payable,
        "Cash Conversion Cycle": cash_conversion,
    }


# ---------------------------------------------------------------------------
# CASH FLOW RATIOS
# ---------------------------------------------------------------------------

def get_cashflow_ratios(data: dict) -> dict:
    cf = data["cash_flow"]
    inc = data["income_stmt"]
    bs = data["balance_sheet"]
    info = data["info"]

    op_cf = safe_get(cf, "Operating Cash Flow") or safe_get(cf, "Cash Flow From Continuing Operating Activities")
    capex = safe_get(cf, "Capital Expenditure")
    net_income = safe_get(inc, "Net Income")
    revenue = safe_get(inc, "Total Revenue")
    total_debt = safe_get(bs, "Total Debt")
    current_liabilities = safe_get(bs, "Current Liabilities")
    shares = safe_info(info, "sharesOutstanding")
    market_cap = safe_info(info, "marketCap")
    price = safe_info(info, "currentPrice") or safe_info(info, "regularMarketPrice")

    fcf = None
    if op_cf is not None and capex is not None:
        fcf = op_cf + capex  # capex is negative in yfinance

    fcf_ps = ratio(fcf, shares)

    return {
        "Operating CF/Revenue (%)": pct(ratio(op_cf, revenue)),
        "FCF Margin (%)": pct(ratio(fcf, revenue)),
        "FCF/Net Income": ratio(fcf, net_income),
        "Operating CF/Net Income": ratio(op_cf, net_income),
        "Price/FCF": ratio(price, fcf_ps),
        "FCF Yield (%)": pct(ratio(fcf, market_cap)) if market_cap else None,
        "FCF/Debt": ratio(fcf, total_debt),
        "Capex/Revenue (%)": pct(ratio(abs(capex) if capex else None, revenue)),
        "Capex/Operating CF": ratio(abs(capex) if capex else None, op_cf),
        "Operating Cash Flow/Share": ratio(op_cf, shares),
        "Free Cash Flow/Share": fcf_ps,
        "Cash Return on Assets (%)": pct(ratio(op_cf, safe_get(bs, "Total Assets"))),
    }


# ---------------------------------------------------------------------------
# GROWTH RATIOS  (require 2+ years of data)
# ---------------------------------------------------------------------------

def get_growth_ratios(data: dict) -> dict:
    inc = data["income_stmt"]
    cf = data["cash_flow"]
    bs = data["balance_sheet"]
    info = data["info"]

    def yoy_growth(df, row):
        v0 = safe_get(df, row, 0)
        v1 = safe_get(df, row, 1)
        if v0 is not None and v1 is not None and v1 != 0:
            return pct((v0 - v1) / abs(v1))
        return None

    def yoy_growth_3yr(df, row):
        v0 = safe_get(df, row, 0)
        v3 = safe_get(df, row, 3)
        if v0 is not None and v3 is not None and v3 != 0:
            cagr = (abs(v0 / v3) ** (1 / 3) - 1) * (1 if v0 > 0 else -1)
            return pct(cagr)
        return None

    return {
        "Revenue Growth YoY (%)": yoy_growth(inc, "Total Revenue"),
        "Revenue CAGR 3yr (%)": yoy_growth_3yr(inc, "Total Revenue"),
        "Gross Profit Growth YoY (%)": yoy_growth(inc, "Gross Profit"),
        "Operating Income Growth YoY (%)": yoy_growth(inc, "Operating Income"),
        "Net Income Growth YoY (%)": yoy_growth(inc, "Net Income"),
        "EPS Growth YoY (%)": pct(safe_info(info, "earningsGrowth")),
        "Revenue Growth (Fwd, %)": pct(safe_info(info, "revenueGrowth")),
        "FCF Growth YoY (%)": None,  # requires derived FCF — computed below
        "Total Assets Growth YoY (%)": yoy_growth(bs, "Total Assets"),
        "Equity Growth YoY (%)": yoy_growth(bs, "Stockholders Equity") or yoy_growth(bs, "Common Stock Equity"),
    }


# ---------------------------------------------------------------------------
# PER SHARE METRICS
# ---------------------------------------------------------------------------

def get_per_share_metrics(data: dict) -> dict:
    info = data["info"]
    inc = data["income_stmt"]
    bs = data["balance_sheet"]
    cf = data["cash_flow"]

    shares = safe_info(info, "sharesOutstanding")
    revenue = safe_get(inc, "Total Revenue")
    net_income = safe_get(inc, "Net Income")
    op_cf = safe_get(cf, "Operating Cash Flow") or safe_get(cf, "Cash Flow From Continuing Operating Activities")
    capex = safe_get(cf, "Capital Expenditure")
    total_equity = safe_get(bs, "Stockholders Equity") or safe_get(bs, "Common Stock Equity")
    total_debt = safe_get(bs, "Total Debt")
    cash = safe_get(bs, "Cash And Cash Equivalents") or safe_get(bs, "Cash")

    fcf = (op_cf + capex) if (op_cf is not None and capex is not None) else None

    market_cap = safe_info(info, "marketCap")
    price = safe_info(info, "currentPrice") or safe_info(info, "regularMarketPrice")
    net_debt = ((total_debt or 0) - (cash or 0)) if (total_debt or cash) else None

    return {
        "EPS (Trailing)": safe_info(info, "trailingEps"),
        "EPS (Forward)": safe_info(info, "forwardEps"),
        "Revenue/Share": ratio(revenue, shares),
        "Book Value/Share": safe_info(info, "bookValue") or ratio(total_equity, shares),
        "Cash/Share": ratio(cash, shares),
        "Net Debt/Share": ratio(net_debt, shares),
        "Operating CF/Share": ratio(op_cf, shares),
        "FCF/Share": ratio(fcf, shares),
        "Dividend/Share": safe_info(info, "dividendRate"),
        "Shares Outstanding": shares,
        "Shares Float": safe_info(info, "floatShares"),
        "Short % of Float": pct(safe_info(info, "shortPercentOfFloat")),
    }


# ---------------------------------------------------------------------------
# MASTER COLLECTOR
# ---------------------------------------------------------------------------

def compute_all_ratios(data: dict) -> dict:
    return {
        "Valuation": get_valuation_ratios(data),
        "Profitability": get_profitability_ratios(data),
        "Liquidity": get_liquidity_ratios(data),
        "Leverage & Solvency": get_leverage_ratios(data),
        "Efficiency & Activity": get_efficiency_ratios(data),
        "Cash Flow": get_cashflow_ratios(data),
        "Growth": get_growth_ratios(data),
        "Per Share": get_per_share_metrics(data),
    }
