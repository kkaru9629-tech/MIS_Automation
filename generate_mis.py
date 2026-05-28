from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


MIS_ORDER = [
    "Revenue",
    "Cost of Sales",
    "Direct Expenses",
    "Gross Profit",
    "Employee Cost",
    "Admin Expenses",
    "Other Expenses",
    "EBITDA",
    "Finance Cost",
    "Depreciation",
    "Net Profit",
]

COLOR_NAVY = "17365D"
COLOR_TEAL = "008C7E"
COLOR_RED = "C00000"
COLOR_AMBER = "F4B183"
COLOR_LIGHT_BLUE = "D9EAF7"
COLOR_LIGHT_TEAL = "DDEFEA"
COLOR_LIGHT_GRAY = "F3F6F8"
COLOR_GRID = "D9E2F3"
COLOR_WHITE = "FFFFFF"
ENABLE_POPUP = True


@dataclass
class ReportRow:
    month: str
    row_type: str
    section: str
    name: str
    amount: float
    source_amount_tag: str
    mapped_head: str


@dataclass
class TrialBalanceRow:
    ledger: str
    debit: float
    credit: float
    closing: float


VALID_MIS_HEADS = [
    "Revenue",
    "Cost of Sales",
    "Direct Expenses",
    "Employee Cost",
    "Admin Expenses",
    "Other Expenses",
    "Finance Cost",
    "Depreciation",
]

CALCULATED_MIS_HEADS = ["Gross Profit", "EBITDA", "Net Profit"]


def clean_name(value: str) -> str:
    value = re.sub(r"\s+", " ", value or "").strip()
    value = re.sub(r"^(Add|Less)\s*:\s*", "", value, flags=re.IGNORECASE)
    return value.rstrip(":").strip()


def parse_amount(value: str | None) -> float:
    if not value:
        return 0.0
    cleaned = value.replace(",", "").strip()
    if not cleaned:
        return 0.0
    return float(cleaned)


def amount_from(parent: ET.Element, names: Iterable[str]) -> tuple[float, str]:
    for name in names:
        node = parent.find(name)
        amount = parse_amount(node.text if node is not None else None)
        if amount:
            return amount, name
    return 0.0, ""


def mapping_key(section: str, ledger: str) -> tuple[str, str]:
    return (clean_name(section).casefold(), clean_name(ledger).casefold())


def validate_mis_head(head: str) -> bool:
    return clean_name(head) in VALID_MIS_HEADS


def show_mapping_alert(message: str) -> None:
    if not ENABLE_POPUP:
        print(message, file=sys.stderr)
        return
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning("MIS Mapping Required", message)
        root.destroy()
    except Exception:
        print(message, file=sys.stderr)


def create_or_update_mapping_file(rows: list[ReportRow], mapping_path: Path) -> bool:
    ledger_rows = [row for row in rows if row.row_type == "Ledger" and row.amount]
    existing_keys: set[tuple[str, str]] = set()
    new_rows: list[ReportRow] = []

    if mapping_path.exists():
        wb = load_workbook(mapping_path)
        old_ws = wb["Ledger_Mapping"]
        saved_rows = []
        for row in old_ws.iter_rows(min_row=2, values_only=True):
            section, ledger, mis_head = row[0], row[1], row[2]
            if section and ledger:
                existing_keys.add(mapping_key(str(section), str(ledger)))
                status = row[4] if len(row) > 4 else row[3] if len(row) > 3 else ""
                saved_rows.append([section, ledger, mis_head, status])

        sheet_index = wb.sheetnames.index("Ledger_Mapping")
        wb.remove(old_ws)
        ws = wb.create_sheet("Ledger_Mapping", sheet_index)
        ws.append(["Section", "Ledger", "MIS Head", "Status"])
        for saved_row in saved_rows:
            ws.append(saved_row)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "Ledger_Mapping"
        ws.append(["Section", "Ledger", "MIS Head", "Status"])
        ws.append(["Example", "Example Ledger", "Admin Expenses", "Delete this sample row"])
        ws.column_dimensions["A"].width = 28
        ws.column_dimensions["B"].width = 42
        ws.column_dimensions["C"].width = 20
        ws.column_dimensions["D"].width = 24

        heads = wb.create_sheet("Valid_MIS_Heads")
        heads.append(["MIS Head"])
        for head in VALID_MIS_HEADS:
            heads.append([head])
        existing_keys = set()

    ws = wb["Ledger_Mapping"]
    for row in ledger_rows:
        key = mapping_key(row.section, row.name)
        if key not in existing_keys:
            new_rows.append(row)
            existing_keys.add(key)
            ws.append([row.section, row.name, "", "NEW - fill MIS Head"])

    if new_rows:
        mapping_path.parent.mkdir(parents=True, exist_ok=True)
        style_sheet(ws)
        if "Valid_MIS_Heads" in wb.sheetnames:
            style_sheet(wb["Valid_MIS_Heads"])
        wb.save(mapping_path)
        message = (
            f"{len(new_rows)} ledger(s) need MIS mapping.\n\n"
            f"Open this file and fill the 'MIS Head' column:\n{mapping_path}\n\n"
            "After saving it, run this MIS generation again."
        )
        show_mapping_alert(message)
        return False

    wb.save(mapping_path)
    return True


