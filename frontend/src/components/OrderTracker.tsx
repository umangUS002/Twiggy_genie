import { useEffect, useState } from 'react'
import { CheckCircle2, Clock, FastForward, MapPin, XCircle } from 'lucide-react'
import { api, apiUrl, getStoredToken } from '../lib/api'
import type { Order } from '../types'

interface Props {
  order: Order
  onUpdate: (order: Order) => void
  compact?: boolean
}

export function OrderTracker({ order: initialOrder, onUpdate, compact = false }: Props) {
  const [order, setOrder] = useState<Order>(initialOrder)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setOrder(initialOrder)
  }, [initialOrder])

  // G3: Live SSE order tracking stream
  useEffect(() => {
    if (order.status === 'DELIVERED' || order.status === 'CANCELLED') return
    const token = getStoredToken()
    if (!token) return
    const url = apiUrl(`/api/orders/${encodeURIComponent(order.order_id)}/stream?token=${encodeURIComponent(token)}`)
    const es = new EventSource(url)
    es.addEventListener('status', (ev) => {
      try {
        const updated = JSON.parse((ev as MessageEvent).data) as Order
        setOrder(updated)
        onUpdate(updated)
      } catch {
        // noop
      }
    })
    es.addEventListener('error', () => {
      es.close()
    })
    return () => es.close()
  }, [order.order_id, order.status])

  const handleCancel = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await api.cancelOrder(order.order_id)
      setOrder(updated)
      onUpdate(updated)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const handleAdvance = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await api.advanceOrderDemo(order.order_id)
      setOrder(updated)
      onUpdate(updated)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const isCancelled = order.status === 'CANCELLED'

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs font-semibold text-slate-500">{order.order_id}</span>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                isCancelled
                  ? 'bg-rose-100 text-rose-700'
                  : order.status === 'DELIVERED'
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-orange-100 text-[#E0461A]'
              }`}
            >
              {order.status.replace(/_/g, ' ')}
            </span>
          </div>
          <h4 className="mt-0.5 text-sm font-bold text-slate-900">{order.restaurant_name}</h4>
        </div>
        <div className="text-right">
          <div className="text-sm font-bold text-slate-900">₹{order.grand_total.toFixed(0)}</div>
          <div className="flex items-center justify-end gap-1 text-[11px] text-slate-500">
            <Clock className="h-3 w-3" /> {order.eta_minutes}m
          </div>
        </div>
      </div>

      {!isCancelled && (
        <div className="mt-3 space-y-1.5">
          {order.timeline.map((step) => (
            <div key={step.stage} className="flex items-center gap-2.5 text-xs">
              {step.completed ? (
                <CheckCircle2
                  className={`h-4 w-4 shrink-0 ${step.current ? 'text-[#FC5C2C]' : 'text-emerald-500'}`}
                />
              ) : (
                <div className="h-4 w-4 shrink-0 rounded-full border-2 border-slate-200" />
              )}
              <span
                className={
                  step.current
                    ? 'font-bold text-slate-900'
                    : step.completed
                      ? 'font-medium text-slate-600'
                      : 'text-slate-400'
                }
              >
                {step.label}
              </span>
              {step.current && step.stage !== 'DELIVERED' && (
                <span className="ml-auto inline-flex items-center gap-1 rounded-full bg-orange-50 px-1.5 py-0.5 text-[10px] font-semibold text-[#FC5C2C]">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#FC5C2C]" /> Live SSE
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {isCancelled && (
        <div className="mt-2 flex items-center gap-1.5 rounded-lg bg-rose-50 px-2.5 py-1.5 text-xs text-rose-700">
          <XCircle className="h-3.5 w-3.5 shrink-0" />
          Cancelled: {order.cancel_reason || 'By user'}
        </div>
      )}

      {!compact && (
        <div className="mt-3 flex items-center gap-1.5 border-t border-slate-100 pt-2 text-[11px] text-slate-500">
          <MapPin className="h-3 w-3 shrink-0" />
          <span className="truncate">
            {order.address_text}, {order.city}
          </span>
        </div>
      )}

      {error && <p className="mt-2 text-xs text-rose-600">{error}</p>}

      {!isCancelled && order.status !== 'DELIVERED' && (
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={handleAdvance}
            className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            <FastForward className="h-3 w-3" /> Next Stage (Demo)
          </button>
          {order.can_cancel && (
            <button
              type="button"
              disabled={busy}
              onClick={handleCancel}
              className="rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-[11px] font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
            >
              Cancel
            </button>
          )}
        </div>
      )}
    </div>
  )
}
