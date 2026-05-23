"""Chart helpers for the financial ratio dashboard."""
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots


COLORS = {
    "primary": "#0066CC",
    "positive": "#00A878",
    "negative": "#E63946",
    "neutral": "#6C757D",
    "accent": "#F4A261",
    "bg": "#0E1117",
    "card": "#1A1D27",
    "text": "#FAFAFA",
}


def gauge_chart(value, title, min_val=0, max_val=30, thresholds=None, fmt=".1f"):
    """Create a gauge (indicator) chart for a single ratio."""
    if value is None:
        return go.Figure().add_annotation(text="N/A", showarrow=False,
                                          font=dict(size=20, color=COLORS["neutral"]))

    if thresholds is None:
        thresholds = [max_val * 0.33, max_val * 0.66]

    color = COLORS["positive"] if value <= thresholds[0] else (
        COLORS["accent"] if value <= thresholds[1] else COLORS["negative"])

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        number={"suffix": "", "valueformat": fmt, "font": {"size": 28, "color": COLORS["text"]}},
        title={"text": title, "font": {"size": 13, "color": COLORS["neutral"]}},
        gauge={
            "axis": {"range": [min_val, max_val], "tickcolor": COLORS["neutral"]},
            "bar": {"color": color, "thickness": 0.3},
            "bgcolor": COLORS["card"],
            "bordercolor": COLORS["neutral"],
            "steps": [
                {"range": [min_val, thresholds[0]], "color": "#1E3A2F"},
                {"range": [thresholds[0], thresholds[1]], "color": "#3A2E1A"},
                {"range": [thresholds[1], max_val], "color": "#3A1A1A"},
            ],
            "threshold": {
                "line": {"color": "white", "width": 2},
                "thickness": 0.75,
                "value": value,
            },
        },
    ))
    fig.update_layout(
        height=200,
        margin=dict(t=40, b=10, l=20, r=20),
        paper_bgcolor=COLORS["bg"],
        font_color=COLORS["text"],
    )
    return fig


def price_chart(history: pd.DataFrame, ticker: str) -> go.Figure:
    """Candlestick + volume chart for price history."""
    if history is None or history.empty:
        return go.Figure()

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.75, 0.25], vertical_spacing=0.03)

    fig.add_trace(go.Candlestick(
        x=history.index,
        open=history["Open"], high=history["High"],
        low=history["Low"], close=history["Close"],
        name="Price",
        increasing_line_color=COLORS["positive"],
        decreasing_line_color=COLORS["negative"],
    ), row=1, col=1)

    colors = [COLORS["positive"] if c >= o else COLORS["negative"]
              for o, c in zip(history["Open"], history["Close"])]
    fig.add_trace(go.Bar(
        x=history.index, y=history["Volume"],
        name="Volume", marker_color=colors, opacity=0.7,
    ), row=2, col=1)

    fig.update_layout(
        title=f"{ticker} — 1-Year Price & Volume",
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["card"],
        font_color=COLORS["text"],
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        height=420,
        margin=dict(t=50, b=30),
    )
    fig.update_xaxes(gridcolor="#2A2D3A", showgrid=True)
    fig.update_yaxes(gridcolor="#2A2D3A", showgrid=True)
    return fig


def ratio_bar_chart(ratios: dict, title: str, unit: str = "") -> go.Figure:
    """Horizontal bar chart for a group of ratios."""
    filtered = {k: v for k, v in ratios.items()
                if isinstance(v, (int, float)) and v is not None and not np.isnan(v)}
    if not filtered:
        return go.Figure()

    labels = list(filtered.keys())
    values = list(filtered.values())
    colors = [COLORS["positive"] if v >= 0 else COLORS["negative"] for v in values]

    fig = go.Figure(go.Bar(
        x=values, y=labels,
        orientation="h",
        marker_color=colors,
        text=[f"{v:,.2f}{unit}" for v in values],
        textposition="outside",
    ))
    fig.update_layout(
        title=title,
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["card"],
        font_color=COLORS["text"],
        height=max(300, len(labels) * 32 + 80),
        margin=dict(t=50, b=30, l=20, r=100),
        xaxis=dict(gridcolor="#2A2D3A"),
        yaxis=dict(autorange="reversed"),
    )
    return fig


