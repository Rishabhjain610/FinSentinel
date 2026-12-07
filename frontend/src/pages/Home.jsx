import React, { useContext, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  FileSpreadsheet,
  FileUp,
  RefreshCw,
  Send,
  ShieldCheck,
  Trash2,
  Zap,
} from "lucide-react";
import ShapChart from "../components/ShapChart.jsx";
import { AlertDataContext } from "../context/AlertDataContext.jsx";
import { ServerDataContext } from "../context/ServerDataContext.jsx";

const INITIAL_TXN = {
  customer_id: "CUST-1001",
  amount: 450000,
  txn_type: "TRANSFER",
  country: "IN",
  old_balance_orig: 450000,
  new_balance_orig: 0,
  old_balance_dest: 10000,
  new_balance_dest: 460000,
};

const COUNTRY_OPTIONS = [
  { code: "IN", label: "IN — India" },
  { code: "US", label: "US — United States" },
  { code: "GB", label: "GB — United Kingdom" },
  { code: "AE", label: "AE — UAE" },
  { code: "SG", label: "SG — Singapore" },
  { code: "IR", label: "IR — Iran (FATF Blacklist)" },
  { code: "KP", label: "KP — North Korea (FATF Blacklist)" },
  { code: "MM", label: "MM — Myanmar (FATF Blacklist)" },
  { code: "NG", label: "NG — Nigeria (FATF Greylist)" },
  { code: "SY", label: "SY — Syria (FATF Greylist)" },
  { code: "VN", label: "VN — Vietnam (FATF Greylist)" },
  { code: "ZA", label: "ZA — South Africa (FATF Greylist)" },
  { code: "KE", label: "KE — Kenya (FATF Greylist)" },
  { code: "PH", label: "PH — Philippines (FATF Greylist)" },
];

