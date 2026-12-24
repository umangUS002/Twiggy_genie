import { useState } from 'react'
import { Flame, Lock, ShieldCheck, Sparkles, UtensilsCrossed } from 'lucide-react'
import { api, setStoredToken } from '../lib/api'
import type { DietType, UserProfile } from '../types'

interface Props {
  onAuth: (user: UserProfile) => void
}

const DEMO_ACCOUNTS = [
  { label: 'Priya · Veg · No Peanut · ₹350', email: 'priya@twiggy.demo', city: 'Bengaluru' },
  { label: 'Rohan · Jain · No Nut/Dairy · ₹450', email: 'rohan.jain@twiggy.demo', city: 'Mumbai' },
  { label: 'Arjun · Non-veg · No Shellfish · ₹600', email: 'arjun@twiggy.demo', city: 'Hyderabad' },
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

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#FAF9F6] px-4 py-8">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl md:grid-cols-2">
        {/* Left Hero */}
        <div className="relative flex flex-col justify-between bg-slate-900 p-8 text-white">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-orange-300">
              <Sparkles className="h-3.5 w-3.5" /> Remote Streamable HTTP MCP · /mcp
            </div>
            <div className="mt-6 flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FC5C2C] text-white shadow-lg">
                <UtensilsCrossed className="h-6 w-6" />
              </div>
              <div>
                <h1 className="text-3xl font-extrabold tracking-tight">Twiggy Genie</h1>
                <p className="text-xs text-slate-300">Order food from any AI assistant, safely.</p>
              </div>
            </div>
            <p className="mt-6 text-sm leading-relaxed text-slate-300">
              Say <em>&ldquo;order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I&rsquo;m vegetarian&rdquo;</em>{' '}
              — in English, Hinglish, or voice. Every safety rule runs deterministically in server code, not just the prompt.
            </p>
            <div className="mt-6 space-y-2.5 text-xs text-slate-200">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
                <span>Code-enforced allergen firewall &amp; Jain/veg/eggetarian hierarchy</span>
              </div>
              <div className="flex items-center gap-2.5">
                <Lock className="h-4 w-4 text-orange-400" />
                <span>Single-use cart-hashed confirmation IDs + &gt;₹2,000 double confirm</span>
              </div>
              <div className="flex items-center gap-2.5">
                <Flame className="h-4 w-4 text-amber-400" />
                <span>3-layer prompt-injection sanitizer + live Guardrail Lab</span>
              </div>
            </div>
          </div>
          <div className="mt-8 rounded-2xl border border-white/10 bg-white/5 p-3.5">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              One-click Reviewer Demo Accounts
            </div>
            <div className="mt-2 space-y-1.5">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setMode('login')
                    setEmail(acc.email)
                    setPassword('twiggy-demo-123')
                  }}
                  className="flex w-full items-center justify-between rounded-lg bg-white/10 px-3 py-1.5 text-left text-xs font-medium text-white hover:bg-white/20"
                >
                  <span>{acc.label}</span>
                  <span className="text-[10px] text-orange-300">{acc.city}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Right Form */}
        <div className="p-8">
          <div className="flex gap-1 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`flex-1 rounded-lg py-2 text-xs font-bold ${
                mode === 'login' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode('signup')}
              className={`flex-1 rounded-lg py-2 text-xs font-bold ${
                mode === 'signup' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="mt-5 space-y-3.5">
            {mode === 'signup' && (
              <div>
                <label className="text-xs font-semibold text-slate-700">Full Name</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-[#FC5C2C] focus:outline-none"
                  placeholder="Aarav Sharma"
                />
              </div>
            )}

            <div>
              <label className="text-xs font-semibold text-slate-700">Email</label>
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-[#FC5C2C] focus:outline-none"
                placeholder="you@example.com"
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700">Password</label>
              <input
                required
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-[#FC5C2C] focus:outline-none"
              />
            </div>

            {mode === 'signup' && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-semibold text-slate-700">City</label>
                    <input
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-[#FC5C2C] focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-slate-700">Default Budget (₹)</label>
                    <input
                      type="number"
                      min={50}
                      value={budget}
                      onChange={(e) => setBudget(Number(e.target.value))}
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-[#FC5C2C] focus:outline-none"
                    />
                  </div>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">Delivery Address</label>
                  <input
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-[#FC5C2C] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">Dietary Preference</label>
                  <div className="mt-1 grid grid-cols-4 gap-1.5">
                    {(['jain', 'veg', 'eggetarian', 'nonveg'] as DietType[]).map((d) => (
                      <button
                        key={d}
                        type="button"
                        onClick={() => setDiet(d)}
                        className={`rounded-lg border px-2 py-1.5 text-[11px] font-bold capitalize ${
                          diet === d
                            ? 'border-[#FC5C2C] bg-orange-50 text-[#E0461A]'
                            : 'border-slate-200 text-slate-600'
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">Allergens (Hard Blocked)</label>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {COMMON_ALLERGENS.map((a) => (
                      <button
                        key={a}
                        type="button"
                        onClick={() => toggleAllergen(a)}
                        className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${
                          allergens.includes(a)
                            ? 'border-rose-500 bg-rose-50 text-rose-700'
                            : 'border-slate-200 text-slate-500'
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
              className="w-full rounded-xl bg-[#FC5C2C] py-2.5 text-sm font-bold text-white shadow hover:bg-[#E0461A] disabled:opacity-50"
            >
              {busy ? 'Please wait…' : mode === 'login' ? 'Enter Twiggy Genie' : 'Create Safe Profile & Continue'}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
