from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from openpyxl import load_workbook


app = FastAPI(title="MIS Automation API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.latest_data = None


def clean_text(value: Any) -> str:
    return str(value or "").strip()


def number(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", "").replace("₹", "").strip())
    except ValueError:
        return 0.0


def compact_month(label: Any) -> str:
    text = clean_text(label)
    parts = text.split()
    text = parts[0] if parts else text
    pieces = text.split("-")
    if len(pieces) >= 3:
        return f"{pieces[1]}-{pieces[2]}"
    return text


def is_report_total_or_header(label: str) -> bool:
    lower = label.lower()
    return (
        "(" in label
        or lower.endswith(":")
        or "gross profit" in lower
        or "nett profit" in lower
        or "net profit" in lower
    )


def workbook_rows(path: Path) -> list[list[Any]]:
    wb = load_workbook(path, data_only=True)
    ws = wb[wb.sheetnames[0]]
    return [[ws.cell(r, c).value for c in range(1, ws.max_column + 1)] for r in range(1, ws.max_row + 1)]


def parse_pandl(path: Path) -> dict[str, Any]:
    rows = workbook_rows(path)
    header_index = next((idx for idx, row in enumerate(rows) if clean_text(row[0]).lower() == "particulars"), -1)
    if header_index < 0:
        raise ValueError("Could not find P&L particulars header")

    header = rows[header_index]
    months = []
    for col in range(1, len(header), 2):
        if header[col]:
            months.append({"month": compact_month(header[col]), "start": col, "end": col + 1})

    ledgers = []
    summary = {
        item["month"]: {
            "month": item["month"],
            "revenue": 0.0,
            "grossProfit": 0.0,
            "ebitda": 0.0,
            "netProfit": 0.0,
            "directExpenses": 0.0,
            "indirectExpenses": 0.0,
            "otherIncome": 0.0,
        }
        for item in months
    }

    section = ""
    for row in rows[header_index + 1 :]:
        label = clean_text(row[0])
        if not label:
            continue
        lower = label.lower()
        if "trading account" in lower or "income statement" in lower:
            section = label.replace(":", "")
            continue
        if "indirect incomes" in lower:
            section = "Indirect Incomes"
        elif "indirect expenses" in lower:
            section = "Indirect Expenses"
        elif "direct incomes" in lower:
            section = "Direct Incomes"
        elif "cost of sales" in lower:
            section = "Cost of Sales"
        elif "direct expenses" in lower:
            section = "Direct Expenses"

        for item in months:
            amount = number(row[item["start"]] if item["start"] < len(row) else 0) or number(
                row[item["end"]] if item["end"] < len(row) else 0
            )
            if not amount:
                continue
            month = item["month"]
            ledgers.append({"month": month, "section": section, "ledger": label, "amount": amount})
            s = summary[month]
            is_detail = not is_report_total_or_header(label)
            if is_detail and (label.lower() == "sales" or section == "Direct Incomes"):
                s["revenue"] += abs(amount)
            if "gross profit" in lower:
                s["grossProfit"] = amount
            if "nett profit" in lower or "net profit" in lower:
                s["netProfit"] = amount
            if is_detail and section == "Direct Expenses":
                s["directExpenses"] += abs(amount)
            if is_detail and section == "Indirect Expenses":
                s["indirectExpenses"] += abs(amount)
            if is_detail and section == "Indirect Incomes":
                s["otherIncome"] += abs(amount)

    summary_rows = []
    for item in months:
        s = summary[item["month"]]
        expenses = s["directExpenses"] + s["indirectExpenses"]
        s["ebitda"] = s["grossProfit"] + s["otherIncome"] - s["indirectExpenses"]
        s["expenseTotal"] = expenses
        s["grossProfitPct"] = s["grossProfit"] / s["revenue"] if s["revenue"] else 0
        s["netProfitPct"] = s["netProfit"] / s["revenue"] if s["revenue"] else 0
        s["expensePct"] = expenses / s["revenue"] if s["revenue"] else 0
        summary_rows.append(s)

    return {"months": [item["month"] for item in months], "ledgers": ledgers, "summary": summary_rows}


def parse_trial_balance(path: Path) -> dict[str, Any]:
    rows = workbook_rows(path)
    header_index = next((idx for idx, row in enumerate(rows) if clean_text(row[0]).lower() == "particulars"), -1)
    if header_index < 0:
        raise ValueError("Could not find Trial Balance particulars header")

    header = rows[header_index]
    months = []
    for col in range(1, len(header), 4):
        if header[col]:
            months.append(
                {
                    "month": compact_month(header[col]),
                    "openDebit": col,
                    "openCredit": col + 1,
                    "closeDebit": col + 2,
                    "closeCredit": col + 3,
                }
            )

    balances = []
    for row in rows[header_index + 3 :]:
        ledger = clean_text(row[0])
        if not ledger or ledger.lower() == "grand total":
            continue
        for item in months:
            opening = number(row[item["openDebit"]] if item["openDebit"] < len(row) else 0) - number(
                row[item["openCredit"]] if item["openCredit"] < len(row) else 0
            )
            closing = number(row[item["closeDebit"]] if item["closeDebit"] < len(row) else 0) - number(
                row[item["closeCredit"]] if item["closeCredit"] < len(row) else 0
            )
            balances.append(
                {
                    "month": item["month"],
                    "ledger": ledger,
                    "opening": opening,
                    "closing": closing,
                    "movement": closing - opening,
                }
            )

    return {"months": [item["month"] for item in months], "balances": balances}


def sum_contains(balances: list[dict[str, Any]], month: str, labels: list[str], absolute: bool = True) -> float:
    value = sum(
        row["closing"]
        for row in balances
        if row["month"] == month and any(label.lower() in row["ledger"].lower() for label in labels)
    )
    return abs(value) if absolute else value


def build_balance_sheet(trial: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for month in trial["months"]:
        balances = trial["balances"]
        current_assets = sum_contains(balances, month, ["current assets"])
        current_liabilities = sum_contains(balances, month, ["current liabilities"])
        assets = sum_contains(balances, month, ["fixed assets", "investments", "current assets"])
        liabilities = sum_contains(balances, month, ["loans", "current liabilities"])
        equity = sum_contains(balances, month, ["capital account", "reserves", "equity share"])
        rows.append(
            {
                "month": month,
                "assets": assets,
                "liabilities": liabilities,
                "equity": equity,
                "workingCapital": current_assets - current_liabilities,
                "currentRatio": current_assets / current_liabilities if current_liabilities else 0,
                "debtors": sum_contains(balances, month, ["sundry debtors"]),
                "creditors": sum_contains(balances, month, ["sundry creditors"]),
                "currentAssets": current_assets,
                "currentLiabilities": current_liabilities,
            }
        )
    return {"summary": rows}


def build_cash_flow(trial: dict[str, Any], pandl: dict[str, Any]) -> dict[str, Any]:
    profit_by_month = {row["month"]: row["netProfit"] for row in pandl["summary"]}
    rows = []
    for month in trial["months"]:
        balances = [row for row in trial["balances"] if row["month"] == month]
        bank = next((row for row in balances if "bank accounts" in row["ledger"].lower()), None)
        opening_cash = abs(bank["opening"]) if bank else 0
        closing_cash = abs(bank["closing"]) if bank else 0
        debtors = sum(row["movement"] for row in balances if "sundry debtors" in row["ledger"].lower())
        creditors = sum(row["movement"] for row in balances if "sundry creditors" in row["ledger"].lower())
        investing = -sum(row["movement"] for row in balances if "investment" in row["ledger"].lower() or "fixed assets" in row["ledger"].lower())
        financing = sum(row["movement"] for row in balances if "capital" in row["ledger"].lower() or "loan" in row["ledger"].lower())
        operating = profit_by_month.get(month, 0) - debtors + creditors
        rows.append(
            {
                "month": month,
                "openingCash": opening_cash,
                "operating": operating,
                "investing": investing,
                "financing": financing,
                "closingCash": closing_cash,
                "cashMovement": closing_cash - opening_cash,
            }
        )
    return {"summary": rows}


def save_upload(file: UploadFile, folder: Path) -> Path:
    target = folder / file.filename
    target.write_bytes(file.file.read())
    return target


def build_payload(pnl_path: Path, tb_path: Path) -> dict[str, Any]:
    pnl_data = parse_pandl(pnl_path)
    trial_data = parse_trial_balance(tb_path)
    return {
        "pandl": pnl_data,
        "trial": trial_data,
        "balanceSheet": build_balance_sheet(trial_data),
        "cashFlow": build_cash_flow(trial_data, pnl_data),
    }


def require_latest() -> dict[str, Any]:
    if app.state.latest_data is None:
        raise HTTPException(status_code=404, detail="No uploaded MIS data found. Upload files first.")
    return app.state.latest_data


def latest_row(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return rows[-1] if rows else {}


def build_kpis(data: dict[str, Any]) -> dict[str, Any]:
    rows = data["pandl"]["summary"]
    current = latest_row(rows)
    revenue = sum(row.get("revenue", 0) for row in rows)
    gross_profit = sum(row.get("grossProfit", 0) for row in rows)
    ebitda = sum(row.get("ebitda", 0) for row in rows)
    net_profit = sum(row.get("netProfit", 0) for row in rows)
    expenses = sum(row.get("expenseTotal", 0) for row in rows)
    return {
        "currentMonth": current.get("month"),
        "revenue": revenue,
        "grossProfit": gross_profit,
        "grossProfitPct": gross_profit / revenue if revenue else 0,
        "ebitda": ebitda,
        "netProfit": net_profit,
        "netProfitPct": net_profit / revenue if revenue else 0,
        "expensePct": expenses / revenue if revenue else 0,
    }


async def handle_upload(pandl: UploadFile, trialbal: UploadFile) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        pnl_path = save_upload(pandl, folder)
        tb_path = save_upload(trialbal, folder)
        try:
            payload = build_payload(pnl_path, tb_path)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    app.state.latest_data = payload
    return {"status": "ok", "message": "Files uploaded and MIS data calculated.", **payload}


@app.post("/upload")
async def upload_files(pandl: UploadFile = File(...), trialbal: UploadFile = File(...)) -> dict[str, Any]:
    return await handle_upload(pandl, trialbal)


@app.post("/api/upload")
async def upload_files_legacy(pandl: UploadFile = File(...), trialbal: UploadFile = File(...)) -> dict[str, Any]:
    return await handle_upload(pandl, trialbal)


@app.get("/dashboard")
async def dashboard() -> dict[str, Any]:
    data = require_latest()
    return {**data, "kpis": build_kpis(data)}


@app.get("/dashboard-summary")
async def dashboard_summary() -> dict[str, Any]:
    data = require_latest()
    return {
        "kpis": build_kpis(data),
        "pandl": data["pandl"],
        "trial": data["trial"],
        "balanceSheet": data["balanceSheet"],
        "cashFlow": data["cashFlow"],
    }


@app.get("/monthly-trend")
async def monthly_trend() -> dict[str, Any]:
    data = require_latest()
    return {"months": data["pandl"]["months"], "trend": data["pandl"]["summary"]}


@app.get("/monthly-trends")
async def monthly_trends() -> dict[str, Any]:
    return await monthly_trend()


@app.get("/expense-breakdown")
async def expense_breakdown(month: str | None = Query(default=None)) -> dict[str, Any]:
    data = require_latest()
    selected_month = month or latest_row(data["pandl"]["summary"]).get("month")
    rows = [
        {**row, "value": abs(row["amount"])}
        for row in data["pandl"]["ledgers"]
        if row["month"] == selected_month and "expenses" in row.get("section", "").lower()
    ]
    rows.sort(key=lambda item: item["value"], reverse=True)
    return {"month": selected_month, "expenses": rows}


@app.get("/ledger-drilldown")
async def ledger_drilldown(
    month: str | None = Query(default=None),
    section: str | None = Query(default=None),
) -> dict[str, Any]:
    data = require_latest()
    rows = data["pandl"]["ledgers"]
    if month:
        rows = [row for row in rows if row["month"] == month]
    if section:
        rows = [row for row in rows if section.lower() in row.get("section", "").lower()]
    rows = sorted(rows, key=lambda item: (item["month"], item.get("section", ""), item["ledger"]))
    return {"ledgers": rows}