def apply_ledger_mapping(rows: list[ReportRow], mapping_path: Path) -> list[ReportRow]:
    wb = load_workbook(mapping_path, data_only=True)
    ws = wb["Ledger_Mapping"]
    mapping: dict[tuple[str, str], str] = {}
    blank_mappings: list[str] = []
    invalid_mappings: list[str] = []

    for excel_row in ws.iter_rows(min_row=2, values_only=True):
        section, ledger, mis_head = excel_row[0], excel_row[1], excel_row[2]
        if not section or not ledger or str(section).strip().lower() == "example":
            continue
        key = mapping_key(str(section), str(ledger))
        head = clean_name(str(mis_head or ""))
        if not head:
            blank_mappings.append(f"{section} -> {ledger}")
            continue
        if not validate_mis_head(head):
            invalid_mappings.append(f"{section} -> {ledger} = {head}")
            continue
        mapping[key] = head

    if blank_mappings or invalid_mappings:
        blank_preview = "\n".join(blank_mappings[:10])
        invalid_preview = "\n".join(invalid_mappings[:10])
        show_mapping_alert(
            "Mapping file is not complete.\n\n"
            f"Blank mappings:\n{blank_preview or 'None'}\n\n"
            f"Invalid MIS heads:\n{invalid_preview or 'None'}\n\n"
            f"Please complete MIS Head in:\n{mapping_path}"
        )
        raise SystemExit(2)

    mapped_rows: list[ReportRow] = []
    missing: list[ReportRow] = []
    for row in rows:
        if row.row_type != "Ledger":
            mapped_rows.append(row)
            continue
        head = mapping.get(mapping_key(row.section, row.name))
        if not head and row.amount:
            missing.append(row)
            head = "Unmapped"
        mapped_rows.append(
            ReportRow(
                month=row.month,
                row_type=row.row_type,
                section=row.section,
                name=row.name,
                amount=row.amount,
                source_amount_tag=row.source_amount_tag,
                mapped_head=head or "Unmapped",
            )
        )

    if missing:
        create_or_update_mapping_file(missing, mapping_path)
        raise SystemExit(2)

    return mapped_rows


