from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st
from openpyxl import Workbook, load_workbook

from generate_mis import (
    MIS_ORDER,
    VALID_MIS_HEADS,
    ReportRow,
    build_mis,
    clean_name,
    mapping_key,
    parse_vertical_pl_xml,
    signed_mis_amount,
    style_sheet,
    write_workbook,
)


MAPPING_PATH = Path("mapping/ledger_mapping.xlsx")
OUTPUT_PATH = Path("output/MIS_uploaded_engine.xlsx")


st.set_page_config(page_title="MIS Automation", layout="wide")

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.2rem;
        max-width: 1400px;
    }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e7ebf0;
        border-radius: 10px;
        padding: 14px 16px;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #e7ebf0;
        border-radius: 10px;
        overflow: hidden;
    }
    .report-title {
        font-size: 1.25rem;
        font-weight: 700;
        margin: 0 0 0.15rem 0;
    }
    .report-subtitle {
        color: #6b7280;
        margin-bottom: 1rem;
    }
    .section-title {
        font-size: 1rem;
        font-weight: 700;
        margin: 1.2rem 0 0.4rem 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def infer_month(file_name: str) -> str:
    name = Path(file_name).stem
    name = name.replace(" Vertical", "").replace("- Vertical", "")
    return clean_name(name)


def rows_to_dataframe(rows: list[ReportRow]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Month": row.month,
                "Row Type": row.row_type,
                "Section": row.section,
                "Ledger": row.name,
                "Amount": row.amount,
                "MIS Head": row.mapped_head,
            }
            for row in rows
        ]
    )


def load_mapping_df() -> pd.DataFrame:
    if not MAPPING_PATH.exists():
        return pd.DataFrame(columns=["Section", "Ledger", "MIS Head", "Status"])

    wb = load_workbook(MAPPING_PATH, data_only=True)
    ws = wb["Ledger_Mapping"]
    data = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        section, ledger, head, status = (list(row) + ["", "", "", ""])[:4]
        if not section or not ledger or str(section).strip().lower() == "example":
            continue
        data.append(
            {
                "Section": str(section),
                "Ledger": str(ledger),
                "MIS Head": str(head or ""),
                "Status": str(status or ""),
            }
        )
    return pd.DataFrame(data, columns=["Section", "Ledger", "MIS Head", "Status"])


def save_mapping_df(df: pd.DataFrame) -> None:
    MAPPING_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Ledger_Mapping"
    ws.append(["Section", "Ledger", "MIS Head", "Status"])
    for _, row in df.iterrows():
        ws.append(
            [
                row.get("Section", ""),
                row.get("Ledger", ""),
                row.get("MIS Head", ""),
                row.get("Status", ""),
            ]
        )
    style_sheet(ws)

    heads = wb.create_sheet("Valid_MIS_Heads")
    heads.append(["MIS Head"])
    for head in VALID_MIS_HEADS:
        heads.append([head])
    style_sheet(heads)
    wb.save(MAPPING_PATH)


def sync_mapping(rows: list[ReportRow]) -> pd.DataFrame:
    mapping_df = load_mapping_df()
    known = {
        mapping_key(row["Section"], row["Ledger"])
        for _, row in mapping_df.iterrows()
    }

    additions = []
    for row in rows:
        if row.row_type != "Ledger" or not row.amount:
            continue
        key = mapping_key(row.section, row.name)
        if key not in known:
            additions.append(
                {
                    "Section": row.section,
                    "Ledger": row.name,
                    "MIS Head": "",
                    "Status": "NEW - fill MIS Head",
                }
            )
            known.add(key)

    if additions:
        mapping_df = pd.concat([mapping_df, pd.DataFrame(additions)], ignore_index=True)
        save_mapping_df(mapping_df)

    return mapping_df


def mapping_complete(mapping_df: pd.DataFrame) -> bool:
    if mapping_df.empty:
        return False
    heads = set(VALID_MIS_HEADS)
    filled = mapping_df["MIS Head"].astype(str).str.strip()
    return bool((filled != "").all() and filled.isin(heads).all())


def apply_mapping_to_rows(rows: list[ReportRow], mapping_df: pd.DataFrame) -> list[ReportRow]:
    mapping = {
        mapping_key(row["Section"], row["Ledger"]): row["MIS Head"]
        for _, row in mapping_df.iterrows()
        if str(row.get("MIS Head", "")).strip()
    }

    mapped = []
    for row in rows:
        head = row.mapped_head
        if row.row_type == "Ledger":
            head = mapping.get(mapping_key(row.section, row.name), "")
        mapped.append(
            ReportRow(
                month=row.month,
                row_type=row.row_type,
                section=row.section,
                name=row.name,
                amount=row.amount,
                source_amount_tag=row.source_amount_tag,
                mapped_head=head,
            )
        )
    return mapped


def build_monthly_mis(rows: list[ReportRow]) -> pd.DataFrame:
    month_order = list(dict.fromkeys(row.month for row in rows))
    records = []
    for month in month_order:
        totals = build_mis([row for row in rows if row.month == month])
        for head in MIS_ORDER:
            records.append({"MIS Head": head, "Month": month, "Amount": totals.get(head, 0.0)})
    pivot = pd.DataFrame(records).pivot(index="MIS Head", columns="Month", values="Amount").reset_index()
    pivot["Sort"] = pivot["MIS Head"].map({head: idx for idx, head in enumerate(MIS_ORDER)})
    return pivot.sort_values("Sort").drop(columns=["Sort"])


