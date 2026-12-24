import { useState } from 'react'
import { ChevronDown, ChevronRight, ShieldAlert, ShieldCheck, Wrench, Loader2, XCircle } from 'lucide-react'
import type { ToolTraceEntry } from '../types'

interface Props {
  trace: ToolTraceEntry[]
}

export function ToolTrace({ trace }: Props) {
  const [openIds, setOpenIds] = useState<Record<string, boolean>>({})

  if (!trace || trace.length === 0) return null

  const toggle = (id: string) => setOpenIds((prev) => ({ ...prev, [id]: !prev[id] }))

  return (
    <div className="mt-2 space-y-1.5">
      <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        <Wrench className="h-3 w-3" />
        MCP Tool Trace ({trace.length})
      </div>
      <div className="space-y-1">
        {trace.map((entry) => {
          const isOpen = !!openIds[entry.id]
          const hasBadges = entry.badges && entry.badges.length > 0
          return (
            <div
              key={entry.id}
              className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50/90 text-xs"
            >
              <button
                type="button"
                onClick={() => toggle(entry.id)}
                className="flex w-full items-center justify-between gap-2 px-2.5 py-1.5 text-left hover:bg-slate-100"
              >
                <div className="flex min-w-0 items-center gap-2">
                  {entry.pending ? (
                    <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-[#FC5C2C]" />
                  ) : entry.ok === false ? (
                    <XCircle className="h-3.5 w-3.5 shrink-0 text-rose-600" />
                  ) : (
                    <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                  )}
                  <span className="truncate font-mono font-semibold text-slate-800">{entry.tool}</span>
                  {hasBadges &&
                    entry.badges!.map((b) => (
                      <span
                        key={b}
                        className={`inline-flex shrink-0 items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                          b.startsWith('GUARDRAIL_BLOCK') || b.startsWith('HIGH_VALUE')
                            ? 'bg-rose-100 text-rose-700'
                            : b.startsWith('INJECTION')
                              ? 'bg-indigo-100 text-indigo-700'
                              : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        <ShieldAlert className="h-2.5 w-2.5" />
                        {b}
                      </span>
                    ))}
                </div>
                <div className="flex shrink-0 items-center gap-1.5 text-[10px] text-slate-500">
                  {entry.latency_ms !== undefined && <span>{entry.latency_ms}ms</span>}
                  {isOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                </div>
              </button>
              {isOpen && (
                <div className="space-y-1.5 border-t border-slate-200 bg-white p-2.5 font-mono text-[11px]">
                  <div>
                    <span className="font-sans text-[10px] font-semibold uppercase text-slate-400">Arguments</span>
                    <pre className="mt-0.5 max-h-32 overflow-auto rounded bg-slate-50 p-1.5 text-slate-700">
                      {JSON.stringify(entry.args, null, 2)}
                    </pre>
                  </div>
                  {entry.result_summary && (
                    <div>
                      <span className="font-sans text-[10px] font-semibold uppercase text-slate-400">Result</span>
                      <pre className="mt-0.5 max-h-36 overflow-auto rounded bg-slate-50 p-1.5 text-slate-700">
                        {JSON.stringify(entry.result_summary, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
