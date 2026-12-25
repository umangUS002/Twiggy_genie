import { useEffect, useState } from 'react'
import { CheckCircle2, Plus, ShieldAlert, ShoppingBag, Users, UtensilsCrossed } from 'lucide-react'
import { api, getStoredToken } from '../lib/api'
import type { DietType, GroupOrderData, OrderPreview, UserProfile } from '../types'

interface Props {
  code: string
}

const ALLERGEN_OPTIONS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'egg', 'shellfish']

export function GroupOrderPage({ code }: Props) {
  const [group, setGroup] = useState<GroupOrderData | null>(null)
  const [viewer, setViewer] = useState<UserProfile | null>(null)
  const [name, setName] = useState('')
  const [diet, setDiet] = useState<DietType>('veg')
  const [allergens, setAllergens] = useState<string[]>([])
  const [msg, setMsg] = useState<{ text: string; kind: 'ok' | 'err' } | null>(null)
  const [loading, setLoading] = useState(true)
  const [checkingOut, setCheckingOut] = useState(false)
  const [preview, setPreview] = useState<OrderPreview | null>(null)
  const [highValAck, setHighValAck] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const data = await api.getGroup(code)
      setGroup(data)
      if (getStoredToken()) {
        api
          .getProfile()
          .then((u) => {
            setViewer(u)
            if (!name) setName(u.name)
            setDiet(u.diet)
            setAllergens(u.allergens || [])
          })
          .catch(() => {})
      }
    } catch (e: any) {
      setMsg({ text: e.message, kind: 'err' })
    } finally {
      setLoading(false)
    }
  }

  const isHost = Boolean(viewer && group && viewer.id === group.host_user_id)

  const handleHostCheckoutPreview = async () => {
    if (!group) return
    setCheckingOut(true)
    setHighValAck(false)
    setMsg(null)
    try {
      const res = await api.checkoutGroupPreview(group.code)
      setPreview(res.preview)
      setGroup((prev) => (prev ? { ...prev, status: 'LOCKED' } : prev))
      setMsg({ text: `Loaded into your cart! Confirmation ID: ${res.preview.confirmation_id}`, kind: 'ok' })
    } catch (e: any) {
      setMsg({ text: e.message, kind: 'err' })
    } finally {
      setCheckingOut(false)
    }
  }

  const handleHostPlaceOrder = async () => {
    if (!preview) return
    if (preview.requires_high_value_confirm && !highValAck) {
      setHighValAck(true)
      return
    }
    setCheckingOut(true)
    setMsg(null)
    try {
      const order = await api.placeOrder(preview.confirmation_id, highValAck, 'UPI')
      setPreview(null)
      setHighValAck(false)
      setMsg({ text: `Order placed! Order ID: ${order.order_id} (Total ₹${order.grand_total.toFixed(2)})`, kind: 'ok' })
    } catch (e: any) {
      setMsg({ text: e.message, kind: 'err' })
    } finally {
      setCheckingOut(false)
    }
  }

  useEffect(() => {
    load()
  }, [code])

  const handleAdd = async (dishId: string) => {
    if (!name.trim()) {
      setMsg({ text: 'Please enter your name first so we can split the bill!', kind: 'err' })
      return
    }
    try {
      const updated = await api.addGroupItem(code, {
        participant_name: name.trim(),
        participant_diet: diet,
        participant_allergens: allergens,
        dish_id: dishId,
        quantity: 1,
      })
      setGroup((prev) => ({ ...updated, menu: prev?.menu }))
      setMsg({ text: 'Added safely to group order!', kind: 'ok' })
    } catch (e: any) {
      setMsg({ text: e.message, kind: 'err' })
    }
  }

  if (loading) return <div className="p-10 text-center text-sm text-slate-500">Loading group order…</div>
  if (!group) return <div className="p-10 text-center text-sm text-rose-600">{msg?.text || 'Group not found'}</div>

  return (
    <div className="mx-auto max-w-4xl space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-slate-900 p-5 text-white">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-orange-300">
            <Users className="h-3.5 w-3.5" /> Group Order · Code {group.code}
          </div>
          <h1 className="mt-1 text-xl font-extrabold">{group.title}</h1>
          <p className="text-xs text-slate-300">
            {group.restaurant.name} · {group.restaurant.area || group.restaurant.city}
          </p>
        </div>
        <a
          href="/"
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#FC5C2C] px-4 py-2 text-xs font-bold text-white hover:bg-[#E0461A]"
        >
          <UtensilsCrossed className="h-3.5 w-3.5" /> Back to Genie
        </a>
      </div>

      {/* Friend Profile */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid gap-3 md:grid-cols-3">
          <div>
            <label className="text-xs font-semibold text-slate-700">Your Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Kabir"
              className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:outline-none"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Your Diet (Guardrail Checked)</label>
            <select
              value={diet}
              onChange={(e) => setDiet(e.target.value as DietType)}
              className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="jain">Jain</option>
              <option value="veg">Veg</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="nonveg">Non-veg</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Your Allergens</label>
            <div className="mt-1.5 flex flex-wrap gap-1">
              {ALLERGEN_OPTIONS.map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => setAllergens((p) => (p.includes(a) ? p.filter((x) => x !== a) : [...p, a]))}
                  className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize ${
                    allergens.includes(a) ? 'border-rose-500 bg-rose-50 text-rose-700' : 'border-slate-200 text-slate-500'
                  }`}
                >
                  {a.replace('_', ' ')}
                </button>
              ))}
            </div>
          </div>
        </div>
        {msg && (
          <div
            className={`mt-3 flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold ${
              msg.kind === 'ok' ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
            }`}
          >
            {msg.kind === 'err' && <ShieldAlert className="h-3.5 w-3.5" />} {msg.text}
          </div>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-12">
        <div className="space-y-2 md:col-span-7">
          <h2 className="text-sm font-bold text-slate-900">Menu</h2>
          {(group.menu || []).map((d) => (
            <div key={d.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3">
              <div>
                <div className="text-xs font-bold text-slate-900">
                  {d.name} · ₹{d.price}
                </div>
                <div className="text-[11px] text-slate-500">
                  {d.is_jain_friendly ? 'Jain' : d.is_veg ? 'Veg' : d.contains_egg ? 'Egg' : 'Non-veg'} · {d.spice_label}
                </div>
              </div>
              <button
                type="button"
                onClick={() => handleAdd(d.id)}
                className="inline-flex items-center gap-1 rounded-lg bg-[#FC5C2C] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E0461A]"
              >
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            </div>
          ))}
        </div>

        <div className="space-y-3 md:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Group Cart ({group.items.length})</h2>
            <div className="mt-2 space-y-2">
              {group.items.map((it) => (
                <div key={it.id} className="flex justify-between text-xs">
                  <div>
                    <span className="font-bold text-slate-800">{it.participant_name}</span>: {it.dish_name}
                  </div>
                  <span className="font-semibold">₹{it.line_total}</span>
                </div>
              ))}
            </div>
            <div className="mt-3 border-t border-slate-100 pt-2 text-xs">
              <div className="font-bold text-slate-700">Split by person (pre-tax)</div>
              {Object.entries(group.split_by_person).map(([person, amt]) => (
                <div key={person} className="flex justify-between text-slate-600">
                  <span>{person}</span>
                  <span>₹{amt.toFixed(0)}</span>
                </div>
              ))}
              <div className="mt-2 flex justify-between border-t border-slate-200 pt-2 text-sm font-extrabold text-slate-900">
                <span>Grand Total</span>
                <span>₹{group.grand_total.toFixed(2)}</span>
              </div>
            </div>

            {isHost && group.items.length > 0 && !preview && (
              <button
                type="button"
                disabled={checkingOut}
                onClick={handleHostCheckoutPreview}
                className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-3 py-2.5 text-xs font-bold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <ShoppingBag className="h-3.5 w-3.5" />
                {checkingOut ? 'Preparing Checkout…' : 'Host: Checkout Preview'}
              </button>
            )}

            {preview && (
              <div className="mt-3 rounded-xl border-2 border-[#FC5C2C] bg-orange-50/50 p-3 text-xs">
                <div className="font-extrabold text-[#E0461A]">Authoritative Group Preview</div>
                <div className="mt-1 font-mono text-[10px] text-slate-600 break-all">
                  ID: {preview.confirmation_id}
                </div>
                <div className="mt-1 font-semibold text-slate-800">
                  Total: ₹{preview.grand_total.toFixed(2)} · ETA {preview.eta_minutes}m
                </div>
                {preview.requires_high_value_confirm && (
                  <div className="mt-2 rounded-lg border border-rose-200 bg-rose-50 p-2 text-[11px] font-semibold text-rose-700">
                    {highValAck ? (
                      <span className="flex items-center gap-1">
                        <CheckCircle2 className="h-3.5 w-3.5" /> High-value (&gt;₹2,000) confirmed — click again to place!
                      </span>
                    ) : (
                      'Total exceeds ₹2,000 — two-step confirmation required.'
                    )}
                  </div>
                )}
                <button
                  type="button"
                  disabled={checkingOut}
                  onClick={handleHostPlaceOrder}
                  className="mt-2 w-full rounded-xl bg-[#FC5C2C] py-2 text-xs font-extrabold text-white hover:bg-[#E0461A] disabled:opacity-50"
                >
                  {checkingOut
                    ? 'Placing…'
                    : preview.requires_high_value_confirm && !highValAck
                      ? 'Step 1: Confirm Order Above ₹2,000'
                      : `Confirm & Place Order (₹${preview.grand_total.toFixed(2)})`}
                </button>
              </div>
            )}

            {!isHost && group.items.length > 0 && (
              <p className="mt-3 text-[11px] text-slate-500">
                Sign in as the group host to load these items into checkout preview and place the order.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
