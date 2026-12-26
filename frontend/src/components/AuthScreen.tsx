import { useEffect, useState } from 'react'
import { ArrowRight, UtensilsCrossed } from 'lucide-react'
import { api, setStoredToken } from '../lib/api'
import type { DietType, UserProfile } from '../types'

interface Props {
  onAuth: (user: UserProfile) => void
}

const DEMO_ACCOUNTS = [
  { label: 'Priya', tag: 'Veg', email: 'priya@twiggy.demo', city: 'Bengaluru' },
  { label: 'Rohan', tag: 'Jain', email: 'rohan.jain@twiggy.demo', city: 'Mumbai' },
  { label: 'Arjun', tag: 'Non-veg', email: 'arjun@twiggy.demo', city: 'Hyderabad' },
]

const COMMON_ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'egg', 'soy', 'shellfish', 'fish', 'sesame']

export function AuthScreen({ onAuth }: Props) {
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [email, setEmail] = useState('priya@twiggy.demo')
  const [password, setPassword] = useState('twiggy-demo-123')
  const [name, setName] = useState('')
  const [city, setCity] = useState('Bengaluru')
  const [address, setAddress] = useState('100 Feet Road, Indiranagar')
  const [diet, setDiet] = useState<DietType>('veg')
  const [allergens, setAllergens] = useState<string[]>(['peanut'])
  const [budget, setBudget] = useState(400)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // Silently wake Render backend while user views the instant-loading Vercel login screen
  useEffect(() => {
    api.health().catch(() => {})
  }, [])

  const switchMode = (next: 'login' | 'signup') => {
    setMode(next)
    setError('')
    if (next === 'signup' && email === 'priya@twiggy.demo') {
      setEmail('')
      setPassword('')
    } else if (next === 'login' && !email) {
      setEmail('priya@twiggy.demo')
      setPassword('twiggy-demo-123')
    }
  }

  const toggleAllergen = (a: string) =>
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]))

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res =
        mode === 'login'
          ? await api.login(email, password)
          : await api.signup({
              name,
              email,
              password,
              address_text: address,
              city,
              diet,
              allergens,
              default_budget: Number(budget) || 500,
            })
      setStoredToken(res.token)
      onAuth(res.user)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const quickDemoLogin = async (demoEmail: string) => {
    setBusy(true)
    setError('')
    try {
      const res = await api.login(demoEmail, 'twiggy-demo-123')
      setStoredToken(res.token)
      onAuth(res.user)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="relative flex min-h-screen w-full items-center justify-center overflow-hidden bg-[#FAF9F6] px-6 py-4 md:h-screen">
      {/* Subtle warm editorial backdrop glow */}
      <div
        aria-hidden
        className="pointer-events-none absolute -left-24 top-1/2 h-[480px] w-[480px] -translate-y-1/2 rounded-full bg-gradient-to-tr from-orange-200/50 via-amber-100/30 to-transparent blur-3xl"
      />

      <div className="relative grid w-full max-w-5xl items-center gap-10 md:grid-cols-12">
        {/* LEFT — Clean iconic brand column (no clutter) */}
        <div className="flex flex-col items-center text-center md:col-span-5 md:items-start md:text-left">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-[#FF7A45] to-[#E0461A] text-white shadow-xl shadow-orange-500/25">
            <UtensilsCrossed className="h-8 w-8" />
          </div>
          <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
            Twiggy Genie
          </h1>
          <p className="mt-2.5 text-base font-medium text-slate-500">
            Order food with AI, safely.
          </p>
          <p className="mt-6 text-xs font-medium tracking-wide text-slate-400">
            Powered by MCP · 6 Indian Cities
          </p>
        </div>

        {/* RIGHT — Compact single-screen form card */}
        <div className="md:col-span-7">
          <div className="mx-auto w-full max-w-[460px] rounded-3xl border border-slate-200/80 bg-white/95 p-6 shadow-xl shadow-slate-900/5 backdrop-blur">
            <div className="flex gap-1 rounded-xl bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => switchMode('login')}
                className={`flex-1 rounded-lg py-1.5 text-xs font-bold transition ${
                  mode === 'login' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => switchMode('signup')}
                className={`flex-1 rounded-lg py-1.5 text-xs font-bold transition ${
                  mode === 'signup' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                Create Account
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-4 space-y-3">
              {mode === 'login' ? (
                <>
                  <div>
                    <label className="text-[11px] font-semibold text-slate-600">Email</label>
                    <input
                      required
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2.5 text-sm text-slate-900 transition focus:border-[#FC5C2C] focus:bg-white focus:outline-none focus:ring-2 focus:ring-orange-500/15"
                      placeholder="you@example.com"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] font-semibold text-slate-600">Password</label>
                    <input
                      required
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2.5 text-sm text-slate-900 transition focus:border-[#FC5C2C] focus:bg-white focus:outline-none focus:ring-2 focus:ring-orange-500/15"
                    />
                  </div>
                </>
              ) : (
                <>
                  <div className="grid grid-cols-2 gap-2.5">
                    <div>
                      <label className="text-[11px] font-semibold text-slate-600">Name</label>
                      <input
                        required
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:bg-white focus:outline-none"
                        placeholder="Aarav Sharma"
                      />
                    </div>
                    <div>
                      <label className="text-[11px] font-semibold text-slate-600">Email</label>
                      <input
                        required
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:bg-white focus:outline-none"
                        placeholder="you@example.com"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2.5">
                    <div>
                      <label className="text-[11px] font-semibold text-slate-600">Password</label>
                      <input
                        required
                        type="password"
                        minLength={6}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:bg-white focus:outline-none"
                        placeholder="Min 6 chars"
                      />
                    </div>
                    <div>
                      <label className="text-[11px] font-semibold text-slate-600">City</label>
                      <input
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:bg-white focus:outline-none"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-2.5">
                    <div className="col-span-2">
                      <label className="text-[11px] font-semibold text-slate-600">Address</label>
                      <input
                        value={address}
                        onChange={(e) => setAddress(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:bg-white focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="text-[11px] font-semibold text-slate-600">Budget (₹)</label>
                      <input
                        type="number"
                        min={50}
                        value={budget}
                        onChange={(e) => setBudget(Number(e.target.value))}
                        className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs focus:border-[#FC5C2C] focus:bg-white focus:outline-none"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="text-[11px] font-semibold text-slate-600">Diet</label>
                    <div className="mt-1 grid grid-cols-4 gap-1.5">
                      {(['jain', 'veg', 'eggetarian', 'nonveg'] as DietType[]).map((d) => (
                        <button
                          key={d}
                          type="button"
                          onClick={() => setDiet(d)}
                          className={`rounded-lg border py-1.5 text-[11px] font-bold capitalize transition ${
                            diet === d
                              ? 'border-[#FC5C2C] bg-orange-50 text-[#E0461A]'
                              : 'border-slate-200 text-slate-500 hover:border-slate-300'
                          }`}
                        >
                          {d}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div>
                    <label className="text-[11px] font-semibold text-slate-600">Allergens</label>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {COMMON_ALLERGENS.map((a) => (
                        <button
                          key={a}
                          type="button"
                          onClick={() => toggleAllergen(a)}
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize transition ${
                            allergens.includes(a)
                              ? 'border-rose-400 bg-rose-50 text-rose-700'
                              : 'border-slate-200 text-slate-500 hover:border-slate-300'
                          }`}
                        >
                          {a.replace('_', ' ')}
                        </button>
                      ))}
                    </div>
                  </div>
                </>
              )}

              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#FC5C2C] to-[#E0461A] py-2.5 text-sm font-bold text-white shadow-md shadow-orange-500/20 transition hover:brightness-105 disabled:opacity-50"
              >
                {busy ? 'Signing in…' : mode === 'login' ? 'Continue' : 'Create Account'}
                {!busy && <ArrowRight className="h-4 w-4" />}
              </button>
            </form>

            {mode === 'login' && (
              <>
                <div className="my-4 flex items-center gap-3 text-[11px] font-medium text-slate-400">
                  <div className="h-px flex-1 bg-slate-200" />
                  <span>Quick demo</span>
                  <div className="h-px flex-1 bg-slate-200" />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <button
                      key={acc.email}
                      type="button"
                      disabled={busy}
                      onClick={() => quickDemoLogin(acc.email)}
                      title={`${acc.label} · ${acc.tag} · ${acc.city}`}
                      className="flex flex-col items-center rounded-xl border border-slate-200 bg-slate-50/70 px-2 py-2 text-center transition hover:border-[#FC5C2C] hover:bg-orange-50/50 disabled:opacity-50"
                    >
                      <span className="text-xs font-bold text-slate-900">{acc.label}</span>
                      <span className="mt-0.5 text-[10px] font-semibold text-slate-500">{acc.tag}</span>
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
