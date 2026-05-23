"""
Financial Ratio Analyzer — Streamlit Dashboard
Complete stock financial ratio analysis with 60+ metrics across 8 categories.
"""
import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf

from data import fetch_stock_data, safe_info
from ratios import compute_all_ratios
from charts import (
    price_chart, ratio_bar_chart, income_trend_chart,
    margin_trend_chart, cashflow_waterfall, spider_chart, gauge_chart,
)

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Financial Ratio Analyzer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  [data-testid="stAppViewContainer"] { background: #0E1117; }
  .metric-card {
    background: #1A1D27; border-radius: 10px; padding: 16px 20px;
    margin-bottom: 8px; border-left: 3px solid #0066CC;
  }
  .metric-label { color: #9BA3AF; font-size: 12px; margin-bottom: 2px; }
  .metric-value { color: #FAFAFA; font-size: 20px; font-weight: 700; }
  .metric-na    { color: #4B5563; font-size: 16px; }
  .section-title {
    font-size: 18px; font-weight: 700; color: #FAFAFA;
    border-bottom: 1px solid #2A2D3A; padding-bottom: 8px; margin: 24px 0 16px;
  }
  .header-band {
    background: linear-gradient(135deg, #0066CC 0%, #003D7A 100%);
    border-radius: 12px; padding: 24px 32px; margin-bottom: 24px;
  }
  .header-band h1 { color: white; margin: 0; font-size: 28px; }
  .header-band p  { color: #B3D4F5; margin: 4px 0 0; font-size: 14px; }
  .tag {
    display: inline-block; background: #2A2D3A; color: #9BA3AF;
    border-radius: 4px; padding: 2px 8px; font-size: 11px; margin-right: 4px;
  }
  div[data-testid="stMetric"] { background: #1A1D27; border-radius: 8px; padding: 12px; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

def fmt_large(val):
    """Format large numbers (billions/millions)."""
    if val is None:
        return "N/A"
    abs_v = abs(val)
    if abs_v >= 1e12:
        return f"${val/1e12:.2f}T"
    if abs_v >= 1e9:
        return f"${val/1e9:.2f}B"
    if abs_v >= 1e6:
        return f"${val/1e6:.2f}M"
    return f"${val:,.0f}"


def fmt_val(val, suffix="", prefix="", decimals=2):
    if val is None:
        return "N/A"
    if isinstance(val, float) and np.isnan(val):
        return "N/A"
    if isinstance(val, (int, float)):
        return f"{prefix}{val:,.{decimals}f}{suffix}"
    return str(val)


def color_for(val, good_direction="high", warn_thresh=None, bad_thresh=None):
    """Return a CSS color string based on value magnitude."""
    if val is None:
        return "#6C757D"
    if good_direction == "high":
        if warn_thresh and val < warn_thresh:
            return "#E63946"
        return "#00A878"
    else:  # lower is better (e.g., P/E, D/E)
        if bad_thresh and val > bad_thresh:
            return "#E63946"
        if warn_thresh and val > warn_thresh:
            return "#F4A261"
        return "#00A878"


def metric_card(label, value, suffix="", prefix="", good_direction="high",
                warn_thresh=None, bad_thresh=None):
    display = fmt_val(value, suffix, prefix)
    if display == "N/A":
        color = "#4B5563"
        cls = "metric-na"
    else:
        color = color_for(value, good_direction, warn_thresh, bad_thresh)
        cls = "metric-value"
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">{label}</div>
      <div class="{cls}" style="color:{color}">{display}</div>
    </div>""", unsafe_allow_html=True)


def render_ratio_group(ratios: dict, config: list):
    """
    config: list of (label_key, display_label, suffix, prefix, good_direction,
                     warn_thresh, bad_thresh)
    """
    cols = st.columns(4)
    for i, item in enumerate(config):
        key = item[0]
        label = item[1] if len(item) > 1 else key
        suffix = item[2] if len(item) > 2 else ""
        prefix = item[3] if len(item) > 3 else ""
        good_dir = item[4] if len(item) > 4 else "high"
        warn = item[5] if len(item) > 5 else None
        bad = item[6] if len(item) > 6 else None
        with cols[i % 4]:
            metric_card(label, ratios.get(key), suffix, prefix, good_dir, warn, bad)


def section(title):
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 📊 Financial Ratio Analyzer")
    st.markdown("---")

    ticker_input = st.text_input(
        "Stock Ticker",
        value="AAPL",
        placeholder="e.g. AAPL, MSFT, TSLA",
        help="Enter a valid stock ticker symbol",
    ).upper().strip()

    compare_input = st.text_input(
        "Compare Ticker (optional)",
        value="",
        placeholder="e.g. MSFT",
    ).upper().strip()

    analyze_btn = st.button("Analyze", type="primary", use_container_width=True)

    st.markdown("---")
    st.markdown("### Display Options")
    show_charts = st.toggle("Show Charts", value=True)
    show_raw_data = st.toggle("Show Raw Financials", value=False)

    st.markdown("---")
    st.markdown("### About")
    st.markdown("""
    Analyzes **60+ financial ratios** across:
    - Valuation
    - Profitability
    - Liquidity
    - Leverage & Solvency
    - Efficiency & Activity
    - Cash Flow
    - Growth
    - Per Share Metrics

    *Data sourced from Yahoo Finance via yfinance.*
    """)


# ── Main content ──────────────────────────────────────────────────────────────

st.markdown("""
<div class="header-band">
  <h1>📊 Financial Ratio Analyzer</h1>
  <p>Complete fundamental analysis — valuation, profitability, liquidity, leverage, efficiency, cash flow & growth</p>
</div>
""", unsafe_allow_html=True)

if not ticker_input or not analyze_btn:
    st.info("Enter a stock ticker in the sidebar and click **Analyze** to begin.")
    st.stop()


# ── Data fetch ────────────────────────────────────────────────────────────────

@st.cache_data(ttl=900)
def load_data(ticker):
    return fetch_stock_data(ticker)


with st.spinner(f"Fetching data for **{ticker_input}**..."):
    try:
        data = load_data(ticker_input)
    except Exception as e:
        st.error(f"Failed to fetch data for **{ticker_input}**: {e}")
        st.stop()

info = data["info"]
if not info:
    st.error(f"No data found for ticker **{ticker_input}**. Please check the symbol.")
    st.stop()

all_ratios = compute_all_ratios(data)

compare_data = None
compare_ratios = None
if compare_input and compare_input != ticker_input:
    with st.spinner(f"Fetching comparison data for **{compare_input}**..."):
        try:
            compare_data = load_data(compare_input)
            compare_ratios = compute_all_ratios(compare_data)
        except Exception:
            st.warning(f"Could not load comparison data for {compare_input}.")


# ── Company Header ────────────────────────────────────────────────────────────

name = info.get("longName", ticker_input)
sector = info.get("sector", "N/A")
industry = info.get("industry", "N/A")
exchange = info.get("exchange", "")
currency = info.get("currency", "USD")
price = safe_info(info, "currentPrice") or safe_info(info, "regularMarketPrice")
prev_close = safe_info(info, "previousClose")
change = None
change_pct = None
if price and prev_close and prev_close != 0:
    change = price - prev_close
    change_pct = change / prev_close * 100

c1, c2 = st.columns([2, 1])
with c1:
    st.markdown(f"## {name} ({ticker_input})")
    st.markdown(f'<span class="tag">{exchange}</span>'
                f'<span class="tag">{sector}</span>'
                f'<span class="tag">{industry}</span>'
                f'<span class="tag">{currency}</span>', unsafe_allow_html=True)
with c2:
    if price:
        arrow = "▲" if (change or 0) >= 0 else "▼"
        clr = "#00A878" if (change or 0) >= 0 else "#E63946"
        st.markdown(
            f"<div style='text-align:right'>"
            f"<span style='font-size:32px;font-weight:700;color:#FAFAFA'>{price:,.2f}</span>"
            f"<span style='font-size:14px;color:{clr};margin-left:8px'>"
            f"{arrow} {abs(change or 0):.2f} ({abs(change_pct or 0):.2f}%)</span>"
            f"</div>", unsafe_allow_html=True,
        )

st.markdown("---")

# ── Tabs ──────────────────────────────────────────────────────────────────────

tabs = st.tabs([
    "Overview", "Valuation", "Profitability", "Liquidity",
    "Leverage", "Efficiency", "Cash Flow", "Growth", "Per Share",
    "Compare", "Raw Data",
])

# ─── TAB: Overview ────────────────────────────────────────────────────────────
with tabs[0]:
    section("Key Highlights")

    v = all_ratios["Valuation"]
    p = all_ratios["Profitability"]
    l = all_ratios["Liquidity"]
    lev = all_ratios["Leverage & Solvency"]
    cf = all_ratios["Cash Flow"]

    cols = st.columns(4)
    highlights = [
        ("Market Cap", fmt_large(v.get("Market Cap")), ""),
        ("P/E (Trailing)", fmt_val(v.get("P/E (Trailing)")), "lower is cheaper"),
        ("P/E (Forward)", fmt_val(v.get("P/E (Forward)")), ""),
        ("EV/EBITDA", fmt_val(v.get("EV/EBITDA")), ""),
        ("Net Margin", fmt_val(p.get("Net Profit Margin (%)"), suffix="%"), ""),
        ("ROE", fmt_val(p.get("ROE (%)"), suffix="%"), ""),
        ("Current Ratio", fmt_val(l.get("Current Ratio")), ">1 is healthy"),
        ("D/E Ratio", fmt_val(lev.get("Debt-to-Equity")), "lower is safer"),
        ("FCF Yield", fmt_val(cf.get("FCF Yield (%)"), suffix="%"), ""),
        ("Gross Margin", fmt_val(p.get("Gross Margin (%)"), suffix="%"), ""),
        ("EV/Revenue", fmt_val(v.get("EV/Revenue")), ""),
        ("Interest Coverage", fmt_val(lev.get("Interest Coverage")), ">3 is safe"),
    ]
    for i, (lbl, val, tip) in enumerate(highlights):
        with cols[i % 4]:
            st.metric(label=lbl, value=val, help=tip)

    if show_charts:
        st.markdown("---")
        section("Price History")
        st.plotly_chart(price_chart(data["history"], ticker_input), use_container_width=True, key="ov_price")

        col1, col2 = st.columns(2)
        with col1:
            section("Income Trend")
            st.plotly_chart(income_trend_chart(data["income_stmt"]), use_container_width=True, key="ov_income")
        with col2:
            section("Margin Trends")
            st.plotly_chart(margin_trend_chart(data["income_stmt"]), use_container_width=True, key="ov_margins")

        col3, col4 = st.columns(2)
        with col3:
            section("Cash Flow Summary")
            st.plotly_chart(cashflow_waterfall(data["cash_flow"]), use_container_width=True, key="ov_cf")
        with col4:
            section("Ratio Radar")
            st.plotly_chart(spider_chart(all_ratios), use_container_width=True, key="ov_radar")

    # Business summary
    summary = info.get("longBusinessSummary")
    if summary:
        with st.expander("Business Summary"):
            st.write(summary)


# ─── TAB: Valuation ───────────────────────────────────────────────────────────
with tabs[1]:
    section("Valuation Ratios")
    v = all_ratios["Valuation"]

    render_ratio_group(v, [
        ("P/E (Trailing)", "P/E Trailing", "", "", "low", 25, 40),
        ("P/E (Forward)", "P/E Forward", "", "", "low", 20, 35),
        ("P/B", "Price/Book", "x", "", "low", 3, 8),
        ("P/S", "Price/Sales", "x", "", "low", 5, 15),
        ("P/FCF", "Price/FCF", "x", "", "low", 20, 40),
        ("EV/EBITDA", "EV/EBITDA", "x", "", "low", 12, 25),
        ("EV/Revenue", "EV/Revenue", "x", "", "low", 5, 15),
        ("EV/EBIT", "EV/EBIT", "x", "", "low", 15, 30),
        ("PEG Ratio", "PEG Ratio", "x", "", "low", 1, 2),
        ("Dividend Yield (%)", "Dividend Yield", "%", "", "high"),
        ("Dividend Rate", "Annual Dividend", "", "$", "high"),
    ])

    if show_charts:
        chart_vals = {k: v[k] for k in ["P/E (Trailing)", "P/E (Forward)", "P/B", "P/S", "EV/EBITDA", "EV/Revenue"]
                      if v.get(k) is not None}
        if chart_vals:
            st.plotly_chart(ratio_bar_chart(chart_vals, "Valuation Multiples", "x"), use_container_width=True, key="val_bar")


# ─── TAB: Profitability ───────────────────────────────────────────────────────
with tabs[2]:
    section("Profitability Ratios")
    p = all_ratios["Profitability"]

    render_ratio_group(p, [
        ("Gross Margin (%)", "Gross Margin", "%"),
        ("Operating Margin (%)", "Operating Margin", "%"),
        ("Net Profit Margin (%)", "Net Margin", "%"),
        ("EBITDA Margin (%)", "EBITDA Margin", "%"),
        ("ROE (%)", "Return on Equity", "%"),
        ("ROA (%)", "Return on Assets", "%"),
        ("ROIC (%)", "Return on Inv. Capital", "%"),
        ("ROCE (%)", "Return on Capital Employed", "%"),
        ("Return on Revenue (%)", "Return on Revenue", "%"),
        ("Tax Rate (%)", "Effective Tax Rate", "%", "", "low"),
    ])

    if show_charts:
        col1, col2 = st.columns(2)
        with col1:
            margin_data = {k: p[k] for k in ["Gross Margin (%)", "Operating Margin (%)", "Net Profit Margin (%)", "EBITDA Margin (%)"]
                           if p.get(k) is not None}
            if margin_data:
                st.plotly_chart(ratio_bar_chart(margin_data, "Margin Ratios (%)", "%"), use_container_width=True, key="prof_margins")
        with col2:
            return_data = {k: p[k] for k in ["ROE (%)", "ROA (%)", "ROIC (%)", "ROCE (%)"]
                           if p.get(k) is not None}
            if return_data:
                st.plotly_chart(ratio_bar_chart(return_data, "Return Ratios (%)", "%"), use_container_width=True, key="prof_returns")

        st.plotly_chart(margin_trend_chart(data["income_stmt"]), use_container_width=True, key="prof_trend")


# ─── TAB: Liquidity ───────────────────────────────────────────────────────────
with tabs[3]:
    section("Liquidity Ratios")
    l = all_ratios["Liquidity"]

    col1, col2, col3 = st.columns(3)
    with col1:
        metric_card("Current Ratio", l.get("Current Ratio"), good_direction="high", warn_thresh=1.0, bad_thresh=0.5)
    with col2:
        metric_card("Quick Ratio", l.get("Quick Ratio"), good_direction="high", warn_thresh=0.8, bad_thresh=0.5)
    with col3:
        metric_card("Cash Ratio", l.get("Cash Ratio"), good_direction="high", warn_thresh=0.5)

    section("Balance Sheet Liquidity")
    col4, col5, col6, col7 = st.columns(4)
    with col4:
        metric_card("Cash & Equivalents", l.get("Cash & Equivalents"),
                    prefix="$" if l.get("Cash & Equivalents") else "")
    with col5:
        metric_card("Current Assets", l.get("Current Assets"))
    with col6:
        metric_card("Current Liabilities", l.get("Current Liabilities"))
    with col7:
        metric_card("Working Capital", l.get("Working Capital"))

    st.markdown("**Liquidity Rule of Thumb:**")
    st.markdown("""
    | Ratio | Healthy | Caution | Risk |
    |---|---|---|---|
    | Current Ratio | > 1.5 | 1.0 – 1.5 | < 1.0 |
    | Quick Ratio | > 1.0 | 0.5 – 1.0 | < 0.5 |
    | Cash Ratio | > 0.5 | 0.2 – 0.5 | < 0.2 |
    """)

    if show_charts:
        gauge_vals = [
            ("Current Ratio", l.get("Current Ratio"), 0, 4, [1, 2]),
            ("Quick Ratio", l.get("Quick Ratio"), 0, 3, [0.8, 1.5]),
            ("Cash Ratio", l.get("Cash Ratio"), 0, 2, [0.5, 1.0]),
        ]
        gcols = st.columns(3)
        for i, (title, val, mn, mx, thresh) in enumerate(gauge_vals):
            with gcols[i]:
                st.plotly_chart(gauge_chart(val, title, mn, mx, thresh), use_container_width=True, key=f"liq_gauge_{i}")


# ─── TAB: Leverage ────────────────────────────────────────────────────────────
with tabs[4]:
    section("Leverage & Solvency Ratios")
    lev = all_ratios["Leverage & Solvency"]

    render_ratio_group(lev, [
        ("Debt-to-Equity", "Debt/Equity", "x", "", "low", 1.5, 3),
        ("Debt-to-Assets", "Debt/Assets", "x", "", "low", 0.4, 0.7),
        ("Debt-to-Capital", "Debt/Capital", "x", "", "low", 0.4, 0.7),
        ("Long-term Debt/Equity", "LT Debt/Equity", "x", "", "low", 1, 2),
        ("Total Liabilities/Equity", "Total Liab/Equity", "x", "", "low", 2, 4),
        ("Interest Coverage", "Interest Coverage", "x", "", "high", 3, 1.5),
        ("EBITDA/Interest", "EBITDA/Interest", "x", "", "high", 3, 1.5),
        ("Net Debt/EBITDA", "Net Debt/EBITDA", "x", "", "low", 2, 4),
        ("Debt/EBITDA", "Debt/EBITDA", "x", "", "low", 2.5, 4),
        ("Cash Flow/Debt", "CF Coverage", "x", "", "high", 0.2, 0.1),
        ("Equity Multiplier", "Equity Multiplier", "x", "", "low", 3, 6),
    ])

    if show_charts:
        chart_lev = {k: lev[k] for k in ["Debt-to-Equity", "Debt-to-Assets", "Net Debt/EBITDA", "Debt/EBITDA", "Interest Coverage"]
                     if lev.get(k) is not None}
        if chart_lev:
            st.plotly_chart(ratio_bar_chart(chart_lev, "Leverage Ratios"), use_container_width=True, key="lev_bar")


# ─── TAB: Efficiency ─────────────────────────────────────────────────────────
with tabs[5]:
    section("Efficiency & Activity Ratios")
    eff = all_ratios["Efficiency & Activity"]

    render_ratio_group(eff, [
        ("Asset Turnover", "Asset Turnover", "x", "", "high"),
        ("Fixed Asset Turnover", "Fixed Asset Turnover", "x", "", "high"),
        ("Inventory Turnover", "Inventory Turnover", "x", "", "high"),
        ("Receivables Turnover", "Receivables Turnover", "x", "", "high"),
        ("Payables Turnover", "Payables Turnover", "x", "", "high"),
        ("Days Inventory Outstanding", "Days Inventory", " days", "", "low", 60, 120),
        ("Days Sales Outstanding (DSO)", "Days Sales Out.", " days", "", "low", 45, 90),
        ("Days Payable Outstanding (DPO)", "Days Payable", " days", "", "high"),
        ("Cash Conversion Cycle", "Cash Conv. Cycle", " days", "", "low", 30, 60),
    ])

    if show_charts:
        col1, col2 = st.columns(2)
        with col1:
            turnover_data = {k: eff[k] for k in ["Asset Turnover", "Fixed Asset Turnover", "Inventory Turnover", "Receivables Turnover"]
                             if eff.get(k) is not None}
            if turnover_data:
                st.plotly_chart(ratio_bar_chart(turnover_data, "Turnover Ratios (×)"), use_container_width=True, key="eff_turnover")
        with col2:
            days_data = {k: eff[k] for k in ["Days Inventory Outstanding", "Days Sales Outstanding (DSO)", "Days Payable Outstanding (DPO)", "Cash Conversion Cycle"]
                         if eff.get(k) is not None}
            if days_data:
                st.plotly_chart(ratio_bar_chart(days_data, "Days Ratios"), use_container_width=True, key="eff_days")


# ─── TAB: Cash Flow ───────────────────────────────────────────────────────────
with tabs[6]:
    section("Cash Flow Ratios")
    cf = all_ratios["Cash Flow"]

    render_ratio_group(cf, [
        ("Operating CF/Revenue (%)", "Operating CF Margin", "%"),
        ("FCF Margin (%)", "FCF Margin", "%"),
        ("FCF/Net Income", "FCF Quality", "x", "", "high", 0.8, 0.5),
        ("Operating CF/Net Income", "CF/Net Income", "x", "", "high", 0.8, 0.5),
        ("Price/FCF", "P/FCF", "x", "", "low", 20, 35),
        ("FCF Yield (%)", "FCF Yield", "%", "", "high"),
        ("FCF/Debt", "FCF/Debt", "x", "", "high", 0.1, 0.05),
        ("Capex/Revenue (%)", "Capex Intensity", "%", "", "low"),
        ("Capex/Operating CF", "Capex/Op CF", "x", "", "low", 0.5, 0.8),
        ("Operating Cash Flow/Share", "Op CF/Share", "", "$"),
        ("Free Cash Flow/Share", "FCF/Share", "", "$"),
        ("Cash Return on Assets (%)", "Cash ROA", "%"),
    ])

    if show_charts:
        st.plotly_chart(cashflow_waterfall(data["cash_flow"]), use_container_width=True, key="cf_waterfall")
        cf_chart = {k: cf[k] for k in ["Operating CF/Revenue (%)", "FCF Margin (%)", "FCF Yield (%)"]
                    if cf.get(k) is not None}
        if cf_chart:
            st.plotly_chart(ratio_bar_chart(cf_chart, "Cash Flow Margin Ratios (%)", "%"), use_container_width=True, key="cf_bar")


# ─── TAB: Growth ──────────────────────────────────────────────────────────────
with tabs[7]:
    section("Growth Ratios")
    g = all_ratios["Growth"]

    render_ratio_group(g, [
        ("Revenue Growth YoY (%)", "Revenue Growth YoY", "%"),
        ("Revenue CAGR 3yr (%)", "Revenue CAGR (3yr)", "%"),
        ("Gross Profit Growth YoY (%)", "Gross Profit Growth", "%"),
        ("Operating Income Growth YoY (%)", "Op. Income Growth", "%"),
        ("Net Income Growth YoY (%)", "Net Income Growth", "%"),
        ("EPS Growth YoY (%)", "EPS Growth", "%"),
        ("Revenue Growth (Fwd, %)", "Fwd Revenue Growth", "%"),
        ("Total Assets Growth YoY (%)", "Total Assets Growth", "%"),
        ("Equity Growth YoY (%)", "Equity Growth YoY", "%"),
    ])

    if show_charts:
        g_chart = {k: g[k] for k in g if g[k] is not None}
        if g_chart:
            st.plotly_chart(ratio_bar_chart(g_chart, "Growth Rates (%)", "%"), use_container_width=True, key="growth_bar")
        st.plotly_chart(income_trend_chart(data["income_stmt"]), use_container_width=True, key="growth_income")


# ─── TAB: Per Share ───────────────────────────────────────────────────────────
with tabs[8]:
    section("Per Share Metrics")
    ps = all_ratios["Per Share"]

    render_ratio_group(ps, [
        ("EPS (Trailing)", "EPS Trailing", "", "$"),
        ("EPS (Forward)", "EPS Forward", "", "$"),
        ("Revenue/Share", "Revenue/Share", "", "$"),
        ("Book Value/Share", "Book Value/Share", "", "$"),
        ("Cash/Share", "Cash/Share", "", "$"),
        ("Net Debt/Share", "Net Debt/Share", "", "$"),
        ("Operating CF/Share", "Operating CF/Share", "", "$"),
        ("FCF/Share", "FCF/Share", "", "$"),
        ("Dividend/Share", "Dividend/Share", "", "$"),
    ])

    section("Share Structure")
    col1, col2, col3 = st.columns(3)
    with col1:
        shares = ps.get("Shares Outstanding")
        metric_card("Shares Outstanding", fmt_large(shares) if shares else None)
    with col2:
        flt = ps.get("Shares Float")
        metric_card("Shares Float", fmt_large(flt) if flt else None)
    with col3:
        metric_card("Short % of Float", ps.get("Short % of Float"), suffix="%")


# ─── TAB: Compare ─────────────────────────────────────────────────────────────
with tabs[9]:
    if not compare_ratios:
        st.info("Enter a second ticker in the sidebar to compare.")
    else:
        section(f"Side-by-Side Comparison: {ticker_input} vs {compare_input}")

        categories = list(all_ratios.keys())
        selected_cat = st.selectbox("Category", categories)

        r1 = all_ratios[selected_cat]
        r2 = compare_ratios[selected_cat]

        common_keys = [k for k in r1 if isinstance(r1.get(k), (int, float, type(None)))]

        rows = []
        for k in common_keys:
            v1 = r1.get(k)
            v2 = r2.get(k)
            rows.append({
                "Metric": k,
                ticker_input: fmt_val(v1) if v1 is not None else "N/A",
                compare_input: fmt_val(v2) if v2 is not None else "N/A",
            })

        if rows:
            df_compare = pd.DataFrame(rows).set_index("Metric")
            st.dataframe(df_compare, use_container_width=True)

        if show_charts:
            num_rows = {k: (r1.get(k), r2.get(k)) for k in common_keys
                        if isinstance(r1.get(k), (int, float)) and r1.get(k) is not None
                        and isinstance(r2.get(k), (int, float)) and r2.get(k) is not None}
            if num_rows:
                import plotly.graph_objects as go
                keys = list(num_rows.keys())[:12]
                v1s = [num_rows[k][0] for k in keys]
                v2s = [num_rows[k][1] for k in keys]
                fig = go.Figure(data=[
                    go.Bar(name=ticker_input, x=keys, y=v1s, marker_color="#0066CC"),
                    go.Bar(name=compare_input, x=keys, y=v2s, marker_color="#F4A261"),
                ])
                fig.update_layout(
                    barmode="group",
                    title=f"{selected_cat}: {ticker_input} vs {compare_input}",
                    paper_bgcolor="#0E1117",
                    plot_bgcolor="#1A1D27",
                    font_color="#FAFAFA",
                    height=400,
                    xaxis=dict(tickangle=-30, gridcolor="#2A2D3A"),
                    yaxis=dict(gridcolor="#2A2D3A"),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02),
                )
                st.plotly_chart(fig, use_container_width=True, key="cmp_bar")


# ─── TAB: Raw Data ────────────────────────────────────────────────────────────
with tabs[10]:
    if not show_raw_data:
        st.info("Enable **Show Raw Financials** in the sidebar to view raw financial statements.")
    else:
        section("All Computed Ratios")
        for cat, ratios_group in all_ratios.items():
            with st.expander(cat):
                df = pd.DataFrame.from_dict(
                    {k: [v] for k, v in ratios_group.items()},
                    orient="columns",
                ).T.rename(columns={0: "Value"})
                st.dataframe(df, use_container_width=True)

        section("Income Statement")
        if data["income_stmt"] is not None and not data["income_stmt"].empty:
            st.dataframe(data["income_stmt"].style.format("{:,.0f}", na_rep="N/A"),
                         use_container_width=True)

        section("Balance Sheet")
        if data["balance_sheet"] is not None and not data["balance_sheet"].empty:
            st.dataframe(data["balance_sheet"].style.format("{:,.0f}", na_rep="N/A"),
                         use_container_width=True)

        section("Cash Flow Statement")
        if data["cash_flow"] is not None and not data["cash_flow"].empty:
            st.dataframe(data["cash_flow"].style.format("{:,.0f}", na_rep="N/A"),
                         use_container_width=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#4B5563;font-size:12px'>"
    "Data provided by Yahoo Finance via yfinance · For informational purposes only · Not financial advice"
    "</div>",
    unsafe_allow_html=True,
)
