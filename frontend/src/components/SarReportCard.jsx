import React from "react";
import pdfMake from "pdfmake/build/pdfmake";
import * as pdfFonts from "pdfmake/build/vfs_fonts";
import { CheckCircle2, AlertTriangle, Download, FileText, Quote } from "lucide-react";

const resolvedVfs =
  pdfFonts?.pdfMake?.vfs ||
  pdfFonts?.default?.pdfMake?.vfs ||
  pdfFonts?.default ||
  pdfFonts;
if (resolvedVfs && typeof resolvedVfs === "object") {
  pdfMake.vfs = resolvedVfs;
}

const cleanPdfText = (val) =>
  String(val ?? "")
    .replace(/₹/g, "INR ")
    .replace(/\u2014/g, "-");

export function downloadSarPdf(sar, { customer = null, status = "OPEN" } = {}) {
  if (!sar) return;
  const confidencePct = Math.round((sar.confidence ?? 0) * 100);
  const isEscalate = sar.recommended_action === "ESCALATE";

  const content = [
    {
      text: "FinSentinel - Suspicious Activity Report (SAR)",
      style: "title",
    },
    {
      text: `Alert ID: ${sar.alert_id}   |   Status: ${status || "OPEN"}   |   Generated: ${new Date().toLocaleString()}`,
      style: "subtitle",
      margin: [0, 2, 0, 12],
    },
    {
      table: {
        widths: ["*", "*", "*"],
        body: [
          [
            { text: "ALERT ID", style: "metaLabel" },
            { text: "RECOMMENDED ACTION", style: "metaLabel" },
            { text: "MODEL CONFIDENCE", style: "metaLabel" },
          ],
          [
            { text: sar.alert_id, style: "metaValue" },
            {
              text: sar.recommended_action,
              style: "metaValue",
              color: isEscalate ? "#b91c1c" : "#047857",
            },
            { text: `${confidencePct}%`, style: "metaValue" },
          ],
        ],
      },
      layout: {
        hLineColor: () => "#e2e8f0",
        vLineColor: () => "#e2e8f0",
        fillColor: (rowIndex) => (rowIndex === 0 ? "#f8fafc" : null),
        paddingLeft: () => 8,
        paddingRight: () => 8,
        paddingTop: () => 6,
        paddingBottom: () => 6,
      },
      margin: [0, 0, 0, 14],
    },
  ];

  if (customer) {
    content.push(
      { text: "Customer KYC Profile", style: "sectionHeader" },
      {
        table: {
          widths: ["*", "*", "*"],
          body: [
            [
              { text: `Name: ${cleanPdfText(customer.name)}`, style: "kycCell" },
              { text: `ID: ${cleanPdfText(customer.customer_id)}`, style: "kycCell" },
              { text: `Country: ${cleanPdfText(customer.country)}`, style: "kycCell" },
            ],
            [
              { text: `KYC Tier: ${cleanPdfText(customer.kyc_tier)}`, style: "kycCell" },
              { text: `Risk Rating: ${cleanPdfText(customer.risk_rating)}`, style: "kycCell" },
              {
                text: `Declared Income: INR ${Number(customer.declared_income || 0).toLocaleString()}`,
                style: "kycCell",
              },
            ],
          ],
        },
        layout: {
          hLineColor: () => "#e2e8f0",
          vLineColor: () => "#e2e8f0",
          fillColor: () => "#f8fafc",
          paddingLeft: () => 8,
          paddingRight: () => 8,
          paddingTop: () => 5,
          paddingBottom: () => 5,
        },
        margin: [0, 0, 0, 14],
      }
    );
  }

  content.push(
    { text: "Investigation Summary", style: "sectionHeader" },
    {
      text: cleanPdfText(sar.investigation_summary),
      style: "bodyText",
      margin: [0, 0, 0, 14],
    },
    {
      text: `Cited Regulatory Claims (${sar.cited_claims?.length || 0})`,
      style: "sectionHeader",
    }
  );

  (sar.cited_claims || []).forEach((item, idx) => {
    const claimBody = [
      {
        text: `${idx + 1}. ${cleanPdfText(item.source)}  [${cleanPdfText(item.section)}]`,
        style: "claimSource",
      },
      {
        text: cleanPdfText(item.claim),
        style: "claimText",
        margin: [0, 3, 0, item.quote ? 4 : 0],
      },
    ];

    if (item.quote) {
      claimBody.push({
        text: `"${cleanPdfText(item.quote)}"`,
        style: "claimQuote",
      });
    }

    content.push({
      table: {
        widths: ["*"],
        body: [[{ stack: claimBody }]],
      },
      layout: {
        hLineColor: () => "#e2e8f0",
        vLineColor: () => "#e2e8f0",
        fillColor: () => "#f8fafc",
        paddingLeft: () => 10,
        paddingRight: () => 10,
        paddingTop: () => 8,
        paddingBottom: () => 8,
      },
      margin: [0, 0, 0, 8],
    });
  });

  const docDefinition = {
    pageSize: "A4",
    pageMargins: [40, 40, 40, 40],
    content,
    footer: (currentPage, pageCount) => ({
      text: `FinSentinel AML Compliance Desk  |  Page ${currentPage} of ${pageCount}`,
      alignment: "center",
      fontSize: 8,
      color: "#94a3b8",
      margin: [0, 10, 0, 0],
    }),
    styles: {
      title: { fontSize: 16, bold: true, color: "#0f172a" },
      subtitle: { fontSize: 9, color: "#64748b" },
      metaLabel: { fontSize: 8, bold: true, color: "#64748b" },
      metaValue: { fontSize: 11, bold: true, color: "#0f172a" },
      sectionHeader: {
        fontSize: 11,
        bold: true,
        color: "#0f172a",
        margin: [0, 0, 0, 6],
      },
      kycCell: { fontSize: 9, color: "#334155" },
      bodyText: { fontSize: 10, color: "#1e293b", lineHeight: 1.45 },
      claimSource: { fontSize: 9.5, bold: true, color: "#1d4ed8" },
      claimText: { fontSize: 9.5, color: "#0f172a", lineHeight: 1.35 },
      claimQuote: {
        fontSize: 8.5,
        italics: true,
        color: "#475569",
        lineHeight: 1.35,
      },
    },
    defaultStyle: {
      font: "Roboto",
    },
  };

  pdfMake.createPdf(docDefinition).download(`SAR-${sar.alert_id}.pdf`);
}

