import React, { useContext, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Download,
  FileText,
  RefreshCw,
  Search,
} from "lucide-react";
import { downloadSarPdf } from "../components/SarReportCard.jsx";
import { AlertDataContext } from "../context/AlertDataContext.jsx";

const STATUS_BADGES = {
  OPEN: "bg-amber-50 text-amber-800 border-amber-200",
  ESCALATED: "bg-red-50 text-red-700 border-red-200",
  DISMISSED: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

const Reports = () => {
  const { alerts, loadingAlerts, getAlerts } = useContext(AlertDataContext);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [searchTerm, setSearchTerm] = useState("");

  const sarAlerts = (alerts || []).filter((a) => Boolean(a.sar_report));

  const filtered = sarAlerts.filter((a) => {
    const matchesStatus = statusFilter === "ALL" || a.status === statusFilter;
    const q = searchTerm.trim().toLowerCase();
    const matchesQuery =
      !q ||
      a.alert_id.toLowerCase().includes(q) ||
      a.txn_id.toLowerCase().includes(q) ||
      (a.sar_report?.investigation_summary || "").toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Generated SAR Reports
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            All Suspicious Activity Reports saved in the database ({sarAlerts.length} total)
          </p>
        </div>

        <button
          type="button"
          onClick={getAlerts}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loadingAlerts ? "animate-spin" : ""}`} />
          Refresh Reports
        </button>
      </div>

      {/* Filters Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search by Alert ID, Txn ID, or summary..."
            className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
          />
        </div>

        <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
          {["ALL", "OPEN", "ESCALATED", "DISMISSED"].map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`rounded-md px-3 py-1.5 font-medium transition-colors cursor-pointer ${
                statusFilter === st
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {/* SAR List */}
      {loadingAlerts ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
          Loading saved SAR reports...
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center space-y-2">
          <FileText className="mx-auto h-8 w-8 text-slate-400" />
          <p className="text-sm font-medium text-slate-700">
            No generated SAR reports found
          </p>
          <p className="text-xs text-slate-500">
            Open any flagged alert from Transactions &amp; Compliance and click &ldquo;Run AI Investigation&rdquo; to generate and save a SAR report.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {filtered.map((alert) => {
            const sar = alert.sar_report;
            const isEscalate = sar.recommended_action === "ESCALATE";
            const confidencePct = Math.round((sar.confidence ?? 0) * 100);

            return (
              <div
                key={alert.alert_id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <FileText className="h-4 w-4 text-slate-700" />
                    <span className="font-mono text-sm font-bold text-slate-900">
                      {alert.alert_id}
                    </span>
                    <span className="font-mono text-xs text-slate-500">
                      ({alert.txn_id})
                    </span>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                        STATUS_BADGES[alert.status] || "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {alert.status}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                        isEscalate
                          ? "bg-red-50 text-red-700 border-red-200"
                          : "bg-emerald-50 text-emerald-700 border-emerald-200"
                      }`}
                    >
                      {sar.recommended_action} ({confidencePct}%)
                    </span>
                    <button
                      type="button"
                      onClick={() => downloadSarPdf(sar, { status: alert.status })}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50 cursor-pointer"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download PDF
                    </button>
                    <Link
                      to={`/investigate/${alert.alert_id}`}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      View Details <ArrowRight className="h-3 w-3" />
                    </Link>
                  </div>
                </div>

                <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">
                  {sar.investigation_summary}
                </p>

                {sar.cited_claims?.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {sar.cited_claims.map((c, idx) => (
                      <span
                        key={idx}
                        className="inline-flex items-center gap-1 rounded bg-blue-50 px-2.5 py-1 text-[11px] font-medium text-blue-700 border border-blue-200"
                      >
                        <BookOpen className="h-3 w-3" />
                        {c.source} &bull; {c.section}
                      </span>
                    ))}
                  </div>
                )}

                {alert.analyst_notes && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs text-slate-600">
                    <strong className="text-slate-800">Analyst Notes:</strong>{" "}
                    {alert.analyst_notes}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default Reports;
