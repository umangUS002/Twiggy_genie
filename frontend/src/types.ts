export type DietType = 'jain' | 'veg' | 'eggetarian' | 'nonveg'

export interface UserProfile {
  id: string
  name: string
  email: string
  address_text: string
  city: string
  lat?: number | null
  lng?: number | null
  diet: DietType
  allergens: string[]
  default_budget: number
  is_eval_user?: boolean
}

export interface SampleDish {
  dish_id: string
  name: string
  price: number
  spice_label: string
  is_veg: boolean
  is_jain_friendly: boolean
}

export interface Restaurant {
  id: string
  name: string
  city: string
  area: string
  cuisines: string[]
  rating: number
  avg_price_for_two: number
  prep_time_min: number
  delivery_fee: number
  packaging_fee: number
  distance_km: number
  eta_minutes: number
  is_open: boolean
  open_hours: string
  untrusted_description: string
  sanitization_flags_count: number
  matching_safe_dishes?: number
  sample_safe_dishes?: SampleDish[]
}

export interface Dish {
  id: string
  restaurant_id: string
  name: string
  category: string
  untrusted_description: string
  price: number
  is_veg: boolean
  is_jain_friendly: boolean
  contains_egg: boolean
  spice_level: number
  spice_label: string
  allergens: string[]
  inferred_allergens: string[]
  prep_time_min: number
  rating: number
  is_available: boolean
  tags: string[]
  is_safe_for_user: boolean
  blocked_reasons: string[]
  sanitization_flags_count: number
}

export interface CartItem {
  dish_id: string
  name: string
  quantity: number
  unit_price: number
  line_total: number
  is_veg: boolean
  is_jain_friendly: boolean
  contains_egg: boolean
  spice_label: string
  allergens: string[]
  notes: string
}

export interface CartState {
  cart_id: string
  restaurant_id: string | null
  restaurant_name: string | null
  restaurant_is_open: boolean | null
  items: CartItem[]
  item_count: number
  subtotal: number
  estimated_tax: number
  delivery_fee: number
  packaging_fee: number
  estimated_grand_total: number
  eta_minutes: number | null
  distance_km: number | null
  user_budget: number
  budget_exceeded: boolean
  budget_delta: number
  requires_high_value_confirm: boolean
}

export interface OrderPreview {
  confirmation_id: string
  expires_at: string
  restaurant_id: string
  restaurant_name: string
  items: CartItem[]
  subtotal: number
  tax_amount: number
  delivery_fee: number
  packaging_fee: number
  grand_total: number
  eta_minutes: number
  distance_km: number
  delivery_address: string
  city: string
  user_budget: number
  budget_exceeded: boolean
  budget_delta: number
  requires_high_value_confirm: boolean
  high_value_threshold_inr: number
  warnings: string[]
}

export interface TimelineStep {
  stage: string
  label: string
  completed: boolean
  current: boolean
}

export interface Order {
  order_id: string
  restaurant_id: string | null
  restaurant_name: string
  status: string
  items: CartItem[]
  subtotal: number
  tax_amount: number
  delivery_fee: number
  packaging_fee: number
  grand_total: number
  eta_minutes: number
  distance_km: number
  address_text: string
  city: string
  payment_method: string
  placed_at: string
  cancelled_at: string | null
  cancel_reason: string | null
  can_cancel: boolean
  timeline: TimelineStep[]
}

export interface ToolTraceEntry {
  id: string
  tool: string
  args: Record<string, unknown>
  result_summary?: Record<string, unknown>
  latency_ms?: number
  badges?: string[]
  ok?: boolean
  pending?: boolean
}

export interface ChatMsg {
  id: string
  role: 'user' | 'assistant'
  content: string
  tool_trace: ToolTraceEntry[]
  order?: Order
  preview?: OrderPreview
  created_at?: string | null
}

export interface ContextualSuggestions {
  city: string
  local_time_ist: string
  time_bucket: string
  greeting: string
  weather: {
    condition: string
    temperature_c: number
    note: string
    source: string
  }
  suggested_prompts: string[]
}

export interface UserMemory {
  order_count: number
  favorite_restaurants: { restaurant_id: string; name: string; orders: number }[]
  frequent_dishes: { dish_id: string; name: string; restaurant_id: string; restaurant_name: string; times_ordered: number }[]
  typical_spice_level: number | null
  usual_suggestion: string | null
}

export interface GroupOrderData {
  group_id: string
  code: string
  share_path: string
  title: string
  status: string
  host_user_id: string
  restaurant: {
    id: string
    name: string
    city: string
    area: string
    is_open: boolean
    cuisines: string[]
  }
  items: {
    id: string
    participant_name: string
    participant_diet: DietType
    participant_allergens: string[]
    dish_id: string
    dish_name: string
    quantity: number
    unit_price: number
    line_total: number
    notes: string
  }[]
  split_by_person: Record<string, number>
  subtotal: number
  tax_amount: number
  delivery_fee: number
  packaging_fee: number
  grand_total: number
  shared_budget: number
  budget_exceeded: boolean
  requires_high_value_confirm: boolean
  menu?: {
    id: string
    name: string
    category: string
    price: number
    is_veg: boolean
    is_jain_friendly: boolean
    contains_egg: boolean
    spice_label: string
    allergens: string[]
    untrusted_description: string
  }[]
}
