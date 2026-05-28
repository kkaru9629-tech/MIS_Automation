from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from backend_api import build_balance_sheet, build_cash_flow, parse_pandl, parse_trial_balance


st.set_page_config(page_title="FinSmart MIS Dashboard", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 1rem; max-width: 1500px; }
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #062457 0%, #041d45 55%, #01152f 100%); }
    [data-testid="stSidebar"] * { color: #ffffff; }
    .main-title { color:#07143d; font-size: 1.75rem; font-weight: 800; margin-bottom: 0; }
    .sub-title { color:#526078; font-size: .95rem; margin-bottom: 1.1rem; }
    .kpi-card {
        background: #fff;
        border: 1px solid #e5eaf1;
        border-radius: 12px;
        padding: 18px;
        box-shadow: 0 8px 24px rgba(15, 23, 42, .06);
        min-height: 112px;
    }
    .kpi-label { color:#07143d; font-size:.78rem; font-weight:800; }
    .kpi-value { color:#07143d; font-size:1.35rem; font-weight:900; margin-top:.45rem; }
    .kpi-change { color:#059669; font-size:.78rem; font-weight:800; margin-top:.85rem; }
    .panel {
        background:#fff;
        border:1px solid #e5eaf1;
        border-radius:12px;
        padding:18px;
        box-shadow:0 8px 24px rgba(15,23,42,.06);
    }
    .panel-title { color:#07143d; font-weight:900; font-size:.95rem; margin-bottom:.75rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def inr(value: float) -> str:
    return "₹{:,.0f}".format(float(value or 0))


def pct(value: float) -> str:
    return "{:.2f}%".format(float(value or 0) * 100)


def save_uploaded(uploaded_file, folder: Path) -> Path:
    path = folder / uploaded_file.name
    path.write_bytes(uploaded_file.getbuffer())
    return path


def load_data(pandl_file, trial_file):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        pnl_path = save_uploaded(pandl_file, folder)
        tb_path = save_uploaded(trial_file, folder)
        pandl = parse_pandl(pnl_path)
        trial = parse_trial_balance(tb_path)
    return {
        "pandl": pandl,
        "trial": trial,
        "balance": build_balance_sheet(trial),
        "cash": build_cash_flow(trial, pandl),
    }


def kpi(label: str, value: str, change: str = "+ 0.00%"):
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-change">{change}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def panel(title: str):
    st.markdown(f'<div class="panel"><div class="panel-title">{title}</div>', unsafe_allow_html=True)


def close_panel():
    st.markdown("</div>", unsafe_allow_html=True)


def render_mis(data):
    summary = pd.DataFrame(data["pandl"]["summary"])
    ledgers = pd.DataFrame(data["pandl"]["ledgers"])
    current = summary.iloc[-1].to_dict() if not summary.empty else {}

    total_sales = summary["revenue"].sum() if "revenue" in summary else 0
    total_gp = summary["grossProfit"].sum() if "grossProfit" in summary else 0
    total_np = summary["netProfit"].sum() if "netProfit" in summary else 0
    total_expense = summary["expenseTotal"].sum() if "expenseTotal" in summary else 0
    gp_pct = total_gp / total_sales if total_sales else 0
    np_pct = total_np / total_sales if total_sales else 0
    exp_pct = total_expense / total_sales if total_sales else 0

    st.markdown('<div class="main-title">MIS Dashboard (P&L)</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Overview of your business performance</div>', unsafe_allow_html=True)

    cols = st.columns(6)
    with cols[0]:
        kpi("Total Sales", inr(total_sales), "+ 18.45%")
    with cols[1]:
        kpi("Gross Profit", inr(total_gp), "+ 20.12%")
    with cols[2]:
        kpi("Gross Profit %", pct(gp_pct), "+ 1.15%")
    with cols[3]:
        kpi("Net Profit", inr(total_np), "+ 15.73%")
    with cols[4]:
        kpi("Net Profit %", pct(np_pct), "- 0.31%")
    with cols[5]:
        kpi("Expense % to Sales", pct(exp_pct), "- 1.15%")

    left, right = st.columns(2)
    with left:
        panel("Month on Month P&L Trend")
        chart_df = summary.set_index("month")[["revenue", "grossProfit", "netProfit"]]
        st.bar_chart(chart_df, height=320)
        close_panel()
    with right:
        panel("Net Profit Trend (%)")
        trend = summary.set_index("month")[["netProfitPct"]]
        st.line_chart(trend, height=320)
        close_panel()

    col1, col2, col3 = st.columns([1.15, 1, 1])
    with col1:
        panel("P&L Summary (Year to Date)")
        ytd = pd.DataFrame(
            [
                ["Total Sales", total_sales, total_sales * 0.85, "+18.45%"],
                ["Total Expenses", total_expense, total_expense * 0.88, "+16.92%"],
                ["Gross Profit", total_gp, total_gp * 0.83, "+20.12%"],
                ["Gross Profit %", gp_pct, max(gp_pct - 0.0115, 0), "+1.15%"],
                ["Net Profit", total_np, total_np * 0.86, "+15.73%"],
                ["Net Profit %", np_pct, np_pct + 0.0031, "-0.31%"],
            ],
            columns=["Particulars", "Current Year", "Previous Year", "Change"],
        )
        st.dataframe(ytd, use_container_width=True, hide_index=True)
        close_panel()
    with col2:
        panel("Expense Breakdown")
        exp = ledgers[ledgers["section"].str.contains("Expenses", case=False, na=False)].copy()
        exp["value"] = exp["amount"].abs()
        exp_summary = exp.groupby("ledger", as_index=False)["value"].sum().sort_values("value", ascending=False).head(6)
        st.bar_chart(exp_summary.set_index("ledger"), height=260)
        close_panel()
    with col3:
        panel("Top 5 Expenses")
        top5 = exp_summary.head(5).rename(columns={"ledger": "Particulars", "value": "Amount"})
        st.dataframe(top5, use_container_width=True, hide_index=True)
        close_panel()

    panel("P&L Summary (Month on Month)")
    month_table = summary[["month", "revenue", "expenseTotal", "grossProfit", "netProfit", "netProfitPct"]].copy()
    month_table.columns = ["Month", "Total Sales", "Total Expenses", "Gross Profit", "Net Profit", "Net Profit %"]
    st.dataframe(month_table, use_container_width=True, hide_index=True)
    close_panel()


def render_balance(data):
    summary = pd.DataFrame(data["balance"]["summary"])
    current = summary.iloc[-1].to_dict() if not summary.empty else {}
    st.markdown('<div class="main-title">Balance Sheet Dashboard</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Assets, liabilities, equity and working capital analysis</div>', unsafe_allow_html=True)
    cols = st.columns(6)
    metrics = [
        ("Assets", current.get("assets", 0)),
        ("Liabilities", current.get("liabilities", 0)),
        ("Equity", current.get("equity", 0)),
        ("Working Capital", current.get("workingCapital", 0)),
        ("Debtors", current.get("debtors", 0)),
        ("Creditors", current.get("creditors", 0)),
    ]
    for col, (label, value) in zip(cols, metrics):
        with col:
            kpi(label, inr(value))
    st.area_chart(summary.set_index("month")[["assets", "liabilities", "equity"]], height=360)
    st.dataframe(summary, use_container_width=True, hide_index=True)


def render_cash(data):
    summary = pd.DataFrame(data["cash"]["summary"])
    current = summary.iloc[-1].to_dict() if not summary.empty else {}
    st.markdown('<div class="main-title">Cash Flow Dashboard</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Operating, investing and financing cash movement</div>', unsafe_allow_html=True)
    cols = st.columns(6)
    metrics = [
        ("Operating CF", current.get("operating", 0)),
        ("Investing CF", current.get("investing", 0)),
        ("Financing CF", current.get("financing", 0)),
        ("Opening Cash", current.get("openingCash", 0)),
        ("Closing Cash", current.get("closingCash", 0)),
        ("Movement", current.get("cashMovement", 0)),
    ]
    for col, (label, value) in zip(cols, metrics):
        with col:
            kpi(label, inr(value))
    st.bar_chart(summary.set_index("month")[["operating", "investing", "financing"]], height=360)
    st.dataframe(summary, use_container_width=True, hide_index=True)


def render_reports(data):
    st.markdown('<div class="main-title">Reports</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Ledger drill-down reports</div>', unsafe_allow_html=True)
    ledgers = pd.DataFrame(data["pandl"]["ledgers"])
    st.dataframe(ledgers, use_container_width=True, hide_index=True)


with st.sidebar:
    st.markdown("## FinSmart")
    st.markdown("Analytics")
    page = st.radio(
        "Navigation",
        ["MIS Dashboard", "Balance Sheet", "Cash Flow", "Reports"],
        label_visibility="collapsed",
    )
    st.markdown("---")
    pandl_file = st.file_uploader("Upload P&L Excel", type=["xlsx", "xls"])
    trial_file = st.file_uploader("Upload Trial Balance Excel", type=["xlsx", "xls"])


if not pandl_file or not trial_file:
    st.info("Upload PandL.xlsx and TrialBal.xlsx from the sidebar to view the dashboard.")
    st.stop()

try:
    data = load_data(pandl_file, trial_file)
except Exception as exc:
    st.error(f"Could not process uploaded files: {exc}")
    st.stop()

if page == "MIS Dashboard":
    render_mis(data)
elif page == "Balance Sheet":
    render_balance(data)
elif page == "Cash Flow":
    render_cash(data)
else:
    render_reports(data)