def render_pl(rows: list[ReportRow]) -> None:
    st.markdown('<div class="report-title">Profit & Loss</div>', unsafe_allow_html=True)
    st.markdown('<div class="report-subtitle">Tally P&L Vertical XML view with mapped MIS heads</div>', unsafe_allow_html=True)

    df = rows_to_dataframe(rows)
    months = list(dict.fromkeys(df["Month"].tolist()))
    for section in df[df["Row Type"] == "Ledger"]["Section"].drop_duplicates():
        section_df = df[(df["Row Type"] == "Ledger") & (df["Section"] == section)].copy()
        if section_df.empty:
            continue
        st.markdown(f'<div class="section-title">{section}</div>', unsafe_allow_html=True)
        table = (
            section_df.pivot_table(
                index=["Ledger", "MIS Head"],
                columns="Month",
                values="Amount",
                aggfunc="sum",
                fill_value=0,
            )
            .reset_index()
        )
        for month in months:
            if month in table.columns:
                table[month] = table[month].map(lambda value: f"₹{value:,.2f}")
        st.dataframe(table, use_container_width=True, hide_index=True)


def render_dashboard(rows: list[ReportRow]) -> None:
    st.markdown('<div class="report-title">MIS Dashboard</div>', unsafe_allow_html=True)
    st.markdown('<div class="report-subtitle">Management-level view generated from mapped ledgers</div>', unsafe_allow_html=True)

    latest_month = list(dict.fromkeys(row.month for row in rows))[-1]
    totals = build_mis([row for row in rows if row.month == latest_month])
    revenue = totals.get("Revenue", 0.0)
    gross_profit = totals.get("Gross Profit", 0.0)
    net_profit = totals.get("Net Profit", 0.0)
    expense_total = sum(totals.get(head, 0.0) for head in VALID_MIS_HEADS if head != "Revenue")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Revenue", f"₹{revenue:,.0f}")
    col2.metric("Gross Profit", f"₹{gross_profit:,.0f}", f"{gross_profit / revenue:.1%}" if revenue else "0.0%")
    col3.metric("Net Profit", f"₹{net_profit:,.0f}", f"{net_profit / revenue:.1%}" if revenue else "0.0%")
    col4.metric("Expense Ratio", f"{expense_total / revenue:.1%}" if revenue else "0.0%")

    mis_df = build_monthly_mis(rows)
    chart_df = mis_df[mis_df["MIS Head"].isin(["Revenue", "Gross Profit", "Net Profit"])].set_index("MIS Head").T
    st.markdown('<div class="section-title">Monthly Trend</div>', unsafe_allow_html=True)
    st.line_chart(chart_df)

    ledger_df = rows_to_dataframe(rows)
    top_expenses = (
        ledger_df[(ledger_df["Row Type"] == "Ledger") & (ledger_df["MIS Head"] != "Revenue")]
        .assign(AbsAmount=lambda data: data["Amount"].abs())
        .groupby("Ledger", as_index=False)["AbsAmount"]
        .sum()
        .sort_values("AbsAmount", ascending=False)
        .head(10)
    )
    st.markdown('<div class="section-title">Top Expenses</div>', unsafe_allow_html=True)
    st.bar_chart(top_expenses.set_index("Ledger"))

    st.markdown('<div class="section-title">MIS Summary</div>', unsafe_allow_html=True)
    display_df = mis_df.copy()
    for column in display_df.columns:
        if column != "MIS Head":
            display_df[column] = display_df[column].map(lambda value: f"₹{value:,.2f}")
    st.dataframe(display_df, use_container_width=True, hide_index=True)


st.title("MIS Automation")
st.caption("Upload month-wise Tally P&L XML. Map ledgers once. Analyze Profit & Loss and MIS dashboard in one place.")

uploads = st.file_uploader(
    "Upload Tally P&L Vertical XML files month-wise",
    type=["xml"],
    accept_multiple_files=True,
)

if not uploads:
    st.info("Upload one or more P&L Vertical XML files to start.")
    st.stop()

all_rows: list[ReportRow] = []
for upload in uploads:
    month = infer_month(upload.name)
    all_rows.extend(parse_vertical_pl_xml(upload, month))
    upload.seek(0)

mapping_df = sync_mapping(all_rows)

if not mapping_complete(mapping_df):
    st.warning("New ledger found - please map this ledger")
    st.write("Fill `MIS Head` only for blank/new ledgers. Mapping will be saved permanently.")
    edited = st.data_editor(
        mapping_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "MIS Head": st.column_config.SelectboxColumn("MIS Head", options=VALID_MIS_HEADS, required=True),
        },
    )
    if st.button("Save Mapping", type="primary"):
        save_mapping_df(edited)
        st.success("Mapping saved. The app can now generate P&L and dashboard.")
        st.rerun()
    st.stop()

mapped_rows = apply_mapping_to_rows(all_rows, mapping_df)

tabs = st.tabs(["Profit & Loss", "MIS Dashboard", "Ledger Mapping"])
with tabs[0]:
    render_pl(mapped_rows)

with tabs[1]:
    render_dashboard(mapped_rows)

with tabs[2]:
    st.dataframe(mapping_df, use_container_width=True, hide_index=True)
    if st.button("Generate Engine Excel"):
        write_workbook(mapped_rows, "Uploaded Months", OUTPUT_PATH, MAPPING_PATH)
        st.success(f"Created {OUTPUT_PATH}")
