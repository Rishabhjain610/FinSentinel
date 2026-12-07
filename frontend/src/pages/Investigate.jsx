import React, { useContext, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import axios from "axios";
import {
  ArrowLeft,
  Bot,
  CheckCircle,
  MessageSquare,
  Play,
  ShieldAlert,
  User,
  XCircle,
} from "lucide-react";
import SarReportCard from "../components/SarReportCard.jsx";
import { AlertDataContext } from "../context/AlertDataContext.jsx";
import { ServerDataContext } from "../context/ServerDataContext.jsx";

const STATUS_BADGES = {
  OPEN: "bg-amber-50 text-amber-800 border-amber-200",
  ESCALATED: "bg-red-50 text-red-700 border-red-200",
  DISMISSED: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

const Investigate = () => {
  const { alertId } = useParams();
  const { serverUrl } = useContext(ServerDataContext);
  const { alerts, getAlerts } = useContext(AlertDataContext);

  const [days, setDays] = useState(90);
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [historyData, setHistoryData] = useState(null);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const [sarData, setSarData] = useState(null);
  const [factCheckPassed, setFactCheckPassed] = useState(null);
  const [rewriteCount, setRewriteCount] = useState(null);
  const [runningAgent, setRunningAgent] = useState(false);

  const [question, setQuestion] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [askingChat, setAskingChat] = useState(false);

  const [analystNotes, setAnalystNotes] = useState("");
  const [resolving, setResolving] = useState(false);
  const [resolvedMsg, setResolvedMsg] = useState("");
  const [showAllTxns, setShowAllTxns] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = async (lookback = days, onlyFlagged = flaggedOnly) => {
    setLoadingHistory(true);
    setError("");
    try {
      const res = await axios.get(
        `${serverUrl}/investigate/${encodeURIComponent(alertId)}/history`,
        { params: { days: lookback, flagged_only: onlyFlagged } }
      );
      setHistoryData(res.data);
      if (res.data.sar_report) {
        setSarData(res.data.sar_report);
      }
      if (res.data.analyst_notes) {
        setAnalystNotes(res.data.analyst_notes);
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Failed to load history");
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    loadHistory(days, flaggedOnly);
  }, [alertId, days, flaggedOnly]);

  useEffect(() => {
    const match = (alerts || []).find((a) => a.alert_id === alertId);
    if (match?.sar_report) {
      setSarData(match.sar_report);
    }
    if (match?.analyst_notes) {
      setAnalystNotes(match.analyst_notes);
    }
  }, [alerts, alertId]);

  const handleRunAgent = async () => {
    setRunningAgent(true);
    setError("");
    try {
      const res = await axios.post(
        `${serverUrl}/investigate/${encodeURIComponent(alertId)}`
      );
      setSarData(res.data.sar_report);
      setFactCheckPassed(res.data.fact_check_passed);
      setRewriteCount(res.data.rewrite_count);
      await getAlerts();
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Investigation failed");
    } finally {
      setRunningAgent(false);
    }
  };

  const handleChatSubmit = async (e) => {
    e.preventDefault();
    const q = question.trim();
    if (!q) return;
    setAskingChat(true);
    setError("");
    setQuestion("");
    setChatHistory((prev) => [...prev, { role: "analyst", text: q }]);
    try {
      const res = await axios.post(
        `${serverUrl}/investigate/${encodeURIComponent(alertId)}/chat`,
        { question: q }
      );
      setChatHistory((prev) => [...prev, { role: "agent", text: res.data.answer }]);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Chat failed");
    } finally {
      setAskingChat(false);
    }
  };

  const handleResolve = async (decision) => {
    setResolving(true);
    setError("");
    setResolvedMsg("");
    try {
      const res = await axios.post(
        `${serverUrl}/investigate/${encodeURIComponent(alertId)}/resolve`,
        { status: decision, analyst_notes: analystNotes }
      );
      setResolvedMsg(
        `Alert ${res.data.alert_id} marked as ${res.data.status} (AuditLog saved).`
      );
      await loadHistory(days, flaggedOnly);
      await getAlerts();
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Resolve failed");
    } finally {
      setResolving(false);
    }
  };

  const customer = historyData?.customer;
  const summary = historyData?.summary;
  const txns = historyData?.transactions || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back
          </Link>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl font-bold font-mono text-slate-900">
                {alertId}
              </h1>
              {historyData?.status && (
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                    STATUS_BADGES[historyData.status] || "bg-slate-100 text-slate-700"
                  }`}
                >
                  {historyData.status}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500">
              AI Compliance SAR Investigation &amp; HITL Resolution
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleRunAgent}
          disabled={runningAgent}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
        >
          <Play className="h-4 w-4" />
          {runningAgent
            ? "Running Gather -> Draft -> Fact-Check..."
            : sarData
            ? "Re-run AI Investigation"
            : "Run AI Investigation"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {resolvedMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle className="h-4 w-4" />
          {resolvedMsg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Customer KYC + Manual X-Day History */}
        <div className="space-y-6 lg:col-span-5">
          {customer && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
              <div className="flex items-center gap-2">
                <User className="h-4 w-4 text-slate-700" />
                <h2 className="text-sm font-semibold text-slate-900">
                  Customer KYC Profile
                </h2>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <p className="text-slate-500">Customer</p>
                  <p className="mt-0.5 font-semibold text-slate-900">
                    {customer.name}
                  </p>
                  <p className="font-mono text-slate-500">{customer.customer_id}</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <p className="text-slate-500">KYC &amp; Risk</p>
                  <p className="mt-0.5 font-semibold text-slate-900">
                    {customer.kyc_tier} | {customer.risk_rating}
                  </p>
                  <p className="text-slate-500">Country: {customer.country}</p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <p className="text-slate-500">Declared Income</p>
                  <p className="mt-0.5 font-semibold text-slate-900">
                    ₹{Number(customer.declared_income || 0).toLocaleString()}
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <p className="text-slate-500">{days}-Day Volume</p>
                  <p className="mt-0.5 font-semibold text-slate-900">
                    ₹{Number(summary?.total_amount || 0).toLocaleString()}
                  </p>
                  <p className="text-red-700">
                    {summary?.previously_flagged_count || 0} flagged /{" "}
                    {summary?.total_transactions || 0} txns
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Manual Check Transaction History */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">
                Manual Check History
              </h2>
              <div className="flex items-center gap-2 text-xs">
                <select
                  value={days}
                  onChange={(e) => setDays(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-slate-800 focus:outline-none"
                >
                  <option value={30}>30 Days</option>
                  <option value={90}>90 Days</option>
                  <option value={180}>180 Days</option>
                  <option value={365}>365 Days</option>
                </select>
                <label className="inline-flex items-center gap-1.5 text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={flaggedOnly}
                    onChange={(e) => setFlaggedOnly(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  Flagged only
                </label>
              </div>
            </div>

            <div className="divide-y divide-slate-100">
              {loadingHistory ? (
                <p className="py-6 text-center text-xs text-slate-500">
                  Loading customer ledger...
                </p>
              ) : txns.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-500">
                  No transactions in this window.
                </p>
              ) : (
                (showAllTxns ? txns : txns.slice(0, 8)).map((t) => (
                  <div
                    key={t.txn_id}
                    className="py-2.5 flex items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <p className="font-mono text-slate-800">{t.txn_id}</p>
                      <p className="text-slate-500">
                        {t.txn_type} &bull; ₹{Number(t.amount).toLocaleString()}
                      </p>
                    </div>
                    <div className="text-right">
                      <span
                        className={`inline-block rounded px-2 py-0.5 font-mono font-semibold ${
                          t.is_flagged
                            ? "bg-red-50 text-red-700 border border-red-200"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {(t.risk_score * 100).toFixed(1)}%
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
            {txns.length > 8 && (
              <div className="pt-2 border-t border-slate-100 text-center">
                <button
                  type="button"
                  onClick={() => setShowAllTxns((prev) => !prev)}
                  className="text-xs font-medium text-blue-700 hover:text-blue-800 cursor-pointer"
                >
                  {showAllTxns ? "Show fewer" : `Show all ${txns.length} transactions`}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: LangGraph SAR + Follow-up Chat + HITL */}
        <div className="space-y-6 lg:col-span-7">
          {runningAgent && (
            <div className="rounded-xl border border-blue-200 bg-blue-50 p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-blue-900">
                <Bot className="h-4 w-4 animate-pulse" />
                AI Compliance Agent Running...
              </div>
              <p className="text-xs text-blue-800">
                1. Reviewing customer ledger &amp; policy rules &rarr; 2. Drafting structured SAR &rarr; 3. Verifying every [Section] citation.
              </p>
            </div>
          )}

          {sarData ? (
            <SarReportCard
              sar={sarData}
              factCheckPassed={factCheckPassed}
              rewriteCount={rewriteCount}
              customer={customer}
              status={historyData?.status}
            />
          ) : (
            !runningAgent && (
              <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center space-y-2">
                <Bot className="mx-auto h-8 w-8 text-slate-400" />
                <p className="text-sm font-medium text-slate-700">
                  No SAR draft generated yet
                </p>
                <p className="text-xs text-slate-500">
                  Click &ldquo;Run AI Investigation&rdquo; above to generate a cited SAR draft.
                </p>
              </div>
            )
          )}

          {/* Analyst Follow-Up Chat */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <div className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-slate-700" />
              <h2 className="text-sm font-semibold text-slate-900">
                Analyst Follow-Up Q&amp;A (Grounded in Saved SAR)
              </h2>
            </div>

            {chatHistory.length > 0 && (
              <div className="space-y-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3">
                {chatHistory.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`rounded-lg px-3 py-2 text-xs leading-relaxed ${
                      msg.role === "analyst"
                        ? "ml-8 bg-slate-900 text-white"
                        : "mr-8 bg-white text-slate-800 border border-slate-200"
                    }`}
                  >
                    <span
                      className={`block text-[10px] font-semibold uppercase tracking-wider mb-1 ${
                        msg.role === "analyst" ? "text-slate-300" : "text-slate-500"
                      }`}
                    >
                      {msg.role === "analyst" ? "Analyst" : "FinSentinel Agent"}
                    </span>
                    <span className="whitespace-pre-line">{msg.text}</span>
                  </div>
                ))}
              </div>
            )}

            <form onSubmit={handleChatSubmit} className="flex gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask about cited RBI sections, structuring risk, or timeline..."
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
              />
              <button
                type="submit"
                disabled={askingChat || !question.trim()}
                className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
              >
                {askingChat ? "Thinking..." : "Ask"}
              </button>
            </form>
          </div>

          {/* Human-in-the-Loop Resolution */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">
              Human-in-the-Loop (HITL) Decision
            </h2>
            <textarea
              rows={3}
              value={analystNotes}
              onChange={(e) => setAnalystNotes(e.target.value)}
              placeholder="Enter compliance officer justification notes (saved to AuditLog)..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
            />
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                disabled={resolving}
                onClick={() => handleResolve("ESCALATED")}
                className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50 cursor-pointer"
              >
                <ShieldAlert className="h-4 w-4" />
                Escalate to FIU-IND
              </button>
              <button
                type="button"
                disabled={resolving}
                onClick={() => handleResolve("DISMISSED")}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50 cursor-pointer"
              >
                <XCircle className="h-4 w-4" />
                Dismiss False Positive
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Investigate;
