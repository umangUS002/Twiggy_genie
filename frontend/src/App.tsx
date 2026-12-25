import { useEffect, useRef, useState } from 'react'
import {
  CloudSun,
  LogOut,
  MessageSquare,
  Mic,
  MicOff,
  Package,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
  Store,
  UserCircle2,
  UtensilsCrossed,
  Volume2,
  VolumeX,
} from 'lucide-react'
import { AuthScreen } from './components/AuthScreen'
import { BrowseView } from './components/BrowseView'
import { CartAndCheckoutPanel } from './components/CartAndCheckoutPanel'
import { GroupOrderPage } from './components/GroupOrderPage'
import { GuardrailLab } from './components/GuardrailLab'
import { MarkdownText } from './components/MarkdownText'
import { OrderTracker } from './components/OrderTracker'
import { ProfileMcpView } from './components/ProfileMcpView'
import { ToolTrace } from './components/ToolTrace'
import { api, getStoredToken, setStoredToken, streamChatSSE } from './lib/api'
import { useVoice } from './lib/useVoice'
import type {
  CartState,
  ChatMsg,
  ContextualSuggestions,
  Order,
  OrderPreview,
  ToolTraceEntry,
  UserMemory,
  UserProfile,
} from './types'

type Tab = 'chat' | 'browse' | 'orders' | 'guardrails' | 'profile'

export default function App() {
  // Handle public shareable group order links: /group/:code without violating Rules of Hooks
  const groupMatch =
    typeof window !== 'undefined' ? window.location.pathname.match(/^\/group\/([A-Za-z0-9]+)$/) : null
  if (groupMatch) {
    return <GroupOrderPage code={groupMatch[1].toUpperCase()} />
  }
  return <GenieWorkspace />
}

