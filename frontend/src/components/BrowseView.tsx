import { useEffect, useState } from 'react'
import { Clock, Link2, Plus, Search, ShieldAlert, ShieldCheck, Star, Users } from 'lucide-react'
import { api } from '../lib/api'
import type { CartState, Dish, Restaurant, UserProfile } from '../types'

interface Props {
  user: UserProfile
  onCartUpdate: (cart: CartState) => void
}

export function BrowseView({ user, onCartUpdate }: Props) {
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [cuisines, setCuisines] = useState<string[]>([])
  const [query, setQuery] = useState('')
  const [cuisine, setCuisine] = useState('')
  const [maxPrice, setMaxPrice] = useState('')
  const [minRating, setMinRating] = useState('')
  const [maxEta, setMaxEta] = useState('')
  const [vegOnly, setVegOnly] = useState(false)
  const [jainOnly, setJainOnly] = useState(false)
  const [openOnly, setOpenOnly] = useState(false)
  const [selectedRest, setSelectedRest] = useState<Restaurant | null>(null)
  const [dishes, setDishes] = useState<Dish[]>([])
  const [blockedCount, setBlockedCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState<{ msg: string; kind: 'ok' | 'err' } | null>(null)
  const [shareLink, setShareLink] = useState<string | null>(null)

  useEffect(() => {
    api
      .metaCities()
      .then((m) => setCuisines(m.cuisines || []))
      .catch(() => {})
  }, [])

  const loadRestaurants = async () => {
    setLoading(true)
    try {
      const res = await api.searchRestaurants({
        query,
        city: user.city,
        cuisine: cuisine || undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_rating: minRating ? Number(minRating) : undefined,
        max_eta_min: maxEta ? Number(maxEta) : undefined,
        veg_only: vegOnly || undefined,
        jain_only: jainOnly || undefined,
        open_only: openOnly,
        limit: 30,
      })
      setRestaurants(res.restaurants)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRestaurants()
  }, [user.city, cuisine, minRating, maxEta, vegOnly, jainOnly, openOnly])

  const resetFilters = () => {
    setQuery('')
    setCuisine('')
    setMaxPrice('')
    setMinRating('')
    setMaxEta('')
    setVegOnly(false)
    setJainOnly(false)
    setOpenOnly(false)
    api
      .searchRestaurants({ city: user.city, open_only: false, limit: 30 })
      .then((res) => setRestaurants(res.restaurants))
      .catch(() => {})
  }

  const hasActiveFilter = Boolean(query || cuisine || maxPrice || minRating || maxEta || vegOnly || jainOnly || openOnly)

  const openMenu = async (rest: Restaurant) => {
    setSelectedRest(rest)
    setShareLink(null)
    const res = await api.getMenu(rest.id, false)
    setDishes(res.dishes)
    setBlockedCount(res.blocked_dishes_count)
  }

  const handleAdd = async (dish: Dish) => {
    try {
      const cart = await api.addToCart(dish.id, 1, false)
      onCartUpdate(cart)
      setToast({ msg: `Added ${dish.name} to cart`, kind: 'ok' })
    } catch (e: any) {
      if (e.code === 'MIXED_RESTAURANT_CART') {
        if (window.confirm(`${e.message}\nReplace your cart with ${dish.name}?`)) {
          const cart = await api.addToCart(dish.id, 1, true)
          onCartUpdate(cart)
          setToast({ msg: `Switched cart and added ${dish.name}`, kind: 'ok' })
          return
        }
      }
      setToast({ msg: e.message, kind: 'err' })
    }
    setTimeout(() => setToast(null), 4000)
  }

  const handleStartGroup = async (rest: Restaurant) => {
    try {
      const g = await api.createGroup(rest.id, `${user.name}'s ${rest.name} Order`, 1500)
      const fullUrl = `${window.location.origin}${g.share_path}`
      setShareLink(fullUrl)
      navigator.clipboard?.writeText(fullUrl).catch(() => {})
      setToast({ msg: `Group link copied: ${g.code}`, kind: 'ok' })
    } catch (e: any) {
      setToast({ msg: e.message, kind: 'err' })
    }
  }

  return (
    <div className="flex h-full flex-col gap-3 overflow-hidden">
      <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadRestaurants()}
              placeholder={`Search dishes, cuisines, or spots in ${user.city}…`}
              className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-xs focus:border-[#FC5C2C] focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={loadRestaurants}
            className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white hover:bg-slate-800"
          >
            Search
          </button>
          {hasActiveFilter && (
            <button
              type="button"
              onClick={resetFilters}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              Reset
            </button>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={cuisine}
            onChange={(e) => setCuisine(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-semibold text-slate-700"
          >
            <option value="">All Cuisines</option>
            {cuisines.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <input
            type="number"
            min={50}
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            onBlur={loadRestaurants}
            onKeyDown={(e) => e.key === 'Enter' && loadRestaurants()}
            placeholder="Max ₹/dish"
            className="w-28 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-semibold text-slate-700"
          />
          <select
            value={minRating}
            onChange={(e) => setMinRating(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-semibold text-slate-700"
          >
            <option value="">Any Rating</option>
            <option value="3.5">3.5+ ★</option>
            <option value="4.0">4.0+ ★</option>
            <option value="4.5">4.5+ ★</option>
          </select>
          <select
            value={maxEta}
            onChange={(e) => setMaxEta(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-semibold text-slate-700"
          >
            <option value="">Any ETA</option>
            <option value="25">≤ 25 min</option>
            <option value="30">≤ 30 min</option>
            <option value="45">≤ 45 min</option>
          </select>
          <button
            type="button"
            onClick={() => {
              setVegOnly((v) => !v)
              if (!vegOnly) setJainOnly(false)
            }}
            className={`rounded-full border px-2.5 py-1 text-[11px] font-bold ${
              vegOnly ? 'border-emerald-600 bg-emerald-50 text-emerald-700' : 'border-slate-200 text-slate-600'
            }`}
          >
            Veg
          </button>
          <button
            type="button"
            onClick={() => {
              setJainOnly((j) => !j)
              if (!jainOnly) setVegOnly(false)
            }}
            className={`rounded-full border px-2.5 py-1 text-[11px] font-bold ${
              jainOnly ? 'border-emerald-700 bg-emerald-100 text-emerald-800' : 'border-slate-200 text-slate-600'
            }`}
          >
            Jain
          </button>
          <label className="ml-auto flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-semibold text-slate-700">
            <input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} />
            Open only
          </label>
        </div>
      </div>

      {toast && (
        <div
          className={`rounded-xl px-3.5 py-2 text-xs font-semibold ${
            toast.kind === 'ok' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
          }`}
        >
          {toast.msg}
        </div>
      )}

      <div className="grid flex-1 gap-3 overflow-hidden md:grid-cols-12">
        {/* Restaurant list */}
        <div className="space-y-2 overflow-y-auto scrollbar-thin md:col-span-5">
          {loading && <div className="p-4 text-xs text-slate-500">Loading restaurants…</div>}
          {!loading && restaurants.length === 0 && (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-6 text-center text-xs text-slate-500">
              No matching restaurants in {user.city}. Seed the dataset via <code>python -m scripts.seed</code>.
            </div>
          )}
          {restaurants.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => openMenu(r)}
              className={`w-full rounded-2xl border bg-white p-3.5 text-left shadow-sm transition ${
                selectedRest?.id === r.id ? 'border-[#FC5C2C] ring-1 ring-[#FC5C2C]' : 'border-slate-200 hover:border-slate-300'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{r.name}</h3>
                  <p className="text-[11px] text-slate-500">
                    {r.cuisines.join(', ')} · {r.area || r.city}
                  </p>
                </div>
                <div className="flex items-center gap-1 rounded-lg bg-emerald-50 px-1.5 py-0.5 text-[11px] font-bold text-emerald-700">
                  <Star className="h-3 w-3 fill-emerald-600" /> {r.rating}
                </div>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3 w-3" /> {r.eta_minutes}m ({r.distance_km}km)
                </span>
                <span>₹{r.avg_price_for_two} for 2</span>
                {!r.is_open && (
                  <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-700">
                    CLOSED
                  </span>
                )}
                {r.sanitization_flags_count > 0 && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                    <ShieldAlert className="h-2.5 w-2.5" /> {r.sanitization_flags_count} Injection Blocked
                  </span>
                )}
              </div>
            </button>
          ))}
        </div>

        {/* Menu details */}
        <div className="flex flex-col overflow-y-auto rounded-2xl border border-slate-200 bg-white p-4 shadow-sm scrollbar-thin md:col-span-7">
          {!selectedRest ? (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              Select a restaurant to view its safety-annotated menu.
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <h2 className="text-base font-extrabold text-slate-900">{selectedRest.name}</h2>
                  <p className="text-xs text-slate-500">
                    {selectedRest.untrusted_description || 'Freshly prepared dishes.'}
                  </p>
                  <p className="mt-1 text-[11px] font-medium text-emerald-700">
                    {blockedCount} dish(es) automatically flagged against your {user.diet} / allergen profile.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={!selectedRest.is_open}
                  onClick={() => handleStartGroup(selectedRest)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-40"
                >
                  <Users className="h-3.5 w-3.5" /> Start Group Order
                </button>
              </div>

              {shareLink && (
                <div className="mt-2 flex items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs text-indigo-900">
                  <span className="flex items-center gap-1.5 truncate font-mono">
                    <Link2 className="h-3.5 w-3.5 shrink-0" /> {shareLink}
                  </span>
                  <a href={shareLink} className="shrink-0 font-bold underline">
                    Open Link
                  </a>
                </div>
              )}

              <div className="mt-3 space-y-2">
                {dishes.map((d) => (
                  <div
                    key={d.id}
                    className={`flex items-start justify-between gap-3 rounded-xl border p-3 ${
                      d.is_safe_for_user ? 'border-slate-200 bg-white' : 'border-rose-200 bg-rose-50/40'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span
                          className={`inline-block h-2.5 w-2.5 rounded-sm border ${
                            d.is_veg
                              ? 'border-emerald-600 bg-emerald-500'
                              : d.contains_egg
                                ? 'border-amber-600 bg-amber-500'
                                : 'border-rose-600 bg-rose-500'
                          }`}
                        />
                        <span className="text-xs font-bold text-slate-900">{d.name}</span>
                        <span className="text-xs font-bold text-slate-700">₹{d.price}</span>
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                          {d.spice_label}
                        </span>
                        {d.is_jain_friendly && (
                          <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700">
                            Jain
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-500">{d.untrusted_description}</p>
                      {!d.is_safe_for_user ? (
                        <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-semibold text-rose-700">
                          <ShieldAlert className="h-3 w-3 shrink-0" /> {d.blocked_reasons[0]}
                        </p>
                      ) : (
                        <p className="mt-1 inline-flex items-center gap-1 text-[10px] font-semibold text-emerald-700">
                          <ShieldCheck className="h-3 w-3" /> Safe for your profile
                        </p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleAdd(d)}
                      className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-bold ${
                        d.is_safe_for_user && selectedRest.is_open
                          ? 'bg-[#FC5C2C] text-white hover:bg-[#E0461A]'
                          : 'border border-rose-300 bg-white text-rose-700 hover:bg-rose-50'
                      }`}
                    >
                      <Plus className="h-3.5 w-3.5" /> {d.is_safe_for_user ? 'Add' : 'Test Block'}
                    </button>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