def parse_vertical_pl_xml(path: Path, month: str) -> list[ReportRow]:
    root = ET.parse(path).getroot()
    rows: list[ReportRow] = []
    current_section = ""
    children = list(root)
    index = 0

    while index < len(children):
        child = children[index]

        if child.tag == "DSPACCNAME":
            name = clean_name(child.findtext("DSPDISPNAME", ""))
            next_child = children[index + 1] if index + 1 < len(children) else None
            if next_child is not None and next_child.tag == "PLAMT":
                amount, tag = amount_from(next_child, ["BSMAINAMT", "PLSUBAMT"])
                current_section = name or current_section
                rows.append(
                    ReportRow(
                        month=month,
                        row_type="Group",
                        section=name,
                        name=name,
                        amount=amount,
                        source_amount_tag=tag,
                        mapped_head="",
                    )
                )
                index += 2
                continue

        if child.tag == "BSNAME":
            name_node = child.find("DSPACCNAME")
            name = clean_name(name_node.findtext("DSPDISPNAME", "") if name_node is not None else "")
            next_child = children[index + 1] if index + 1 < len(children) else None
            if next_child is not None and next_child.tag == "BSAMT":
                amount, tag = amount_from(next_child, ["BSSUBAMT", "BSMAINAMT"])
                rows.append(
                    ReportRow(
                        month=month,
                        row_type="Ledger",
                        section=current_section,
                        name=name,
                        amount=amount,
                        source_amount_tag=tag,
                        mapped_head="",
                    )
                )
                index += 2
                continue

        index += 1

    return [row for row in rows if row.name]


def parse_trial_balance_xml(path: Path) -> list[TrialBalanceRow]:
    root = ET.parse(path).getroot()
    rows: list[TrialBalanceRow] = []
    children = list(root)
    index = 0

    while index < len(children):
        child = children[index]
        if child.tag == "DSPACCNAME":
            ledger = clean_name(child.findtext("DSPDISPNAME", ""))
            next_child = children[index + 1] if index + 1 < len(children) else None
            if next_child is not None and next_child.tag == "DSPACCINFO":
                rows.append(
                    TrialBalanceRow(
                        ledger=ledger,
                        debit=parse_amount(next_child.findtext("DSPDRAMT/DSPDRAMTA")),
                        credit=parse_amount(next_child.findtext("DSPCRAMT/DSPCRAMTA")),
                        closing=parse_amount(next_child.findtext("DSPCLAMT/DSPCLAMTA")),
                    )
                )
                index += 2
                continue
        index += 1

    return [row for row in rows if row.ledger]


def signed_mis_amount(row: ReportRow) -> float:
    # Tally P&L report exports expenses as negative amounts. MIS shows expenses as positive.
    if row.mapped_head == "Revenue":
        return row.amount
    return abs(row.amount)


def build_mis(rows: list[ReportRow]) -> dict[str, float]:
    totals = defaultdict(float)
    for row in rows:
        if row.row_type != "Ledger" or row.mapped_head == "Unmapped":
            continue
        totals[row.mapped_head] += signed_mis_amount(row)

    revenue = totals["Revenue"]
    direct_costs = totals["Cost of Sales"] + totals["Direct Expenses"]
    gross_profit = revenue - direct_costs
    operating_expenses = totals["Employee Cost"] + totals["Admin Expenses"] + totals["Other Expenses"]
    ebitda = gross_profit - operating_expenses
    net_profit = ebitda - totals["Finance Cost"] - totals["Depreciation"]

    totals["Gross Profit"] = gross_profit
    totals["EBITDA"] = ebitda
    totals["Net Profit"] = net_profit
    return dict(totals)


def currency_format() -> str:
    return '#,##0.00;[Red](#,##0.00);-'


def percent(value: float, total: float) -> float:
    if not total:
        return 0.0
    return value / total


def apply_tab_style(wb: Workbook) -> None:
    tab_colors = {
        "Engine_Run": COLOR_NAVY,
        "MIS_Base": COLOR_TEAL,
        "Expense_Schedules": COLOR_AMBER,
        "Ledger_Drilldown": COLOR_AMBER,
        "Raw_XML_Data": "808080",
        "Trial_Balance_Raw": "808080",
        "Mapping_Snapshot": "9EADCC",
        "Validation_Checks": COLOR_RED,
    }
    for ws in wb.worksheets:
        ws.sheet_properties.tabColor = tab_colors.get(ws.title, "808080")


