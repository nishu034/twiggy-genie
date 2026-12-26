import React, { useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, ChevronDown, ChevronRight, Wrench, Clock } from "lucide-react";
import type { ToolTrace } from "../types";

interface Props {
  traces: ToolTrace[];
}

export const ToolTraceList: React.FC<Props> = ({ traces }) => {
  const [expanded, setExpanded] = useState<number | null>(null);

  if (!traces.length) return null;

  return (
    <div className="mb-3 space-y-1.5">
      <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
        <Wrench className="h-3 w-3 text-brand-500" />
        <span>MCP Tool Trace ({traces.length})</span>
      </div>
      <div className="space-y-1">
        {traces.map((trace, idx) => {
          const isOpen = expanded === idx;
          const icon =
            trace.status === "completed" ? (
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
            ) : trace.status === "awaiting_confirmation" ? (
              <AlertTriangle className="h-3.5 w-3.5 text-amber-600 shrink-0" />
            ) : (
              <XCircle className="h-3.5 w-3.5 text-rose-600 shrink-0" />
            );
          const statusLabel =
            trace.status === "completed"
              ? "Completed"
              : trace.status === "awaiting_confirmation"
              ? "Awaiting confirmation"
              : "Blocked / Error";
          const borderColor =
            trace.status === "completed"
              ? "border-emerald-200 bg-emerald-50/50"
              : trace.status === "awaiting_confirmation"
              ? "border-amber-200 bg-amber-50/60"
              : "border-rose-200 bg-rose-50/60";

          return (
            <div key={`${trace.tool}-${idx}`} className={`rounded-lg border ${borderColor} text-xs transition`}>
              <button
                type="button"
                onClick={() => setExpanded(isOpen ? null : idx)}
                className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left"
              >
                {icon}
                <code className="font-semibold text-slate-800">{trace.tool}</code>
                <span className="hidden sm:inline text-slate-500">·</span>
                <span className="truncate text-slate-600 flex-1">{trace.summary || statusLabel}</span>
                <span className="flex items-center gap-1 text-[10px] text-slate-500 shrink-0">
                  <Clock className="h-2.5 w-2.5" />
                  {trace.latency_ms.toFixed(0)}ms
                </span>
                {isOpen ? (
                  <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                )}
              </button>
              {isOpen && (
                <div className="border-t border-slate-200/70 bg-white/80 px-3 py-2 font-mono text-[11px] text-slate-700 space-y-1.5 rounded-b-lg">
                  <div>
                    <span className="font-semibold text-slate-500">Status:</span> {statusLabel}
                  </div>
                  <div>
                    <span className="font-semibold text-slate-500">Arguments:</span>{" "}
                    <span className="break-all">{JSON.stringify(trace.arguments)}</span>
                  </div>
                  {trace.result_preview !== undefined && trace.result_preview !== null && (
                    <div>
                      <span className="font-semibold text-slate-500">Result:</span>{" "}
                      <span className="break-all">{JSON.stringify(trace.result_preview)}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
