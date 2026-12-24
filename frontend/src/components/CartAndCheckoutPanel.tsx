import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Minus,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Trash2,
} from 'lucide-react'
import { api } from '../lib/api'
import type { CartState, Order, OrderPreview } from '../types'
import { OrderTracker } from './OrderTracker'

interface Props {
  cart: CartState | null
  preview: OrderPreview | null
  activeOrder: Order | null
  onCartChange: (cart: CartState) => void
  onPreviewChange: (preview: OrderPreview | null) => void
  onOrderPlaced: (order: Order) => void
}

export function CartAndCheckoutPanel({
  cart,
  preview,
  activeOrder,
  onCartChange,
  onPreviewChange,
  onOrderPlaced,
}: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [highValAck, setHighValAck] = useState(false)

  const handleQty = async (dishId: string, nextQty: number) => {
    setBusy(true)
    setError('')
    try {
      const updated = await api.updateCartItem(dishId, nextQty)
      onCartChange(updated)
      onPreviewChange(null) // Cart mutation invalidates previous confirmation_id
      setHighValAck(false)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const handleClear = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await api.clearCart()
      onCartChange(updated)
      onPreviewChange(null)
      setHighValAck(false)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const handlePreview = async () => {
    setBusy(true)
    setError('')
    setHighValAck(false)
    try {
      const p = await api.previewOrder()
      onPreviewChange(p)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const handlePlaceOrder = async () => {
    if (!preview) return
    if (preview.requires_high_value_confirm && !highValAck) {
      setHighValAck(true)
      return
    }
    setBusy(true)
    setError('')
    try {
      const order = await api.placeOrder(preview.confirmation_id, highValAck, 'UPI')
      onOrderPlaced(order)
      onPreviewChange(null)
      setHighValAck(false)
      const freshCart = await api.getCart()
      onCartChange(freshCart)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex h-full flex-col gap-3 overflow-y-auto scrollbar-thin">
      {/* Live Cart Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-orange-50 text-[#FC5C2C]">
              <ShoppingBag className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900">Live Cart</h3>
              <p className="text-[11px] text-slate-500">
                {cart?.restaurant_name || 'Add dishes via Genie or Browse'}
              </p>
            </div>
          </div>
          {cart && cart.items.length > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={handleClear}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
              title="Clear cart"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>

        {!cart || cart.items.length === 0 ? (
          <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50 px-3 py-6 text-center text-xs text-slate-500">
            Your cart is empty. Ask Genie for something spicy or browse a menu!
          </div>
        ) : (
          <div className="mt-3 space-y-2.5">
            {cart.items.map((item) => (
              <div key={item.dish_id} className="flex items-start justify-between gap-2 border-b border-slate-100 pb-2.5">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`inline-block h-2.5 w-2.5 shrink-0 rounded-sm border ${
                        item.is_veg
                          ? 'border-emerald-600 bg-emerald-500'
                          : item.contains_egg
                            ? 'border-amber-600 bg-amber-500'
                            : 'border-rose-600 bg-rose-500'
                      }`}
                    />
                    <span className="truncate text-xs font-semibold text-slate-800">{item.name}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-500">
                    ₹{item.unit_price} · {item.spice_label}
                    {item.is_jain_friendly && ' · Jain'}
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                      className="rounded p-0.5 hover:bg-white"
                    >
                      <Minus className="h-3 w-3" />
                    </button>
                    <span className="min-w-[18px] text-center text-xs font-bold">{item.quantity}</span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                      className="rounded p-0.5 hover:bg-white"
                    >
                      <Plus className="h-3 w-3" />
                    </button>
                  </div>
                  <span className="text-xs font-bold text-slate-900">₹{item.line_total.toFixed(0)}</span>
                </div>
              </div>
            ))}

            {/* Bill Breakdown */}
            <div className="space-y-1 pt-1 text-xs">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span>₹{cart.subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>GST (5%)</span>
                <span>₹{cart.estimated_tax.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Delivery + Packaging</span>
                <span>₹{(cart.delivery_fee + cart.packaging_fee).toFixed(2)}</span>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-1.5 text-sm font-extrabold text-slate-900">
                <span>Grand Total</span>
                <span>₹{cart.estimated_grand_total.toFixed(2)}</span>
              </div>
              {cart.eta_minutes && (
                <div className="flex items-center gap-1 pt-0.5 text-[11px] text-slate-500">
                  <Clock className="h-3 w-3" /> Est. {cart.eta_minutes} mins ({cart.distance_km} km)
                </div>
              )}
            </div>

            {cart.budget_exceeded && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-800">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  Total incl. fees exceeds your ₹{cart.user_budget.toFixed(0)} budget by ₹{cart.budget_delta.toFixed(0)}.
                </span>
              </div>
            )}

            {!preview && (
              <button
                type="button"
                disabled={busy}
                onClick={handlePreview}
                className="w-full rounded-xl bg-slate-900 px-3 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-slate-800 disabled:opacity-50"
              >
                {busy ? 'Generating Preview…' : 'Preview Order (Get Confirmation ID)'}
              </button>
            )}
          </div>
        )}
      </div>

      {/* Authoritative Confirmation Preview Card */}
      {preview && (
        <div className="rounded-2xl border-2 border-[#FC5C2C] bg-orange-50/40 p-4 shadow-sm">
          <div className="flex items-center gap-2 text-[#E0461A]">
            <ShieldCheck className="h-4 w-4" />
            <h4 className="text-xs font-extrabold uppercase tracking-wide">Confirmation Required</h4>
          </div>
          <p className="mt-1 font-mono text-[10px] text-slate-600 break-all">
            ID: {preview.confirmation_id}
          </p>
          <p className="mt-1 text-xs text-slate-700">
            <strong>{preview.restaurant_name}</strong> · Grand Total{' '}
            <strong>₹{preview.grand_total.toFixed(2)}</strong> · ETA {preview.eta_minutes} mins
          </p>

          {preview.warnings.length > 0 && (
            <div className="mt-2 space-y-1">
              {preview.warnings.map((w, i) => (
                <div
                  key={i}
                  className="flex items-start gap-1.5 rounded-lg border border-amber-300 bg-amber-50 p-2 text-[11px] font-medium text-amber-900"
                >
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          {preview.requires_high_value_confirm && (
            <div className="mt-2 rounded-lg border border-rose-300 bg-rose-50 p-2 text-[11px] text-rose-800">
              {highValAck ? (
                <span className="flex items-center gap-1 font-bold">
                  <CheckCircle2 className="h-3.5 w-3.5" /> High-value (&gt;₹2,000) acknowledged — click again to place!
                </span>
              ) : (
                <span className="font-semibold">
                  Order exceeds ₹2,000. Step 1: Acknowledge high-value total. Step 2: Place order.
                </span>
              )}
            </div>
          )}

          <button
            type="button"
            disabled={busy}
            onClick={handlePlaceOrder}
            className="mt-3 w-full rounded-xl bg-[#FC5C2C] px-3 py-2.5 text-xs font-extrabold text-white shadow hover:bg-[#E0461A] disabled:opacity-50"
          >
            {busy
              ? 'Placing Order…'
              : preview.requires_high_value_confirm && !highValAck
                ? `Step 1: I Confirm Order Above ₹2,000`
                : `Confirm & Place Order (₹${preview.grand_total.toFixed(2)})`}
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* Live SSE Order Tracker */}
      {activeOrder && <OrderTracker order={activeOrder} onUpdate={onOrderPlaced} compact />}
    </div>
  )
}
