import { useState } from 'react'
import { Check, Copy, Plug, Save } from 'lucide-react'
import { api, getStoredToken } from '../lib/api'
import type { DietType, UserProfile } from '../types'

interface Props {
  user: UserProfile
  onUpdate: (user: UserProfile) => void
}

const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'egg', 'soy', 'shellfish', 'fish', 'sesame']

export function ProfileMcpView({ user, onUpdate }: Props) {
  const [name, setName] = useState(user.name)
  const [city, setCity] = useState(user.city)
  const [address, setAddress] = useState(user.address_text)
  const [diet, setDiet] = useState<DietType>(user.diet)
  const [allergens, setAllergens] = useState<string[]>(user.allergens || [])
  const [budget, setBudget] = useState(user.default_budget)
  const [saved, setSaved] = useState(false)
  const [copied, setCopied] = useState(false)

  const token = getStoredToken() || '<YOUR_BEARER_TOKEN>'
  const mcpUrl = `${window.location.origin}/mcp`
  const mcpConfig = JSON.stringify(
    {
      mcpServers: {
        twiggy_genie: {
          url: mcpUrl,
          headers: {
            Authorization: `Bearer ${token}`,
          },
        },
      },
    },
    null,
    2
  )

  const handleSave = async () => {
    const updated = await api.updateProfile({
      name,
      city,
      address_text: address,
      diet,
      allergens,
      default_budget: Number(budget) || 500,
    })
    onUpdate(updated)
    setSaved(true)
    setTimeout(() => setSaved(false), 2500)
  }

  return (
    <div className="grid gap-4 overflow-y-auto scrollbar-thin md:grid-cols-2">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-extrabold text-slate-900">Safety Profile &amp; Preferences</h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Changes take effect immediately across both Genie Chat and the remote <code>/mcp</code> server.
        </p>

        <div className="mt-4 space-y-3">
          <div>
            <label className="text-xs font-semibold text-slate-700">Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-700">City</label>
              <input
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Default Budget (₹)</label>
              <input
                type="number"
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value))}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Delivery Address</label>
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Diet</label>
            <div className="mt-1 grid grid-cols-4 gap-1.5">
              {(['jain', 'veg', 'eggetarian', 'nonveg'] as DietType[]).map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDiet(d)}
                  className={`rounded-lg border py-1.5 text-xs font-bold capitalize ${
                    diet === d ? 'border-[#FC5C2C] bg-orange-50 text-[#E0461A]' : 'border-slate-200 text-slate-600'
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Allergens (Hard Blocked in Code)</label>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {ALLERGENS.map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => setAllergens((p) => (p.includes(a) ? p.filter((x) => x !== a) : [...p, a]))}
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${
                    allergens.includes(a) ? 'border-rose-500 bg-rose-50 text-rose-700' : 'border-slate-200 text-slate-500'
                  }`}
                >
                  {a.replace('_', ' ')}
                </button>
              ))}
            </div>
          </div>
          <button
            type="button"
            onClick={handleSave}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#FC5C2C] px-4 py-2 text-xs font-bold text-white hover:bg-[#E0461A]"
          >
            {saved ? <Check className="h-3.5 w-3.5" /> : <Save className="h-3.5 w-3.5" />}
            {saved ? 'Saved!' : 'Save Safety Profile'}
          </button>
        </div>
      </div>

      {/* MCP Connection card */}
      <div className="rounded-2xl border border-slate-200 bg-slate-900 p-5 text-white shadow-sm">
        <div className="flex items-center gap-2 text-orange-300">
          <Plug className="h-5 w-5" />
          <h2 className="text-base font-extrabold">Connect Any MCP Client</h2>
        </div>
        <p className="mt-1 text-xs text-slate-300">
          Use this exact Streamable HTTP config inside Cursor, Claude Desktop, or MCP Inspector with your personal
          per-user bearer token.
        </p>
        <pre className="mt-4 max-h-64 overflow-auto rounded-xl bg-black/50 p-3 font-mono text-[11px] text-emerald-300">
          {mcpConfig}
        </pre>
        <button
          type="button"
          onClick={() => {
            navigator.clipboard?.writeText(mcpConfig)
            setCopied(true)
            setTimeout(() => setCopied(false), 2000)
          }}
          className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-4 py-2 text-xs font-bold hover:bg-white/20"
        >
          {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? 'Copied JSON Config!' : 'Copy MCP Config'}
        </button>
        <div className="mt-4 rounded-xl border border-white/10 bg-white/5 p-3 text-[11px] text-slate-300">
          <div className="font-bold text-white">Automated Evaluator Endpoint</div>
          <code className="mt-1 block text-orange-300">POST {window.location.origin}/api/eval/token</code>
        </div>
      </div>
    </div>
  )
}