const SarReportCard = ({ sar, factCheckPassed, rewriteCount, customer, status }) => {
  if (!sar) return null;

  const isEscalate = sar.recommended_action === "ESCALATE";
  const confidencePct = Math.round((sar.confidence ?? 0) * 100);

  const handleDownloadPdf = () => {
    downloadSarPdf(sar, { customer, status });
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2.5">
          <FileText className="h-5 w-5 text-slate-700" />
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Suspicious Activity Report (SAR) Draft
            </h3>
            <p className="text-xs text-slate-500 font-mono">{sar.alert_id}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {typeof factCheckPassed === "boolean" && (
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium border ${
                factCheckPassed
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-amber-50 text-amber-800 border-amber-200"
              }`}
            >
              {factCheckPassed ? (
                <CheckCircle2 className="h-3.5 w-3.5" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5" />
              )}
              {factCheckPassed ? "Citations Verified" : "Needs Review"}
              {typeof rewriteCount === "number" && rewriteCount > 0
                ? ` (${rewriteCount} rewrite${rewriteCount > 1 ? "s" : ""})`
                : ""}
            </span>
          )}

          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold border ${
              isEscalate
                ? "bg-red-50 text-red-700 border-red-200"
                : "bg-emerald-50 text-emerald-700 border-emerald-200"
            }`}
          >
            {sar.recommended_action} ({confidencePct}% conf.)
          </span>

          <button
            type="button"
            onClick={handleDownloadPdf}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-800 hover:bg-slate-50 cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            Download PDF
          </button>
        </div>
      </div>

      <div>
        <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
          Investigation Summary
        </h4>
        <p className="text-sm leading-relaxed text-slate-700 whitespace-pre-line">
          {sar.investigation_summary}
        </p>
      </div>

      <div>
        <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
          Cited Regulatory Claims ({sar.cited_claims?.length || 0})
        </h4>
        <div className="space-y-3">
          {(sar.cited_claims || []).map((item, idx) => (
            <div
              key={idx}
              className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-800">
                  {item.source}
                </span>
                <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-mono text-blue-700 border border-blue-200">
                  {item.section}
                </span>
              </div>
              <p className="text-sm text-slate-800">{item.claim}</p>
              <div className="flex items-start gap-2 rounded bg-white p-2.5 text-xs text-slate-600 italic border border-slate-200 border-l-2 border-l-blue-600">
                <Quote className="h-3.5 w-3.5 shrink-0 mt-0.5 text-blue-600" />
                <span>&ldquo;{item.quote}&rdquo;</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default SarReportCard;
