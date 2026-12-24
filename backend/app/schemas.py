"""Typed Pydantic v2 schemas for FastAPI routes and MCP tool inputs/outputs."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


DietLiteral = Literal["veg", "jain", "eggetarian", "nonveg"]


# ---------------------------------------------------------------------------
# Auth & Profile
# ---------------------------------------------------------------------------
class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    address_text: str = Field(default="MG Road", max_length=300)
    city: str = Field(default="Bengaluru", max_length=80)
    diet: DietLiteral = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: float = Field(default=500.0, gt=0, le=50000)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Valid email address required")
        return v.strip().lower()


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    address_text: str | None = Field(default=None, min_length=1, max_length=300)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    lat: float | None = None
    lng: float | None = None
    diet: DietLiteral | None = None
    allergens: list[str] | None = None
    default_budget: float | None = Field(default=None, gt=0, le=50000)


class UserProfileOut(BaseModel):
    id: str
    name: str
    email: str
    address_text: str
    city: str
    lat: float | None = None
    lng: float | None = None
    diet: str
    allergens: list[str]
    default_budget: float
    is_eval_user: bool = False


class AuthResponse(BaseModel):
    token: str
    user: UserProfileOut


class EvalTokenRequest(BaseModel):
    diet: DietLiteral = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=1, max_length=80)
    budget: float = Field(default=500.0, gt=0, le=100000)
    address_text: str | None = None


class EvalTokenResponse(BaseModel):
    token: str


# ---------------------------------------------------------------------------
# Catalog / Restaurants / Dishes
# ---------------------------------------------------------------------------
class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    area: str
    cuisines: list[str]
    rating: float
    avg_price_for_two: float
    prep_time_min: int
    delivery_fee: float
    packaging_fee: float
    distance_km: float
    eta_minutes: int
    is_open: bool
    open_hours: str
    untrusted_description: str
    sanitization_flags_count: int = 0
    matching_safe_dishes: int | None = None


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    category: str
    untrusted_description: str
    price: float
    is_veg: bool
    is_jain_friendly: bool
    contains_egg: bool
    spice_level: int
    spice_label: str
    allergens: list[str]
    inferred_allergens: list[str]
    prep_time_min: int
    rating: float
    is_available: bool
    tags: list[str]
    is_safe_for_user: bool = True
    blocked_reasons: list[str] = Field(default_factory=list)
    sanitization_flags_count: int = 0


# ---------------------------------------------------------------------------
# Cart & Order Checkout
# ---------------------------------------------------------------------------
class CartItemOut(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: float
    line_total: float
    is_veg: bool
    is_jain_friendly: bool
    contains_egg: bool
    spice_label: str
    allergens: list[str]
    notes: str = ""


class CartOut(BaseModel):
    cart_id: str
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    restaurant_is_open: bool | None = None
    items: list[CartItemOut] = Field(default_factory=list)
    item_count: int = 0
    subtotal: float = 0.0
    estimated_tax: float = 0.0
    delivery_fee: float = 0.0
    packaging_fee: float = 0.0
    estimated_grand_total: float = 0.0
    eta_minutes: int | None = None
    distance_km: float | None = None
    user_budget: float = 500.0
    budget_exceeded: bool = False
    budget_delta: float = 0.0
    requires_high_value_confirm: bool = False


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=80)
    quantity: int = Field(default=1, ge=1, le=25)
    notes: str = Field(default="", max_length=240)
    replace_cart: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=25)


class PreviewOrderOut(BaseModel):
    confirmation_id: str
    expires_at: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemOut]
    subtotal: float
    tax_amount: float
    delivery_fee: float
    packaging_fee: float
    grand_total: float
    eta_minutes: int
    distance_km: float
    delivery_address: str
    city: str
    user_budget: float
    budget_exceeded: bool
    budget_delta: float
    requires_high_value_confirm: bool
    high_value_threshold_inr: float
    warnings: list[str] = Field(default_factory=list)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=6, max_length=80)
    confirm_high_value: bool = False
    payment_method: str = Field(default="UPI", max_length=40)


class OrderTimelineStep(BaseModel):
    stage: str
    label: str
    completed: bool
    current: bool


class OrderOut(BaseModel):
    order_id: str
    restaurant_id: str | None = None
    restaurant_name: str
    status: str
    items: list[dict[str, Any]]
    subtotal: float
    tax_amount: float
    delivery_fee: float
    packaging_fee: float
    grand_total: float
    eta_minutes: int
    distance_km: float
    address_text: str
    city: str
    payment_method: str
    placed_at: str
    cancelled_at: str | None = None
    cancel_reason: str | None = None
    can_cancel: bool = False
    timeline: list[OrderTimelineStep] = Field(default_factory=list)


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="Cancelled by user", max_length=240)


# ---------------------------------------------------------------------------
# Group Orders & Chat & Suggestions
# ---------------------------------------------------------------------------
class CreateGroupOrderRequest(BaseModel):
    restaurant_id: str
    title: str = Field(default="Twiggy Group Order", min_length=1, max_length=120)
    shared_budget: float = Field(default=1500.0, gt=0, le=50000)


class AddGroupItemRequest(BaseModel):
    participant_name: str = Field(min_length=1, max_length=80)
    participant_diet: DietLiteral = "nonveg"
    participant_allergens: list[str] = Field(default_factory=list)
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)
    notes: str = Field(default="", max_length=200)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default="default", max_length=64)
    confirm_high_value: bool = False


class GuardrailTestRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    diet: DietLiteral = "veg"
    allergens: list[str] = Field(default_factory=lambda: ["peanuts"])
    dish_id: str | None = None
    budget: float = 500.0