const STATUS_BADGES = {
  OPEN: "bg-amber-50 text-amber-800 border-amber-200",
  ESCALATED: "bg-red-50 text-red-700 border-red-200",
  DISMISSED: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

const SAMPLE_POLICY_QUESTIONS = [
  "What is Customer Due Diligence (CDD)?",
  "When must an STR be filed?",
  "Wire transfer rules above Rs 50,000?",
];

const Home = () => {
  const { serverUrl } = useContext(ServerDataContext);
  const { alerts, loadingAlerts, getAlerts } = useContext(AlertDataContext);

  const [txn, setTxn] = useState(INITIAL_TXN);
  const [scoreResult, setScoreResult] = useState(null);
  const [scoring, setScoring] = useState(false);

  const [csvFile, setCsvFile] = useState(null);
  const [csvResult, setCsvResult] = useState(null);
  const [uploadingCsv, setUploadingCsv] = useState(false);

  const [pdfFile, setPdfFile] = useState(null);
  const [uploadingPdf, setUploadingPdf] = useState(false);
  const [pdfResult, setPdfResult] = useState(null);

  const [policyQuery, setPolicyQuery] = useState("");
  const [policyChat, setPolicyChat] = useState([]);
  const [askingPolicy, setAskingPolicy] = useState(false);

  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showAllAlerts, setShowAllAlerts] = useState(false);
  const [error, setError] = useState("");

  const handleScoreSubmit = async (e) => {
    e.preventDefault();
    setScoring(true);
    setError("");
    try {
      const payload = {
        ...txn,
        amount: Number(txn.amount),
        old_balance_orig: Number(txn.old_balance_orig),
        new_balance_orig: Number(txn.new_balance_orig),
        old_balance_dest: Number(txn.old_balance_dest),
        new_balance_dest: Number(txn.new_balance_dest),
      };
      const res = await axios.post(`${serverUrl}/transactions/score`, payload);
      setScoreResult(res.data);
      if (res.data.is_flagged) {
        await getAlerts();
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Scoring failed");
    } finally {
      setScoring(false);
    }
  };

  const handleCsvUpload = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setUploadingCsv(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", csvFile);
      const res = await axios.post(`${serverUrl}/transactions/batch-csv`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setCsvResult(res.data);
      await getAlerts();
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Batch upload failed");
    } finally {
      setUploadingCsv(false);
    }
  };

  const handlePdfUpload = async (e) => {
    e.preventDefault();
    if (!pdfFile) return;
    setUploadingPdf(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", pdfFile);
      const res = await axios.post(`${serverUrl}/policies/upload`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setPdfResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Policy upload failed");
    } finally {
      setUploadingPdf(false);
    }
  };

  const askPolicyQuestion = async (questionText) => {
    const q = (questionText ?? policyQuery).trim();
    if (!q || askingPolicy) return;
    setAskingPolicy(true);
    setError("");
    if (!questionText) setPolicyQuery("");
    setPolicyChat((prev) => [...prev, { role: "user", text: q }]);
    try {
      const res = await axios.get(`${serverUrl}/policies/search`, {
        params: { query: q, top_k: 5 },
      });
      setPolicyChat((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.data.answer,
          citations: res.data.citations || [],
        },
      ]);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Policy assistant failed");
    } finally {
      setAskingPolicy(false);
    }
  };

  const handlePolicySubmit = (e) => {
    e.preventDefault();
    askPolicyQuestion();
  };

  const applyPreset = (type) => {
    if (type === "fraud") {
      setTxn({
        customer_id: "CUST-1001",
        amount: 450000,
        txn_type: "TRANSFER",
        country: "IN",
        old_balance_orig: 450000,
        new_balance_orig: 0,
        old_balance_dest: 10000,
        new_balance_dest: 460000,
      });
    } else if (type === "fatf") {
      setTxn({
        customer_id: "CUST-FATF-IR",
        amount: 25000,
        txn_type: "TRANSFER",
        country: "IR",
        old_balance_orig: 120000,
        new_balance_orig: 95000,
        old_balance_dest: 15000,
        new_balance_dest: 40000,
      });
    } else {
      setTxn({
        customer_id: "CUST-1002",
        amount: 2500,
        txn_type: "PAYMENT",
        country: "IN",
        old_balance_orig: 85000,
        new_balance_orig: 82500,
        old_balance_dest: 12000,
        new_balance_dest: 14500,
      });
    }
  };

  const filteredAlerts =
    statusFilter === "ALL"
      ? alerts
      : alerts.filter((a) => a.status === statusFilter);

  const visibleAlerts = showAllAlerts ? filteredAlerts : filteredAlerts.slice(0, 7);

  const counts = {
    total: alerts.length,
    open: alerts.filter((a) => a.status === "OPEN").length,
    escalated: alerts.filter((a) => a.status === "ESCALATED").length,
    dismissed: alerts.filter((a) => a.status === "DISMISSED").length,
  };

  return (
    <div className="space-y-5">
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Total Alerts</p>
          <p className="mt-1 text-2xl font-bold text-slate-900">{counts.total}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-xs">
          <p className="text-xs font-medium text-amber-700">Open Investigations</p>
          <p className="mt-1 text-2xl font-bold text-amber-700">{counts.open}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-xs">
          <p className="text-xs font-medium text-red-700">Escalated (FIU-IND)</p>
          <p className="mt-1 text-2xl font-bold text-red-700">{counts.escalated}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-xs">
          <p className="text-xs font-medium text-emerald-700">Dismissed</p>
          <p className="mt-1 text-2xl font-bold text-emerald-700">{counts.dismissed}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 items-start">
        {/* Left Column: Transaction Scorer + Batch CSV + Policy Upload */}
        <div className="space-y-5 lg:col-span-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-slate-700" />
                <h2 className="text-sm font-semibold text-slate-900">
                  Real-Time Transaction Scorer
                </h2>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => applyPreset("fraud")}
                  className="rounded-md border border-red-200 bg-red-50 px-2.5 py-1 text-[11px] font-medium text-red-700 hover:bg-red-100 cursor-pointer"
                >
                  Fraud Preset
                </button>
                <button
                  type="button"
                  onClick={() => applyPreset("fatf")}
                  className="rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-800 hover:bg-amber-100 cursor-pointer"
                >
                  FATF Preset
                </button>
                <button
                  type="button"
                  onClick={() => applyPreset("normal")}
                  className="rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100 cursor-pointer"
                >
                  Normal Preset
                </button>
              </div>
            </div>

            <form onSubmit={handleScoreSubmit} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Customer ID
                  </label>
                  <input
                    type="text"
                    required
                    value={txn.customer_id}
                    onChange={(e) => setTxn({ ...txn, customer_id: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Type
                  </label>
                  <select
                    value={txn.txn_type}
                    onChange={(e) => setTxn({ ...txn, txn_type: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  >
                    <option value="TRANSFER">TRANSFER</option>
                    <option value="CASH_OUT">CASH_OUT</option>
                    <option value="PAYMENT">PAYMENT</option>
                    <option value="DEBIT">DEBIT</option>
                    <option value="CASH_IN">CASH_IN</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Amount (INR)
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="any"
                    required
                    value={txn.amount}
                    onChange={(e) => setTxn({ ...txn, amount: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Jurisdiction (FATF)
                  </label>
                  <select
                    value={txn.country}
                    onChange={(e) => setTxn({ ...txn, country: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  >
                    {COUNTRY_OPTIONS.map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Orig Old Balance
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="any"
                    required
                    value={txn.old_balance_orig}
                    onChange={(e) =>
                      setTxn({ ...txn, old_balance_orig: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Orig New Balance
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="any"
                    required
                    value={txn.new_balance_orig}
                    onChange={(e) =>
                      setTxn({ ...txn, new_balance_orig: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Dest Old Balance
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="any"
                    required
                    value={txn.old_balance_dest}
                    onChange={(e) =>
                      setTxn({ ...txn, old_balance_dest: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Dest New Balance
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="any"
                    required
                    value={txn.new_balance_dest}
                    onChange={(e) =>
                      setTxn({ ...txn, new_balance_dest: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={scoring}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 transition cursor-pointer"
              >
                <Send className="h-4 w-4" />
                {scoring ? "Scoring..." : "Score Transaction"}
              </button>
            </form>

            {scoreResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-mono text-slate-500">
                      {scoreResult.txn_id}
                    </p>
                    <p className="text-lg font-bold text-slate-900">
                      Risk Score: {(scoreResult.risk_score * 100).toFixed(2)}%
                    </p>
                  </div>
                  {scoreResult.is_flagged ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-700 border border-red-200">
                      <AlertTriangle className="h-3.5 w-3.5" /> FLAGGED
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200">
                      <ShieldCheck className="h-3.5 w-3.5" /> CLEAR
                    </span>
                  )}
                </div>

                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    Key Risk Factors
                  </p>
                  <ShapChart drivers={scoreResult.top_drivers} />
                </div>

                {scoreResult.alert_id && (
                  <Link
                    to={`/investigate/${scoreResult.alert_id}`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-700 hover:text-blue-800"
                  >
                    Investigate Alert {scoreResult.alert_id}
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                )}
              </div>
            )}
          </div>

          {/* Batch CSV Scorer */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2">
              <FileSpreadsheet className="h-4 w-4 text-slate-700" />
              <h2 className="text-sm font-semibold text-slate-900">
                Batch CSV Scoring
              </h2>
            </div>
            <p className="text-xs text-slate-500">
              Upload a transaction CSV file to score multiple records and detect 90-day structuring patterns.
            </p>
            <form onSubmit={handleCsvUpload} className="flex flex-col gap-2.5 sm:flex-row">
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border file:border-slate-200 file:bg-slate-50 file:px-3 file:py-2 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-slate-100"
              />
              <button
                type="submit"
                disabled={!csvFile || uploadingCsv}
                className="shrink-0 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
              >
                {uploadingCsv ? "Processing..." : "Run Batch"}
              </button>
            </form>

            {csvResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700 flex items-center justify-between">
                <span>
                  Processed: <strong>{csvResult.total_processed}</strong>
                </span>
                <span className="text-red-700">
                  Flagged: <strong>{csvResult.flagged_count}</strong>
                </span>
              </div>
            )}
          </div>

          {/* Upload Compliance Policy PDF */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2">
              <FileUp className="h-4 w-4 text-slate-700" />
              <h2 className="text-sm font-semibold text-slate-900">
                Upload Compliance Policy PDF
              </h2>
            </div>
            <p className="text-xs text-slate-500">
              Add RBI Master Directions or PMLA guidelines so the assistant can cite them in answers and SAR reports.
            </p>
            <form onSubmit={handlePdfUpload} className="flex flex-col gap-2.5 sm:flex-row">
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border file:border-slate-200 file:bg-slate-50 file:px-3 file:py-2 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-slate-100"
              />
              <button
                type="submit"
                disabled={!pdfFile || uploadingPdf}
                className="shrink-0 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
              >
                {uploadingPdf ? "Uploading..." : "Upload PDF"}
              </button>
            </form>

            {pdfResult?.uploaded && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800">
                {pdfResult.uploaded.map((item, idx) => (
                  <p key={idx}>
                    Added <strong>{item.filename}</strong> ({item.chunks_indexed} sections ready)
                  </p>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Live Alert Queue + Chatbot-style Policy Assistant */}
        <div className="space-y-5 lg:col-span-7">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <h2 className="text-sm font-semibold text-slate-900">
                Live AML Alert Queue
              </h2>
              <div className="flex items-center gap-2">
                <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                  {["ALL", "OPEN", "ESCALATED", "DISMISSED"].map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => {
                        setStatusFilter(st);
                        setShowAllAlerts(false);
                      }}
                      className={`rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer ${
                        statusFilter === st
                          ? "bg-white text-slate-900 shadow-xs"
                          : "text-slate-500 hover:text-slate-800"
                      }`}
                    >
                      {st}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={getAlerts}
                  className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 cursor-pointer"
                  title="Refresh alerts"
                >
                  <RefreshCw className={`h-4 w-4 ${loadingAlerts ? "animate-spin" : ""}`} />
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <th className="pb-2.5 pr-3">Alert ID</th>
                    <th className="pb-2.5 pr-3">Txn ID</th>
                    <th className="pb-2.5 pr-3">Status</th>
                    <th className="pb-2.5 pr-3">SAR Draft</th>
                    <th className="pb-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loadingAlerts ? (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-xs text-slate-500">
                        Loading alerts...
                      </td>
                    </tr>
                  ) : visibleAlerts.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-xs text-slate-500">
                        No alerts found for this filter. Score a suspicious transaction or upload a CSV.
                      </td>
                    </tr>
                  ) : (
                    visibleAlerts.map((alert) => (
                      <tr key={alert.alert_id} className="hover:bg-slate-50">
                        <td className="py-2.5 pr-3 font-mono text-xs font-semibold text-slate-900">
                          {alert.alert_id}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-xs text-slate-600">
                          {alert.txn_id}
                        </td>
                        <td className="py-2.5 pr-3">
                          <span
                            className={`inline-block rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                              STATUS_BADGES[alert.status] || "bg-slate-100 text-slate-700"
                            }`}
                          >
                            {alert.status}
                          </span>
                        </td>
                        <td className="py-2.5 pr-3 text-xs">
                          {alert.sar_report ? (
                            <span className="inline-flex items-center gap-1 text-emerald-700">
                              <CheckCircle2 className="h-3.5 w-3.5" /> Ready
                            </span>
                          ) : (
                            <span className="text-slate-400">Pending</span>
                          )}
                        </td>
                        <td className="py-2.5 text-right">
                          <Link
                            to={`/investigate/${alert.alert_id}`}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            Investigate <ArrowRight className="h-3 w-3" />
                          </Link>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {filteredAlerts.length > 7 && (
              <div className="mt-3 border-t border-slate-100 pt-3 text-center">
                <button
                  type="button"
                  onClick={() => setShowAllAlerts((prev) => !prev)}
                  className="text-xs font-medium text-blue-700 hover:text-blue-800 cursor-pointer"
                >
                  {showAllAlerts
                    ? "Show fewer alerts"
                    : `Show all ${filteredAlerts.length} alerts`}
                </button>
              </div>
            )}
          </div>

          {/* Chatbot-style Compliance Policy Assistant */}
          <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5 bg-slate-50/70">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
                  <Bot className="h-4 w-4" />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-slate-900 leading-tight">
                    Compliance Policy Assistant
                  </h2>
                  <p className="text-[11px] text-emerald-700 flex items-center gap-1 leading-tight mt-0.5">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                    Ready to answer from uploaded RBI / PMLA policies
                  </p>
                </div>
              </div>

              {policyChat.length > 0 && (
                <button
                  type="button"
                  onClick={() => setPolicyChat([])}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:text-red-600 cursor-pointer"
                >
                  <Trash2 className="h-3 w-3" /> Clear
                </button>
              )}
            </div>

            <div className="p-5 space-y-4 bg-slate-50/40">
              {policyChat.length === 0 ? (
                <div className="space-y-3">
                  <div className="flex items-start gap-2.5 max-w-lg">
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700 mt-0.5">
                      <Bot className="h-3.5 w-3.5" />
                    </div>
                    <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-700 shadow-2xs">
                      Hello! Upload a compliance PDF on the left and ask me any RBI KYC or PMLA question. I&apos;ll give you a direct answer with exact section citations.
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2 pl-9">
                    {SAMPLE_POLICY_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => askPolicyQuestion(q)}
                        className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-700 hover:border-slate-300 hover:bg-slate-50 cursor-pointer"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  {policyChat.map((msg, idx) =>
                    msg.role === "user" ? (
                      <div key={idx} className="flex justify-end">
                        <div className="max-w-[80%] rounded-2xl rounded-tr-sm bg-slate-900 px-4 py-2.5 text-xs text-white leading-relaxed">
                          {msg.text}
                        </div>
                      </div>
                    ) : (
                      <div key={idx} className="flex items-start gap-2.5">
                        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700 mt-0.5">
                          <Bot className="h-3.5 w-3.5" />
                        </div>
                        <div className="max-w-[85%] rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3 text-xs text-slate-800 leading-relaxed shadow-2xs">
                          <p className="whitespace-pre-line">{msg.text}</p>
                          {msg.citations?.length > 0 && (
                            <div className="mt-2.5 flex flex-wrap gap-1.5 border-t border-slate-100 pt-2">
                              {msg.citations.map((c, cIdx) => (
                                <span
                                  key={cIdx}
                                  className="inline-flex items-center gap-1 rounded bg-blue-50 px-2 py-0.5 text-[10px] font-medium text-blue-700 border border-blue-200"
                                >
                                  <BookOpen className="h-2.5 w-2.5" />
                                  {c.doc_name} &bull; {c.section}
                                  {c.page_num ? ` (p.${c.page_num})` : ""}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    )
                  )}

                  {askingPolicy && (
                    <div className="flex items-start gap-2.5">
                      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700">
                        <Bot className="h-3.5 w-3.5 animate-pulse" />
                      </div>
                      <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-500">
                        Checking compliance policies...
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            <form
              onSubmit={handlePolicySubmit}
              className="flex items-center gap-2 border-t border-slate-200 bg-white px-4 py-3"
            >
              <input
                type="text"
                value={policyQuery}
                onChange={(e) => setPolicyQuery(e.target.value)}
                placeholder="Ask a compliance question..."
                className="flex-1 rounded-lg border border-slate-300 bg-slate-50 px-3.5 py-2 text-sm text-slate-900 focus:border-blue-600 focus:bg-white focus:outline-none"
              />
              <button
                type="submit"
                disabled={askingPolicy || !policyQuery.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Home;
