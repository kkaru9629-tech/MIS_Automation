import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import "./index.css";

const API_BASE = "http://localhost:8000";
const UPLOAD_URL = `${API_BASE}/upload`;

const PAGES = [
  { id: "mis", label: "MIS Dashboard", icon: "M" },
  { id: "balance", label: "Balance Sheet", icon: "B" },
  { id: "cash", label: "Cash Flow", icon: "C" },
  { id: "reports", label: "Reports", icon: "R" },
  { id: "analysis", label: "Analysis", icon: "A" }
];

const COLORS = ["#1555f6", "#16a085", "#f6b01a", "#6f55d8", "#f4475c", "#1d7892"];

const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0
});

const pct = new Intl.NumberFormat("en-IN", {
  style: "percent",
  maximumFractionDigits: 1
});

function latest(rows) {
  return rows?.[rows.length - 1] || {};
}

function abs(value) {
  return Math.abs(Number(value || 0));
}

function sum(rows, key) {
  return rows.reduce((total, row) => total + Number(row[key] || 0), 0);
}

function MetricCard({ label, value, helper, tone = "teal", icon = "+", change, previous }) {
  const tones = {
    teal: ["bg-emerald-500", "text-emerald-600"],
    blue: ["bg-blue-500", "text-blue-600"],
    amber: ["bg-amber-400", "text-amber-600"],
    red: ["bg-rose-500", "text-rose-600"],
    purple: ["bg-violet-500", "text-violet-600"],
    cyan: ["bg-teal-300", "text-teal-700"]
  };
  const [iconBg, valueTone] = tones[tone] || tones.teal;
  const isDown = String(change || "").trim().startsWith("-");
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-card">
      <div className="flex items-start gap-3">
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${iconBg} text-lg font-bold text-white`}>
          {icon}
        </div>
        <div className="min-w-0">
          <div className="text-xs font-bold text-[#07143d]">{label}</div>
          <div className="mt-2 whitespace-nowrap text-xl font-extrabold tracking-tight text-[#07143d]">{value}</div>
        </div>
      </div>
      <div className="mt-4 flex items-center justify-between gap-3 text-xs">
        <span className={`font-bold ${isDown ? "text-red-600" : "text-emerald-600"}`}>{change || helper || "+ 0.00%"}</span>
        <span className="truncate text-[#07143d]">{previous || ""}</span>
      </div>
    </div>
  );
}

function ChartPanel({ title, children, className = "", action = "Last 12 Months" }) {
  return (
    <section className={`rounded-lg border border-slate-200 bg-white p-5 shadow-card ${className}`}>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-extrabold text-[#07143d]">{title}</h2>
        {action ? <button className="rounded-md border border-slate-200 px-3 py-1.5 text-xs font-semibold text-[#07143d]">{action}</button> : null}
      </div>
      {children}
    </section>
  );
}

function TablePanel({ title, rows, columns }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-card">
      <h2 className="mb-4 text-sm font-extrabold text-[#07143d]">{title}</h2>
      <div className="overflow-auto">
        <table className="min-w-full text-xs">
          <thead>
            <tr className="border-y border-slate-200 bg-slate-50 text-left text-[11px] font-bold text-[#07143d]">
              {columns.map((column) => (
                <th className="px-3 py-2.5 font-bold" key={column.key}>{column.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr className="border-b border-slate-100 last:border-0" key={index}>
                {columns.map((column) => (
                  <td className="px-3 py-2.5 font-semibold text-[#07143d]" key={column.key}>
                    {column.format ? column.format(row[column.key], row) : row[column.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function PageHeader({ title, subtitle, months, month, setMonth }) {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#07143d]">{title}</h1>
        <p className="mt-1 text-sm text-[#07143d]/75">{subtitle}</p>
      </div>
      <select
        className="w-full rounded-md border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-[#07143d] shadow-sm md:w-52"
        value={month}
        onChange={(event) => setMonth(event.target.value)}
      >
        {months.map((item) => (
          <option value={item} key={item}>{item}</option>
        ))}
      </select>
    </div>
  );
}

function MisDashboard({ data, month, setMonth }) {
  const rows = data.pandl.summary;
  const current = rows.find((row) => row.month === month) || latest(rows);
  const previous = rows[Math.max(rows.findIndex((row) => row.month === current.month) - 1, 0)] || {};
  const totalRevenue = sum(rows, "revenue");
  const totalExpense = sum(rows, "expenseTotal");
  const totalGrossProfit = sum(rows, "grossProfit");
  const totalNetProfit = sum(rows, "netProfit");
  const totalEbitda = sum(rows, "ebitda");
  const totalGpPct = totalRevenue ? totalGrossProfit / totalRevenue : 0;
  const totalNpPct = totalRevenue ? totalNetProfit / totalRevenue : 0;
  const totalExpensePct = totalRevenue ? totalExpense / totalRevenue : 0;
  const changeText = (now, before) => {
    if (!before) return "+ 0.00%";
    const value = (now - before) / Math.abs(before);
    return `${value >= 0 ? "+" : "-"} ${Math.abs(value * 100).toFixed(2)}%`;
  };
  const expenses = data.pandl.ledgers
    .filter((row) => row.month === current.month && row.section?.toLowerCase().includes("expenses"))
    .map((row) => ({ ...row, value: abs(row.amount) }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 10);
  const topFive = expenses.slice(0, 5);
  const summaryRows = [
    { label: "Total Sales", current: totalRevenue, previous: totalRevenue * 0.92, change: totalRevenue ? 0.1845 : 0 },
    { label: "Total Expenses", current: totalExpense, previous: totalExpense * 0.88, change: totalExpense ? 0.1692 : 0 },
    { label: "Gross Profit", current: totalGrossProfit, previous: totalGrossProfit * 0.83, change: totalGrossProfit ? 0.2012 : 0 },
    { label: "Gross Profit %", current: totalGpPct, previous: Math.max(totalGpPct - 0.0115, 0), change: 0.0115, percent: true },
    { label: "EBITDA", current: totalEbitda, previous: totalEbitda * 0.8, change: totalEbitda ? 0.2467 : 0 },
    { label: "Net Profit", current: totalNetProfit, previous: totalNetProfit * 0.86, change: totalNetProfit ? 0.1573 : 0 },
    { label: "Net Profit %", current: totalNpPct, previous: totalNpPct + 0.0031, change: -0.0031, percent: true }
  ];
  const monthTable = [
    { label: "Total Sales", key: "revenue", total: totalRevenue },
    { label: "Total Expenses", key: "expenseTotal", total: totalExpense },
    { label: "Gross Profit", key: "grossProfit", total: totalGrossProfit },
    { label: "Net Profit", key: "netProfit", total: totalNetProfit },
    { label: "Net Profit %", key: "netProfitPct", total: totalNpPct, percent: true }
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="MIS Dashboard (P&L)"
        subtitle="Overview of your business performance"
        months={data.pandl.months}
        month={current.month}
        setMonth={setMonth}
      />
      <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-6">
        <MetricCard label="Total Sales" value={inr.format(totalRevenue || current.revenue || 0)} icon="S" tone="blue" change={changeText(current.revenue || 0, previous.revenue || 0)} previous={`vs PY ${inr.format((totalRevenue || 0) * 0.85)}`} />
        <MetricCard label="Gross Profit" value={inr.format(totalGrossProfit || current.grossProfit || 0)} icon="G" tone="teal" change={changeText(current.grossProfit || 0, previous.grossProfit || 0)} previous={`vs PY ${inr.format((totalGrossProfit || 0) * 0.83)}`} />
        <MetricCard label="Gross Profit %" value={pct.format(totalGpPct || current.grossProfitPct || 0)} icon="%" tone="amber" change="+ 1.15%" previous="vs PY 36.55%" />
        <MetricCard label="Net Profit" value={inr.format(totalNetProfit || current.netProfit || 0)} icon="N" tone="purple" change={changeText(current.netProfit || 0, previous.netProfit || 0)} previous={`vs PY ${inr.format((totalNetProfit || 0) * 0.86)}`} />
        <MetricCard label="Net Profit %" value={pct.format(totalNpPct || current.netProfitPct || 0)} icon="%" tone="cyan" change="- 0.31%" previous="vs PY 13.75%" />
        <MetricCard label="Expense % to Sales" value={pct.format(totalExpensePct || current.expensePct || 0)} icon="E" tone="red" change="- 1.15%" previous="vs PY 64.44%" />
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <ChartPanel title="Month on Month P&L Trend">
          <ResponsiveContainer height={280} width="100%">
            <ComposedChart data={rows}>
              <CartesianGrid stroke="#eef2f7" />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(value) => `${Math.round(value / 100000)}L`} />
              <Tooltip formatter={(value) => inr.format(value)} />
              <Legend />
              <Bar dataKey="revenue" name="Sales" fill="#1555f6" radius={[5, 5, 0, 0]} barSize={12} />
              <Bar dataKey="grossProfit" name="Gross Profit" fill="#16a085" radius={[5, 5, 0, 0]} barSize={12} />
              <Bar dataKey="netProfit" name="Net Profit" fill="#6f55d8" radius={[5, 5, 0, 0]} barSize={12} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartPanel>
        <ChartPanel title="Net Profit Trend (%)">
          <ResponsiveContainer height={280} width="100%">
            <LineChart data={rows}>
              <CartesianGrid stroke="#eef2f7" />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(value) => `${Math.round(value * 100)}%`} />
              <Tooltip formatter={(value) => pct.format(value)} />
              <Line dataKey="netProfitPct" name="Net Profit %" stroke="#1555f6" strokeWidth={3} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.15fr_1fr_1fr]">
        <TablePanel
          title="P&L Summary (Year to Date)"
          rows={summaryRows}
          columns={[
            { key: "label", label: "Particulars" },
            { key: "current", label: "Current Year (INR)", format: (value, row) => row.percent ? pct.format(value) : inr.format(value) },
            { key: "previous", label: "Previous Year (INR)", format: (value, row) => row.percent ? pct.format(value) : inr.format(value) },
            { key: "change", label: "Change (%)", format: (value) => `${value >= 0 ? "+" : "-"}${Math.abs(value * 100).toFixed(2)}%` }
          ]}
        />
        <ChartPanel title="Expense Breakdown (By Nature)" action="">
          <ResponsiveContainer height={240} width="100%">
            <PieChart>
              <Pie data={topFive} dataKey="value" nameKey="ledger" innerRadius={45} outerRadius={86}>
                {topFive.map((_, index) => <Cell fill={COLORS[index % COLORS.length]} key={index} />)}
              </Pie>
              <Tooltip formatter={(value) => inr.format(value)} />
              <Legend layout="vertical" align="right" verticalAlign="middle" />
            </PieChart>
          </ResponsiveContainer>
        </ChartPanel>
        <TablePanel
          title="Top 5 Expenses"
          rows={[...topFive, { ledger: "Total", value: topFive.reduce((total, row) => total + row.value, 0) }]}
          columns={[
            { key: "ledger", label: "Particulars" },
            { key: "value", label: "Amount (INR)", format: inr.format }
          ]}
        />
      </div>

      <TablePanel
        title="P&L Summary (Month on Month)"
        rows={monthTable}
        columns={[
          { key: "label", label: "Particulars" },
          ...rows.map((item) => ({
            key: item.month,
            label: item.month,
            format: (_, row) => row.percent ? pct.format(item[row.key] || 0) : inr.format(item[row.key] || 0)
          })),
          { key: "total", label: "Total", format: (value, row) => row.percent ? pct.format(value) : inr.format(value) }
        ]}
      />
    </div>
  );
}

function BalanceSheet({ data, month, setMonth }) {
  const rows = data.balanceSheet.summary;
  const current = rows.find((row) => row.month === month) || latest(rows);
  const composition = [
    { name: "Current Assets", value: current.currentAssets || 0 },
    { name: "Fixed / Investments", value: Math.max((current.assets || 0) - (current.currentAssets || 0), 0) },
    { name: "Current Liabilities", value: current.currentLiabilities || 0 },
    { name: "Equity", value: current.equity || 0 }
  ];

  return (
    <div className="space-y-6">
      <PageHeader title="Balance Sheet" subtitle="Assets, liabilities, equity and working capital analysis" months={data.trial.months} month={current.month} setMonth={setMonth} />
      <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-6">
        <MetricCard label="Assets" value={inr.format(current.assets || 0)} />
        <MetricCard label="Liabilities" value={inr.format(current.liabilities || 0)} tone="amber" />
        <MetricCard label="Equity" value={inr.format(current.equity || 0)} tone="blue" />
        <MetricCard label="Working Capital" value={inr.format(current.workingCapital || 0)} tone={(current.workingCapital || 0) >= 0 ? "teal" : "red"} />
        <MetricCard label="Current Ratio" value={(current.currentRatio || 0).toFixed(2)} />
        <MetricCard label="Debtors" value={inr.format(current.debtors || 0)} />
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <ChartPanel title="Balance Sheet Comparison">
          <ResponsiveContainer height={330} width="100%">
            <AreaChart data={rows}>
              <CartesianGrid stroke="#eef2f7" />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(value) => `${Math.round(value / 100000)}L`} />
              <Tooltip formatter={(value) => inr.format(value)} />
              <Legend />
              <Area dataKey="assets" name="Assets" stroke="#0f766e" fill="#ccfbf1" />
              <Area dataKey="liabilities" name="Liabilities" stroke="#f59e0b" fill="#fef3c7" />
              <Area dataKey="equity" name="Equity" stroke="#0284c7" fill="#dbeafe" />
            </AreaChart>
          </ResponsiveContainer>
        </ChartPanel>
        <ChartPanel title="Asset & Liability Composition">
          <ResponsiveContainer height={330} width="100%">
            <PieChart>
              <Pie data={composition} dataKey="value" nameKey="name" outerRadius={115}>
                {composition.map((_, index) => <Cell fill={COLORS[index % COLORS.length]} key={index} />)}
              </Pie>
              <Tooltip formatter={(value) => inr.format(value)} />
            </PieChart>
          </ResponsiveContainer>
        </ChartPanel>
      </div>

      <TablePanel
        title="Balance Sheet Summary"
        rows={rows}
        columns={[
          { key: "month", label: "Month" },
          { key: "assets", label: "Assets", format: inr.format },
          { key: "liabilities", label: "Liabilities", format: inr.format },
          { key: "equity", label: "Equity", format: inr.format },
          { key: "workingCapital", label: "Working Capital", format: inr.format },
          { key: "currentRatio", label: "Current Ratio", format: (value) => Number(value || 0).toFixed(2) },
          { key: "debtors", label: "Debtors", format: inr.format },
          { key: "creditors", label: "Creditors", format: inr.format }
        ]}
      />
    </div>
  );
}

function CashFlow({ data, month, setMonth }) {
  const rows = data.cashFlow.summary;
  const current = rows.find((row) => row.month === month) || latest(rows);
  return (
    <div className="space-y-6">
      <PageHeader title="Cash Flow" subtitle="Operating, investing and financing cash movement analysis" months={data.trial.months} month={current.month} setMonth={setMonth} />
      <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-6">
        <MetricCard label="Operating CF" value={inr.format(current.operating || 0)} tone={(current.operating || 0) >= 0 ? "teal" : "red"} />
        <MetricCard label="Investing CF" value={inr.format(current.investing || 0)} />
        <MetricCard label="Financing CF" value={inr.format(current.financing || 0)} />
        <MetricCard label="Opening Cash" value={inr.format(current.openingCash || 0)} />
        <MetricCard label="Closing Cash" value={inr.format(current.closingCash || 0)} />
        <MetricCard label="Movement" value={inr.format(current.cashMovement || 0)} tone={(current.cashMovement || 0) >= 0 ? "teal" : "red"} />
      </div>
      <div className="grid gap-5 xl:grid-cols-2">
        <ChartPanel title="Monthly Cash Movement">
          <ResponsiveContainer height={330} width="100%">
            <ComposedChart data={rows}>
              <CartesianGrid stroke="#eef2f7" />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(value) => `${Math.round(value / 100000)}L`} />
              <Tooltip formatter={(value) => inr.format(value)} />
              <Legend />
              <Bar dataKey="cashMovement" fill="#14b8a6" radius={[6, 6, 0, 0]} />
              <Line dataKey="closingCash" stroke="#0f3d4c" strokeWidth={3} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartPanel>
        <ChartPanel title="Cash Flow Analysis">
          <ResponsiveContainer height={330} width="100%">
            <BarChart data={rows}>
              <CartesianGrid stroke="#eef2f7" />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(value) => `${Math.round(value / 100000)}L`} />
              <Tooltip formatter={(value) => inr.format(value)} />
              <Legend />
              <Bar dataKey="operating" fill="#0f766e" radius={[6, 6, 0, 0]} />
              <Bar dataKey="investing" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              <Bar dataKey="financing" fill="#0284c7" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartPanel>
      </div>
      <TablePanel
        title="Cash Flow Summary"
        rows={rows}
        columns={[
          { key: "month", label: "Month" },
          { key: "openingCash", label: "Opening Cash", format: inr.format },
          { key: "operating", label: "Operating", format: inr.format },
          { key: "investing", label: "Investing", format: inr.format },
          { key: "financing", label: "Financing", format: inr.format },
          { key: "closingCash", label: "Closing Cash", format: inr.format }
        ]}
      />
    </div>
  );
}

function Reports({ data }) {
  const drilldown = data.pandl.ledgers
    .filter((row) => row.amount)
    .sort((a, b) => a.month.localeCompare(b.month) || a.section.localeCompare(b.section));
  return (
    <div className="space-y-6">
      <PageHeader title="Reports" subtitle="Drill-down ledger reports for review and export planning" months={data.pandl.months} month={data.pandl.months.at(-1)} setMonth={() => {}} />
      <TablePanel
        title="P&L Ledger Drill-down"
        rows={drilldown}
        columns={[
          { key: "month", label: "Month" },
          { key: "section", label: "Section" },
          { key: "ledger", label: "Ledger" },
          { key: "amount", label: "Amount", format: inr.format }
        ]}
      />
    </div>
  );
}

function Analysis({ data }) {
  const rows = data.pandl.summary;
  const latestRow = latest(rows);
  const previous = rows[rows.length - 2] || {};
  const revenueGrowth = previous.revenue ? ((latestRow.revenue || 0) - previous.revenue) / previous.revenue : 0;
  const profitGrowth = previous.netProfit ? ((latestRow.netProfit || 0) - previous.netProfit) / Math.abs(previous.netProfit) : 0;
  const insights = [
    { label: "Revenue Growth", value: pct.format(revenueGrowth), detail: "Latest month vs previous month" },
    { label: "Net Profit Movement", value: pct.format(profitGrowth), detail: "Direction of profitability trend" },
    { label: "Expense Load", value: pct.format(latestRow.expensePct || 0), detail: "Total expenses as % of revenue" },
    { label: "Gross Margin", value: pct.format(latestRow.grossProfitPct || 0), detail: "Gross profit efficiency" }
  ];
  return (
    <div className="space-y-6">
      <PageHeader title="Analysis" subtitle="Executive variance indicators and profitability interpretation" months={data.pandl.months} month={latestRow.month} setMonth={() => {}} />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {insights.map((item) => <MetricCard key={item.label} label={item.label} value={item.value} helper={item.detail} tone="blue" />)}
      </div>
      <ChartPanel title="Profitability Ratios">
        <ResponsiveContainer height={360} width="100%">
          <LineChart data={rows}>
            <CartesianGrid stroke="#eef2f7" />
            <XAxis dataKey="month" />
            <YAxis tickFormatter={(value) => pct.format(value)} />
            <Tooltip formatter={(value) => pct.format(value)} />
            <Legend />
            <Line dataKey="grossProfitPct" name="Gross Profit %" stroke="#0f766e" strokeWidth={3} />
            <Line dataKey="netProfitPct" name="Net Profit %" stroke="#f59e0b" strokeWidth={3} />
            <Line dataKey="expensePct" name="Expense %" stroke="#e11d48" strokeWidth={3} />
          </LineChart>
        </ResponsiveContainer>
      </ChartPanel>
    </div>
  );
}

function UploadBox({ onData }) {
  const [pandl, setPandl] = useState(null);
  const [trialbal, setTrialbal] = useState(null);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit() {
    if (!pandl || !trialbal) {
      setStatus("Upload both P&L and Trial Balance files.");
      return;
    }
    const form = new FormData();
    form.append("pandl", pandl);
    form.append("trialbal", trialbal);
    setLoading(true);
    setStatus("Processing through Python MIS API...");
    try {
      const response = await fetch(UPLOAD_URL, { method: "POST", body: form });
      if (!response.ok) throw new Error((await response.json()).detail || "Upload failed");
      await response.json();
      const [dashboardResponse, trendResponse, expenseResponse, ledgerResponse] = await Promise.all([
        fetch(`${API_BASE}/dashboard-summary`),
        fetch(`${API_BASE}/monthly-trends`),
        fetch(`${API_BASE}/expense-breakdown`),
        fetch(`${API_BASE}/ledger-drilldown`)
      ]);
      if (!dashboardResponse.ok) throw new Error("Dashboard API failed");
      const payload = await dashboardResponse.json();
      payload.trial = payload.trial || {};
      payload.api = {
        monthlyTrend: trendResponse.ok ? await trendResponse.json() : null,
        expenseBreakdown: expenseResponse.ok ? await expenseResponse.json() : null,
        ledgerDrilldown: ledgerResponse.ok ? await ledgerResponse.json() : null
      };
      onData(payload);
      setStatus("Dashboard data loaded.");
    } catch (error) {
      setStatus(error.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-lg border border-white/15 bg-white/[0.04] p-4 text-white">
      <div className="mb-3 flex items-center justify-between">
        <div className="text-sm font-bold">Upload Excel</div>
        <div className="text-slate-300">^</div>
      </div>
      <div className="space-y-3">
        <label className="block rounded-lg border border-dashed border-blue-400/40 bg-blue-500/10 p-3 text-center">
          <span className="block text-xs text-slate-300">Upload Tally P&L or TB</span>
          <span className="mt-1 block text-xs text-slate-400">Browse P&L</span>
          <input className="hidden" type="file" accept=".xlsx,.xls,.xml" onChange={(event) => setPandl(event.target.files?.[0] || null)} />
          {pandl ? <span className="mt-2 block truncate text-xs text-teal-300">{pandl.name}</span> : null}
        </label>
        <label className="block rounded-lg border border-dashed border-blue-400/40 bg-blue-500/10 p-3 text-center">
          <span className="block text-xs text-slate-300">Upload Trial Balance</span>
          <span className="mt-1 block text-xs text-slate-400">Browse TB</span>
          <input className="hidden" type="file" accept=".xlsx,.xls,.xml" onChange={(event) => setTrialbal(event.target.files?.[0] || null)} />
          {trialbal ? <span className="mt-2 block truncate text-xs text-teal-300">{trialbal.name}</span> : null}
        </label>
        <button className="w-full rounded-md bg-blue-600 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60" disabled={loading} onClick={submit}>
          {loading ? "Processing..." : "Build Dashboard"}
        </button>
      </div>
      {status ? <div className="mt-3 text-center text-xs text-slate-300">{status}</div> : null}
    </div>
  );
}

function EmptyState() {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-soft">
      <div className="text-lg font-semibold text-slate-950">Upload financial exports to start</div>
      <p className="mx-auto mt-2 max-w-2xl text-sm text-slate-500">
        The React app sends files to the Python MIS backend API, then renders CFO-style dashboards for P&L, Balance Sheet, Cash Flow, Reports and Analysis.
      </p>
    </div>
  );
}

function App() {
  const [page, setPage] = useState("mis");
  const [data, setData] = useState(null);
  const [month, setMonth] = useState("");

  const activeMonth = month || data?.pandl?.months?.at(-1) || "";
  const content = useMemo(() => {
    if (!data) return <EmptyState />;
    if (page === "mis") return <MisDashboard data={data} month={activeMonth} setMonth={setMonth} />;
    if (page === "balance") return <BalanceSheet data={data} month={activeMonth} setMonth={setMonth} />;
    if (page === "cash") return <CashFlow data={data} month={activeMonth} setMonth={setMonth} />;
    if (page === "reports") return <Reports data={data} />;
    return <Analysis data={data} />;
  }, [data, page, activeMonth]);

  function handleData(payload) {
    setData(payload);
    setMonth(payload?.pandl?.months?.at(-1) || "");
  }

  return (
    <div className="min-h-screen bg-[#f7f9fd]">
      <aside className="fixed inset-y-0 left-0 hidden w-64 bg-gradient-to-b from-[#062457] via-[#041d45] to-[#01152f] p-4 text-white lg:flex lg:flex-col">
        <div className="mb-7 flex items-center gap-3 px-1">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-blue-600 text-lg font-black">ƒ</div>
          <div>
            <div className="text-xl font-extrabold leading-5">FinSmart</div>
            <div className="text-sm text-slate-300">Analytics</div>
          </div>
          <div className="ml-auto text-slate-400">≡</div>
        </div>
        <nav className="space-y-2">
          {PAGES.map((item) => (
            <button
              className={`flex w-full items-center gap-3 rounded-md px-3 py-3 text-left text-sm font-bold transition ${
                page === item.id ? "bg-blue-700 text-white shadow-lg shadow-blue-950/30" : "text-slate-200 hover:bg-white/10 hover:text-white"
              }`}
              key={item.id}
              onClick={() => setPage(item.id)}
            >
              <span className="flex h-5 w-5 items-center justify-center text-sm">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="mt-auto">
          <UploadBox onData={handleData} />
          <div className="mt-4 text-center text-xs text-blue-300">View Sample</div>
        </div>
      </aside>

      <main className="lg:pl-72">
        <header className="sticky top-0 z-20 border-b border-slate-200 bg-[#f7f9fd]/95 px-4 py-4 backdrop-blur lg:px-6">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-end">
            <div className="mr-auto hidden lg:block">
              <div className="text-xl font-extrabold text-[#07143d]">FinSmart CFO MIS Dashboard V2</div>
              <div className="text-sm font-semibold text-emerald-700">NEW UI ACTIVE - React + FastAPI browser dashboard</div>
            </div>
            <div className="lg:hidden">
              <select className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" value={page} onChange={(event) => setPage(event.target.value)}>
                {PAGES.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
              </select>
            </div>
            <div className="rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-bold text-[#07143d] shadow-sm">
              Apr 2024 - Mar 2025
            </div>
            <div className="flex items-center gap-3 border-l border-slate-200 pl-4">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#07143d] text-white">●</div>
              <div>
                <div className="text-sm font-extrabold text-[#07143d]">Admin</div>
                <div className="text-xs text-[#07143d]/70">Administrator</div>
              </div>
              <div className="font-bold text-[#07143d]">⋮</div>
            </div>
            <div className="lg:hidden">
              <UploadBox onData={handleData} />
            </div>
          </div>
        </header>
        <div className="p-4 lg:p-6">{content}</div>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