def income_trend_chart(income_stmt: pd.DataFrame) -> go.Figure:
    """Multi-year revenue / gross profit / net income trend."""
    if income_stmt is None or income_stmt.empty:
        return go.Figure()

    rows = {
        "Total Revenue": COLORS["primary"],
        "Gross Profit": COLORS["positive"],
        "Operating Income": COLORS["accent"],
        "Net Income": COLORS["negative"],
    }
    cols = income_stmt.columns[:4]  # up to 4 years
    fig = go.Figure()
    for row, color in rows.items():
        if row in income_stmt.index:
            vals = [income_stmt.loc[row, c] / 1e9 for c in cols]
            fig.add_trace(go.Bar(
                name=row, x=[str(c.year) for c in cols], y=vals,
                marker_color=color,
            ))

    fig.update_layout(
        title="Income Statement Trend (Billions USD)",
        barmode="group",
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["card"],
        font_color=COLORS["text"],
        height=380,
        margin=dict(t=50, b=30),
        yaxis=dict(gridcolor="#2A2D3A", title="USD Billions"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig


def margin_trend_chart(income_stmt: pd.DataFrame) -> go.Figure:
    """Margin % trend over years."""
    if income_stmt is None or income_stmt.empty:
        return go.Figure()

    cols = income_stmt.columns[:4]
    years = [str(c.year) for c in cols]

    def safe_margin(numerator_row, denom_row):
        result = []
        for c in cols:
            try:
                n = income_stmt.loc[numerator_row, c]
                d = income_stmt.loc[denom_row, c]
                result.append(round(n / d * 100, 2) if d else None)
            except Exception:
                result.append(None)
        return result

    fig = go.Figure()
    margin_defs = [
        ("Gross Profit", "Gross Margin", COLORS["positive"]),
        ("Operating Income", "Operating Margin", COLORS["accent"]),
        ("Net Income", "Net Margin", COLORS["primary"]),
    ]
    for num_row, label, color in margin_defs:
        if num_row in income_stmt.index and "Total Revenue" in income_stmt.index:
            vals = safe_margin(num_row, "Total Revenue")
            fig.add_trace(go.Scatter(
                x=years, y=vals, name=label,
                mode="lines+markers",
                line=dict(color=color, width=2),
                marker=dict(size=8),
            ))

    fig.update_layout(
        title="Margin Trends (%)",
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["card"],
        font_color=COLORS["text"],
        height=350,
        margin=dict(t=50, b=30),
        yaxis=dict(gridcolor="#2A2D3A", title="Margin %"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig


def cashflow_waterfall(cashflow: pd.DataFrame) -> go.Figure:
    """Waterfall for operating / investing / financing cash flows."""
    if cashflow is None or cashflow.empty:
        return go.Figure()

    latest = cashflow.iloc[:, 0]
    items = {}
    for label, keys in [
        ("Operating CF", ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]),
        ("Investing CF", ["Investing Cash Flow", "Cash Flow From Continuing Investing Activities"]),
        ("Financing CF", ["Financing Cash Flow", "Cash Flow From Continuing Financing Activities"]),
    ]:
        for k in keys:
            if k in latest.index:
                items[label] = latest[k] / 1e9
                break

    if not items:
        return go.Figure()

    names = list(items.keys())
    values = list(items.values())
    colors = [COLORS["positive"] if v >= 0 else COLORS["negative"] for v in values]

    fig = go.Figure(go.Bar(
        x=names, y=values,
        marker_color=colors,
        text=[f"{v:+.2f}B" for v in values],
        textposition="outside",
    ))
    fig.add_hline(y=0, line_color=COLORS["neutral"], line_dash="dash")
    fig.update_layout(
        title="Cash Flow Summary (Latest Year, Billions USD)",
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["card"],
        font_color=COLORS["text"],
        height=320,
        margin=dict(t=50, b=30),
        yaxis=dict(gridcolor="#2A2D3A"),
    )
    return fig


def spider_chart(ratios_dict: dict) -> go.Figure:
    """Radar / spider chart of normalized key ratios."""
    # Pick key ratios and normalize to 0–100 scale for display
    keys = [
        ("Gross Margin (%)", "Profitability"),
        ("Net Profit Margin (%)", "Profitability"),
        ("ROE (%)", "Profitability"),
        ("Current Ratio", "Liquidity"),
        ("Operating Margin (%)", "Profitability"),
        ("Asset Turnover", "Efficiency & Activity"),
        ("FCF Margin (%)", "Cash Flow"),
        ("Revenue Growth YoY (%)", "Growth"),
    ]

    labels = []
    values = []
    for metric, category in keys:
        val = ratios_dict.get(category, {}).get(metric)
        if val is not None:
            labels.append(metric.replace(" (%)", "").replace(" (", "\n("))
            # Normalize: clamp 0–100
            values.append(max(0, min(100, val if val > 0 else 0)))

    if len(labels) < 3:
        return go.Figure()

    fig = go.Figure(go.Scatterpolar(
        r=values + [values[0]],
        theta=labels + [labels[0]],
        fill="toself",
        line_color=COLORS["primary"],
        fillcolor="rgba(0, 102, 204, 0.2)",
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#2A2D3A"),
            angularaxis=dict(gridcolor="#2A2D3A"),
            bgcolor=COLORS["card"],
        ),
        paper_bgcolor=COLORS["bg"],
        font_color=COLORS["text"],
        title="Key Ratio Radar",
        height=380,
        margin=dict(t=50, b=30),
    )
    return fig
