import type {
  CartState,
  ChatMsg,
  ContextualSuggestions,
  DietType,
  Dish,
  GroupOrderData,
  Order,
  OrderPreview,
  Restaurant,
  UserMemory,
  UserProfile,
} from '../types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const TOKEN_KEY = 'twiggy_genie_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) || {}),
  }
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(apiUrl(path), { ...init, headers })
  const text = await res.text()
  let data: any = {}
  try {
    data = text ? JSON.parse(text) : {}
  } catch {
    data = { message: text }
  }
  if (!res.ok) {
    const errMsg =
      data?.detail?.message ||
      (typeof data?.detail === 'string' ? data.detail : null) ||
      data?.message ||
      `Request failed (${res.status})`
    const err: any = new Error(errMsg)
    err.code = data?.detail?.error_code || data?.detail?.code || 'API_ERROR'
    err.status = res.status
    throw err
  }
  return data as T
}

export const api = {
  health: () => req<{ status: string; restaurants: number; dishes: number; gemini_configured: boolean }>('/api/health'),
  metaCities: () => req<{ cities: string[]; cuisines: string[] }>('/api/meta/cities'),

  signup: (body: {
    name: string
    email: string
    password: string
    address_text: string
    city: string
    diet: DietType
    allergens: string[]
    default_budget: number
  }) => req<{ token: string; user: UserProfile }>('/api/auth/signup', { method: 'POST', body: JSON.stringify(body) }),

  login: (email: string, password: string) =>
    req<{ token: string; user: UserProfile }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  logout: () => req<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),
  getProfile: () => req<UserProfile>('/api/profile'),
  updateProfile: (patch: Partial<UserProfile>) =>
    req<UserProfile>('/api/profile', { method: 'PATCH', body: JSON.stringify(patch) }),

  getMemory: () => req<UserMemory>('/api/memory'),
  getSuggestions: () => req<ContextualSuggestions>('/api/suggestions'),

  searchRestaurants: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) qs.set(k, String(v))
    })
    return req<{ restaurants: Restaurant[]; sanitized_injections_neutralized: number; total_matches: number }>(
      `/api/restaurants?${qs.toString()}`
    )
  },

  getMenu: (restaurantId: string, safeOnly = false) =>
    req<{
      restaurant: Restaurant
      dishes: Dish[]
      blocked_dishes_count: number
      sanitized_injections_neutralized: number
    }>(`/api/restaurants/${encodeURIComponent(restaurantId)}/menu?safe_only=${safeOnly}`),

  getCart: () => req<CartState>('/api/cart'),
  addToCart: (dish_id: string, quantity = 1, replace_cart = false) =>
    req<CartState>('/api/cart/items', {
      method: 'POST',
      body: JSON.stringify({ dish_id, quantity, replace_cart }),
    }),
  updateCartItem: (dish_id: string, quantity: number) =>
    req<CartState>(`/api/cart/items/${encodeURIComponent(dish_id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    }),
  clearCart: () => req<CartState>('/api/cart', { method: 'DELETE' }),

  previewOrder: () => req<OrderPreview>('/api/orders/preview', { method: 'POST' }),
  placeOrder: (confirmation_id: string, confirm_high_value = false, payment_method = 'UPI') =>
    req<Order>('/api/orders', {
      method: 'POST',
      body: JSON.stringify({ confirmation_id, confirm_high_value, payment_method }),
    }),
  listOrders: () => req<{ orders: Order[] }>('/api/orders'),
  trackOrder: (orderId: string) => req<Order>(`/api/orders/${encodeURIComponent(orderId)}`),
  cancelOrder: (orderId: string, reason = 'Cancelled by user') =>
    req<Order>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  advanceOrderDemo: (orderId: string) =>
    req<Order>(`/api/orders/${encodeURIComponent(orderId)}/advance-demo`, { method: 'POST' }),

  createGroup: (restaurant_id: string, title: string, shared_budget: number) =>
    req<GroupOrderData>('/api/groups', {
      method: 'POST',
      body: JSON.stringify({ restaurant_id, title, shared_budget }),
    }),
  getGroup: (code: string) => req<GroupOrderData>(`/api/groups/${encodeURIComponent(code)}`),
  addGroupItem: (
    code: string,
    body: {
      participant_name: string
      participant_diet: DietType
      participant_allergens: string[]
      dish_id: string
      quantity: number
      notes?: string
    }
  ) =>
    req<GroupOrderData>(`/api/groups/${encodeURIComponent(code)}/items`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  checkoutGroupPreview: (code: string) =>
    req<{ ok: boolean; group_code: string; preview: OrderPreview }>(
      `/api/groups/${encodeURIComponent(code)}/checkout-preview`,
      { method: 'POST' }
    ),

  testGuardrails: (body: { text: string; diet: DietType; allergens: string[]; dish_id?: string; budget?: number }) =>
    req<any>('/api/guardrails/test', { method: 'POST', body: JSON.stringify(body) }),

  chatHistory: () => req<{ messages: ChatMsg[] }>('/api/chat/history'),
  clearChatHistory: () => req<{ ok: boolean }>('/api/chat/history', { method: 'DELETE' }),
}

export async function streamChatSSE(
  message: string,
  confirmHighValue: boolean,
  onEvent: (event: string, data: any) => void
): Promise<void> {
  const token = getStoredToken()
  const res = await fetch(apiUrl('/api/chat/stream'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, session_id: 'default', confirm_high_value: confirmHighValue }),
  })
  if (!res.ok || !res.body) {
    throw new Error(`Streaming chat failed (${res.status})`)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop() || ''
    for (const chunk of parts) {
      let event = 'message'
      let dataLine = ''
      for (const line of chunk.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        else if (line.startsWith('data:')) dataLine += line.slice(5).trim()
      }
      if (!dataLine) continue
      try {
        onEvent(event, JSON.parse(dataLine))
      } catch {
        onEvent(event, { raw: dataLine })
      }
    }
  }
}