function GenieWorkspace() {

  const [user, setUser] = useState<UserProfile | null>(null)
  const [booting, setBooting] = useState(true)
  const [tab, setTab] = useState<Tab>('chat')

  const [cart, setCart] = useState<CartState | null>(null)
  const [preview, setPreview] = useState<OrderPreview | null>(null)
  const [orders, setOrders] = useState<Order[]>([])
  const [activeOrder, setActiveOrder] = useState<Order | null>(null)
  const [suggestions, setSuggestions] = useState<ContextualSuggestions | null>(null)
  const [memory, setMemory] = useState<UserMemory | null>(null)

  const [messages, setMessages] = useState<ChatMsg[]>([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const chatEndRef = useRef<HTMLDivElement>(null)

  const voice = useVoice()

  const bootstrapUser = async (profile: UserProfile) => {
    setUser(profile)
    const [c, o, h, s, m] = await Promise.all([
      api.getCart().catch(() => null),
      api.listOrders().catch(() => ({ orders: [] })),
      api.chatHistory().catch(() => ({ messages: [] })),
      api.getSuggestions().catch(() => null),
      api.getMemory().catch(() => null),
    ])
    setCart(c)
    setOrders(o.orders || [])
    if (o.orders?.length) setActiveOrder(o.orders[0])
    setMessages(h.messages || [])
    setSuggestions(s)
    setMemory(m)
  }

  useEffect(() => {
    const token = getStoredToken()
    if (!token) {
      setBooting(false)
      return
    }
    api
      .getProfile()
      .then((u) => bootstrapUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setBooting(false))
  }, [])

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streaming])

  const sendMessage = async (textOverride?: string, confirmHighValue = false) => {
    const text = (textOverride ?? input).trim()
    if (!text || streaming) return
    setInput('')
    setTab('chat')
    setStreaming(true)

    const userMsgId = `u_${Date.now()}`
    const botMsgId = `a_${Date.now()}`
    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: 'user', content: text, tool_trace: [] },
      { id: botMsgId, role: 'assistant', content: '', tool_trace: [] },
    ])

    let fullReply = ''
    try {
      await streamChatSSE(text, confirmHighValue, (event, data) => {
        if (event === 'tool_start') {
          const entry: ToolTraceEntry = {
            id: data.id,
            tool: data.tool,
            args: data.args || {},
            pending: true,
          }
          setMessages((prev) =>
            prev.map((m) => (m.id === botMsgId ? { ...m, tool_trace: [...m.tool_trace, entry] } : m))
          )
        } else if (event === 'tool_end') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === botMsgId
                ? {
                    ...m,
                    tool_trace: m.tool_trace.map((t) => (t.id === data.id ? { ...data, pending: false } : t)),
                  }
                : m
            )
          )
        } else if (event === 'cart_updated') {
          setCart(data as CartState)
          setPreview(null)
        } else if (event === 'preview_ready') {
          const prevObj = data as OrderPreview
          setPreview(prevObj)
          setMessages((prev) =>
            prev.map((m) => (m.id === botMsgId ? { ...m, preview: prevObj } : m))
          )
        } else if (event === 'order_placed') {
          const o = data as Order
          setActiveOrder(o)
          setOrders((prev) => [o, ...prev.filter((x) => x.order_id !== o.order_id)])
          setPreview(null)
          setMessages((prev) =>
            prev.map((m) => (m.id === botMsgId ? { ...m, order: o, preview: undefined } : m))
          )
          api.getCart().then(setCart).catch(() => {})
          api.getMemory().then(setMemory).catch(() => {})
        } else if (event === 'text_delta') {
          fullReply += data.delta || ''
          setMessages((prev) =>
            prev.map((m) => (m.id === botMsgId ? { ...m, content: m.content + (data.delta || '') } : m))
          )
        } else if (event === 'error') {
          const msg = data.message || 'Something went wrong.'
          fullReply = msg
          setMessages((prev) => prev.map((m) => (m.id === botMsgId ? { ...m, content: msg } : m)))
        }
      })
      if (fullReply) voice.speak(fullReply)
    } catch (e: any) {
      setMessages((prev) =>
        prev.map((m) => (m.id === botMsgId ? { ...m, content: `Error: ${e.message}` } : m))
      )
    } finally {
      setStreaming(false)
    }
  }

  const handleLogout = async () => {
    await api.logout().catch(() => {})
    setStoredToken(null)
    setUser(null)
    setMessages([])
    setCart(null)
    setPreview(null)
    setOrders([])
    setActiveOrder(null)
  }

  const handleResetChat = async () => {
    await api.clearChatHistory().catch(() => {})
    setMessages([])
  }

  if (booting) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#FAF9F6] text-sm font-semibold text-slate-500">
        Loading Twiggy Genie…
      </div>
    )
  }

  if (!user) {
    return <AuthScreen onAuth={bootstrapUser} />
  }

  const tabs: { id: Tab; label: string; icon: any }[] = [
    { id: 'chat', label: 'Genie Chat', icon: MessageSquare },
    { id: 'browse', label: 'Browse', icon: Store },
    { id: 'orders', label: `Orders${orders.length ? ` (${orders.length})` : ''}`, icon: Package },
    { id: 'guardrails', label: 'Guardrail Lab', icon: ShieldCheck },
    { id: 'profile', label: 'Profile & MCP', icon: UserCircle2 },
  ]

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#FAF9F6]">
      {/* Header */}
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2.5 shadow-sm">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#FC5C2C] text-white shadow">
            <UtensilsCrossed className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-extrabold leading-tight text-slate-900">Twiggy Genie</div>
            <div className="text-[10px] font-medium text-slate-500">
              MCP Food Agent · {user.city}
            </div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="flex items-center gap-1 rounded-xl bg-slate-100 p-1">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                tab === id ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">{label}</span>
            </button>
          ))}
        </nav>

        {/* Active Safety Profile Pill + Logout */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setTab('profile')}
            className="hidden items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[11px] font-bold text-emerald-800 lg:inline-flex"
            title="Edit safety profile"
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            <span className="uppercase">{user.diet}</span>
            <span>·</span>
            <span>{user.allergens.length ? `No ${user.allergens.join(', ')}` : 'No Allergens'}</span>
            <span>·</span>
            <span>₹{user.default_budget}</span>
          </button>
          <button
            type="button"
            onClick={handleLogout}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="grid flex-1 gap-3 overflow-hidden p-3 lg:grid-cols-12">
        <div className="flex flex-col overflow-hidden lg:col-span-8 xl:col-span-9">
          {tab === 'chat' && (
            <div className="flex h-full flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
              {/* Contextual Time & Weather Banner (Bonus) */}
              {suggestions && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-gradient-to-r from-orange-50 to-amber-50/50 px-4 py-2 text-xs">
                  <div className="flex items-center gap-2 text-slate-700">
                    <CloudSun className="h-4 w-4 text-[#FC5C2C]" />
                    <span className="font-semibold">{suggestions.local_time_ist}</span>
                    <span>·</span>
                    <span>{suggestions.weather.note}</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleResetChat}
                    className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-slate-500 hover:bg-white/70 hover:text-slate-800"
                  >
                    <RotateCcw className="h-3 w-3" /> New Chat
                  </button>
                </div>
              )}

              {/* Messages */}
              <div className="flex-1 space-y-4 overflow-y-auto p-4 scrollbar-thin">
                {messages.length === 0 && (
                  <div className="mx-auto max-w-xl py-8 text-center">
                    <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-orange-100 text-[#FC5C2C]">
                      <Sparkles className="h-6 w-6" />
                    </div>
                    <h2 className="mt-3 text-lg font-extrabold text-slate-900">
                      Hi {user.name.split(' ')[0]}! What are we eating?
                    </h2>
                    <p className="mt-1 text-xs text-slate-500">
                      Order in English, <strong>Hinglish</strong>, or <strong>voice</strong>. Every allergen, diet,
                      budget, and confirmation check is enforced deterministically on <code>/mcp</code>.
                    </p>

                    {memory?.usual_suggestion && (
                      <button
                        type="button"
                        onClick={() => sendMessage(memory.usual_suggestion!)}
                        className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-orange-200 bg-orange-50 px-4 py-2 text-xs font-bold text-[#E0461A] hover:bg-orange-100"
                      >
                        <Sparkles className="h-3.5 w-3.5" /> {memory.usual_suggestion}
                      </button>
                    )}

                    <div className="mt-5 grid gap-2 sm:grid-cols-2">
                      {(suggestions?.suggested_prompts || [
                        'Order something spicy under ₹300 that arrives in 30 minutes',
                        'Kuch teekha veg bhejo, budget ₹350, fast delivery',
                        'Show me top-rated spots open right now',
                        'What is my usual order?',
                      ]).map((p) => (
                        <button
                          key={p}
                          type="button"
                          onClick={() => sendMessage(p)}
                          className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-left text-xs font-semibold text-slate-700 hover:border-[#FC5C2C] hover:bg-orange-50/40"
                        >
                          &ldquo;{p}&rdquo;
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {messages.map((m) => (
                  <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                        m.role === 'user'
                          ? 'bg-slate-900 text-white'
                          : 'border border-slate-200 bg-white text-slate-800 shadow-sm'
                      }`}
                    >
                      {m.role === 'assistant' ? (
                        m.content ? (
                          <MarkdownText text={m.content} />
                        ) : streaming ? (
                          <span className="text-slate-400">Thinking…</span>
                        ) : null
                      ) : (
                        <div className="whitespace-pre-wrap">{m.content}</div>
                      )}
                      {m.role === 'assistant' && m.preview && (
                        <div className="mt-3 rounded-xl border border-orange-200 bg-orange-50/60 p-3 text-xs lg:hidden">
                          <div className="font-bold text-[#E0461A]">
                            Preview Ready · ₹{m.preview.grand_total.toFixed(2)} ({m.preview.eta_minutes}m)
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-slate-500 break-all">
                            {m.preview.confirmation_id}
                          </div>
                          <button
                            type="button"
                            onClick={() =>
                              sendMessage(
                                m.preview!.requires_high_value_confirm
                                  ? 'Yes, I explicitly confirm this high-value order above ₹2,000. Place it.'
                                  : 'Yes, confirm and place the order.',
                                m.preview!.requires_high_value_confirm
                              )
                            }
                            className="mt-2 rounded-lg bg-[#FC5C2C] px-3 py-1.5 text-[11px] font-bold text-white"
                          >
                            Confirm &amp; Place Order
                          </button>
                        </div>
                      )}
                      {m.role === 'assistant' && m.order && (
                        <div className="mt-3">
                          <OrderTracker
                            order={m.order}
                            compact
                            onUpdate={(updated) => {
                              setMessages((prev) =>
                                prev.map((x) => (x.id === m.id ? { ...x, order: updated } : x))
                              )
                              setOrders((prev) =>
                                prev.map((x) => (x.order_id === updated.order_id ? updated : x))
                              )
                              if (activeOrder?.order_id === updated.order_id) setActiveOrder(updated)
                            }}
                          />
                        </div>
                      )}
                      {m.role === 'assistant' && <ToolTrace trace={m.tool_trace} />}
                    </div>
                  </div>
                ))}
                <div ref={chatEndRef} />
              </div>

              {/* Input + Voice Bar */}
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  sendMessage()
                }}
                className="flex shrink-0 items-center gap-2 border-t border-slate-200 bg-slate-50 p-3"
              >
                {voice.sttSupported && (
                  <button
                    type="button"
                    onClick={() =>
                      voice.listening ? voice.stopListening() : voice.startListening((t) => setInput(t))
                    }
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition ${
                      voice.listening
                        ? 'animate-pulse border-rose-500 bg-rose-500 text-white'
                        : 'border-slate-200 bg-white text-slate-600 hover:border-[#FC5C2C] hover:text-[#FC5C2C]'
                    }`}
                    title={voice.listening ? 'Stop listening' : 'Voice input (English/Hinglish)'}
                  >
                    {voice.listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  </button>
                )}

                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={streaming}
                  placeholder="Try: 'spicy veg under ₹300 in 30m' or 'kuch teekha bhejo, make it two'…"
                  className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm focus:border-[#FC5C2C] focus:outline-none disabled:opacity-60"
                />

                {voice.ttsSupported && (
                  <button
                    type="button"
                    onClick={() => voice.setTtsEnabled(!voice.ttsEnabled)}
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${
                      voice.ttsEnabled
                        ? 'border-[#FC5C2C] bg-orange-50 text-[#FC5C2C]'
                        : 'border-slate-200 bg-white text-slate-500'
                    }`}
                    title={voice.ttsEnabled ? 'Voice replies ON' : 'Voice replies OFF'}
                  >
                    {voice.ttsEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
                  </button>
                )}

                <button
                  type="submit"
                  disabled={streaming || !input.trim()}
                  className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl bg-[#FC5C2C] px-4 text-xs font-extrabold text-white shadow hover:bg-[#E0461A] disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" /> Send
                </button>
              </form>
            </div>
          )}

          {tab === 'browse' && <BrowseView user={user} onCartUpdate={(c) => { setCart(c); setPreview(null) }} />}

          {tab === 'orders' && (
            <div className="space-y-4 overflow-y-auto scrollbar-thin">
              {memory && memory.frequent_dishes.length > 0 && (
                <div className="rounded-2xl border border-orange-200 bg-orange-50/60 p-4">
                  <div className="text-xs font-extrabold uppercase tracking-wide text-[#E0461A]">
                    Preference Memory (Your Usuals)
                  </div>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {memory.frequent_dishes.slice(0, 4).map((fd) => (
                      <button
                        key={fd.dish_id}
                        type="button"
                        onClick={() => sendMessage(`Order my usual ${fd.name} from ${fd.restaurant_name}`)}
                        className="rounded-xl border border-orange-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-800 hover:border-[#FC5C2C]"
                      >
                        {fd.name} ({fd.times_ordered}×)
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {orders.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
                  No orders yet. Place your first order via Genie Chat or Browse!
                </div>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  {orders.map((o) => (
                    <OrderTracker
                      key={o.order_id}
                      order={o}
                      onUpdate={(updated) => {
                        setOrders((prev) => prev.map((x) => (x.order_id === updated.order_id ? updated : x)))
                        if (activeOrder?.order_id === updated.order_id) setActiveOrder(updated)
                      }}
                    />
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === 'guardrails' && <GuardrailLab user={user} />}

          {tab === 'profile' && (
            <ProfileMcpView
              user={user}
              onUpdate={(u) => {
                setUser(u)
                api.getCart().then(setCart).catch(() => {})
                api.getSuggestions().then(setSuggestions).catch(() => {})
              }}
            />
          )}
        </div>

        {/* Right Sticky Panel: Live Cart + Confirmation Preview + SSE Order Tracker */}
        <aside className="hidden overflow-hidden lg:col-span-4 lg:block xl:col-span-3">
          <CartAndCheckoutPanel
            cart={cart}
            preview={preview}
            activeOrder={activeOrder}
            onCartChange={setCart}
            onPreviewChange={setPreview}
            onOrderPlaced={(o) => {
              setActiveOrder(o)
              setOrders((prev) => [o, ...prev.filter((x) => x.order_id !== o.order_id)])
              api.getMemory().then(setMemory).catch(() => {})
            }}
          />
        </aside>
      </main>
    </div>
  )
}