def style_sheet(ws) -> None:
    header_fill = PatternFill("solid", fgColor=COLOR_NAVY)
    header_font = Font(color=COLOR_WHITE, bold=True)
    thin_gray = Side(style="thin", color=COLOR_GRID)

    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="center")
            cell.border = Border(bottom=thin_gray)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    ws.freeze_panes = "A2"
    for column_cells in ws.columns:
        max_length = max(len(str(cell.value or "")) for cell in column_cells)
        ws.column_dimensions[get_column_letter(column_cells[0].column)].width = min(max_length + 3, 45)


def add_ledger_drilldown(wb: Workbook, rows: list[ReportRow]) -> None:
    ws = wb.create_sheet("Ledger_Drilldown")
    ws.append(["MIS Head", "Section", "Ledger", "Amount"])
    ledger_rows = [row for row in rows if row.row_type == "Ledger" and row.amount]
    ledger_rows.sort(key=lambda item: (item.mapped_head, item.section, item.name))
    for row in ledger_rows:
        ws.append([row.mapped_head, row.section, row.name, signed_mis_amount(row)])
    style_sheet(ws)
    for cell in ws["D"]:
        cell.number_format = currency_format()


def add_expense_schedules(wb: Workbook, rows: list[ReportRow]) -> None:
    ws = wb.create_sheet("Expense_Schedules")
    ws.append(["MIS Head", "Ledger", "Amount"])
    expense_heads = [head for head in VALID_MIS_HEADS if head != "Revenue"]
    ledger_rows = [
        row
        for row in rows
        if row.row_type == "Ledger" and row.amount and row.mapped_head in expense_heads
    ]
    ledger_rows.sort(key=lambda item: (item.mapped_head, signed_mis_amount(item), item.name), reverse=True)
    for row in ledger_rows:
        ws.append([row.mapped_head, row.name, signed_mis_amount(row)])
    style_sheet(ws)
    for cell in ws["C"]:
        cell.number_format = currency_format()


def add_mapping_snapshot(wb: Workbook, mapping_path: Path) -> None:
    ws = wb.create_sheet("Mapping_Snapshot")
    ws.append(["Section", "Ledger", "MIS Head"])
    source_wb = load_workbook(mapping_path, data_only=True)
    source_ws = source_wb["Ledger_Mapping"]
    for row in source_ws.iter_rows(min_row=2, values_only=True):
        section, ledger, head = row[0], row[1], row[2]
        if not section or not ledger or str(section).strip().lower() == "example":
            continue
        ws.append([section, ledger, head])
    style_sheet(ws)


def add_validation_checks(
    wb: Workbook,
    rows: list[ReportRow],
    mapping_path: Path,
    tb_rows: list[TrialBalanceRow] | None,
) -> None:
    ws = wb.create_sheet("Validation_Checks")
    ledger_rows = [row for row in rows if row.row_type == "Ledger" and row.amount]
    unmapped = [row for row in ledger_rows if row.mapped_head == "Unmapped"]
    invalid = [row for row in ledger_rows if row.mapped_head not in VALID_MIS_HEADS]
    tb_ledger_names = {clean_name(row.ledger).casefold() for row in tb_rows or []}
    missing_in_tb = [
        row
        for row in ledger_rows
        if tb_rows is not None and clean_name(row.name).casefold() not in tb_ledger_names
    ]

    ws.append(["Check", "Status", "Value / Details"])
    checks = [
        ("P&L ledger rows parsed", "OK" if ledger_rows else "FAIL", len(ledger_rows)),
        ("Mapping file exists", "OK" if mapping_path.exists() else "FAIL", str(mapping_path)),
        ("Unmapped ledger count", "OK" if not unmapped else "FAIL", len(unmapped)),
        ("Invalid MIS head count", "OK" if not invalid else "FAIL", len(invalid)),
        (
            "Trial Balance validation",
            "SKIPPED" if tb_rows is None else ("OK" if not missing_in_tb else "WARNING"),
            "No TB file supplied" if tb_rows is None else f"{len(missing_in_tb)} P&L ledgers not found by exact name in TB",
        ),
    ]
    for check in checks:
        ws.append(list(check))

    if missing_in_tb:
        ws.append([])
        ws.append(["P&L Ledger Missing In TB Exact Match", "Section", "Amount"])
        for row in missing_in_tb:
            ws.append([row.name, row.section, row.amount])

    style_sheet(ws)


def write_workbook(
    rows: list[ReportRow],
    month: str,
    output_path: Path,
    mapping_path: Path,
    tb_rows: list[TrialBalanceRow] | None = None,
) -> None:
    wb = Workbook()
    mis_totals = build_mis(rows)

    control = wb.active
    control.title = "Engine_Run"
    control.append(["Field", "Value"])
    control.append(["Phase", "Phase 1 - XML parser and mapping engine"])
    control.append(["Month", month])
    control.append(["Mapping File", str(mapping_path)])
    control.append(["P&L Rows Parsed", len(rows)])
    control.append(["Trial Balance Rows Parsed", len(tb_rows or [])])
    style_sheet(control)

    mis = wb.create_sheet("MIS_Base")
    mis.append(["MIS Head", month, "% of Revenue", "Type"])
    revenue = mis_totals.get("Revenue", 0.0)
    for head in MIS_ORDER:
        amount = mis_totals.get(head, 0.0)
        mis.append([head, amount, percent(amount, revenue), "Calculated" if head in CALCULATED_MIS_HEADS else "Mapped"])
    style_sheet(mis)
    for cell in mis["B"]:
        cell.number_format = currency_format()
    for cell in mis["C"]:
        cell.number_format = "0.0%"

    add_expense_schedules(wb, rows)
    add_ledger_drilldown(wb, rows)

    ws = wb.create_sheet("Raw_XML_Data")
    ws.append(["Month", "Row Type", "Section", "Name", "Amount", "Amount Tag", "Mapped MIS Head"])
    for row in rows:
        ws.append([row.month, row.row_type, row.section, row.name, row.amount, row.source_amount_tag, row.mapped_head])
    style_sheet(ws)

    if tb_rows is not None:
        tb = wb.create_sheet("Trial_Balance_Raw")
        tb.append(["Ledger", "Debit", "Credit", "Closing"])
        for row in tb_rows:
            tb.append([row.ledger, row.debit, row.credit, row.closing])
        style_sheet(tb)
        for col in ["B", "C", "D"]:
            for cell in tb[col]:
                cell.number_format = currency_format()

    add_validation_checks(wb, rows, mapping_path, tb_rows)
    add_mapping_snapshot(wb, mapping_path)

    wb.active = wb.sheetnames.index("Engine_Run")
    apply_tab_style(wb)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)


def main() -> None:
    global ENABLE_POPUP

    parser = argparse.ArgumentParser(description="Generate MIS Excel from Tally P&L Vertical XML.")
    parser.add_argument("--input", required=True, help="Path to Tally P&L Vertical XML export.")
    parser.add_argument("--trial-balance", help="Optional Trial Balance XML path for validation checks.")
    parser.add_argument("--month", required=True, help="Month label, for example Apr-25.")
    parser.add_argument("--output", default="output/MIS_Output.xlsx", help="Output Excel workbook path.")
    parser.add_argument(
        "--mapping",
        default="mapping/ledger_mapping.xlsx",
        help="Persistent ledger mapping file. New ledgers are added here and generation pauses.",
    )
    parser.add_argument("--no-popup", action="store_true", help="Print mapping alerts instead of showing desktop popup.")
    args = parser.parse_args()
    ENABLE_POPUP = not args.no_popup

    input_path = Path(args.input)
    output_path = Path(args.output)
    mapping_path = Path(args.mapping)
    rows = parse_vertical_pl_xml(input_path, args.month)
    if not create_or_update_mapping_file(rows, mapping_path):
        raise SystemExit(2)
    rows = apply_ledger_mapping(rows, mapping_path)
    tb_rows = parse_trial_balance_xml(Path(args.trial_balance)) if args.trial_balance else None
    write_workbook(rows, args.month, output_path, mapping_path, tb_rows)
    print(f"Created {output_path} with {len(rows)} parsed rows.")


if __name__ == "__main__":
    main()
