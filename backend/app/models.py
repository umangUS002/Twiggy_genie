"""Relational data model for Twiggy Genie (strict per-user isolation)."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DietType(str, Enum):
    JAIN = "jain"
    VEG = "veg"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"


class OrderStatus(str, Enum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class GroupOrderStatus(str, Enum):
    OPEN = "OPEN"
    LOCKED = "LOCKED"
    ORDERED = "ORDERED"
    CANCELLED = "CANCELLED"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Twiggy User")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    address_text: Mapped[str] = mapped_column(Text, nullable=False, default="MG Road")
    city: Mapped[str] = mapped_column(String(80), nullable=False, index=True, default="Bengaluru")
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)

    diet: Mapped[str] = mapped_column(String(20), nullable=False, default=DietType.VEG.value)
    allergens: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    default_budget: Mapped[float] = mapped_column(Float, nullable=False, default=500.0)
    is_eval_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    tokens: Mapped[list["AuthToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    cart: Mapped["Cart | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    orders: Mapped[list["Order"]] = relationship(back_populates="user")


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False, default="web-session")
    is_eval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="tokens")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(180), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    cuisines: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    # Keep raw text solely for security auditing/Guardrail Lab; NEVER pass raw to LLMs!
    description_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description_sanitized: Mapped[str] = mapped_column(Text, nullable=False, default="")
    injection_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.0, index=True)
    avg_price_for_two: Mapped[float] = mapped_column(Float, nullable=False, default=400.0)
    prep_time_min: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    delivery_fee: Mapped[float] = mapped_column(Float, nullable=False, default=35.0)
    packaging_fee: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)

    lat: Mapped[float] = mapped_column(Float, nullable=False, default=12.9716)
    lng: Mapped[float] = mapped_column(Float, nullable=False, default=77.5946)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    open_hours: Mapped[str] = mapped_column(String(80), nullable=False, default="10:00 - 23:00")
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, default="Main Course")

    description_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description_sanitized: Mapped[str] = mapped_column(Text, nullable=False, default="")
    injection_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    price: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    is_veg: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    is_jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    contains_egg: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)  # 0..4
    spice_label: Mapped[str] = mapped_column(String(32), nullable=False, default="mild")

    allergens: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    inferred_allergens: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    prep_time_min: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.2)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="dishes")

    __table_args__ = (
        Index("ix_dishes_rest_diet_price", "restaurant_id", "is_veg", "price"),
    )


class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    restaurant_id: Mapped[str | None] = mapped_column(
        ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="cart")
    restaurant: Mapped["Restaurant | None"] = relationship()
    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart", cascade="all, delete-orphan", order_by="CartItem.added_at"
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), index=True, nullable=False)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cart: Mapped["Cart"] = relationship(back_populates="items")
    dish: Mapped["Dish"] = relationship()

    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id", name="uq_cart_dish"),
    )


class OrderConfirmation(Base):
    """Server-side authoritative checkout preview bound to user, cart hash, TTL, and single use."""
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)  # e.g. cfm_<hex>
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), nullable=False)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False)
    cart_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    subtotal: Mapped[float] = mapped_column(Float, nullable=False)
    tax_amount: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_fee: Mapped[float] = mapped_column(Float, nullable=False)
    packaging_fee: Mapped[float] = mapped_column(Float, nullable=False)
    grand_total: Mapped[float] = mapped_column(Float, nullable=False)

    requires_high_value_confirm: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    budget_exceeded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    budget_delta: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    eta_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)

    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # e.g. ord_<hex>
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True)
    restaurant_name: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    confirmation_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)

    status: Mapped[str] = mapped_column(String(32), nullable=False, default=OrderStatus.PLACED.value, index=True)
    manual_stage_index: Mapped[int | None] = mapped_column(Integer, nullable=True)

    subtotal: Mapped[float] = mapped_column(Float, nullable=False)
    tax_amount: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_fee: Mapped[float] = mapped_column(Float, nullable=False)
    packaging_fee: Mapped[float] = mapped_column(Float, nullable=False)
    grand_total: Mapped[float] = mapped_column(Float, nullable=False)

    eta_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    address_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False, default="UPI")
    items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="orders")


class GroupOrder(Base):
    """Shareable group ordering cart so friends can add items via /group/:code."""
    __tablename__ = "group_orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)
    host_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Team Lunch")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default=GroupOrderStatus.OPEN.value)
    shared_budget: Mapped[float] = mapped_column(Float, nullable=False, default=1500.0)
    linked_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    restaurant: Mapped["Restaurant"] = relationship()
    items: Mapped[list["GroupOrderItem"]] = relationship(
        back_populates="group_order", cascade="all, delete-orphan", order_by="GroupOrderItem.created_at"
    )


class GroupOrderItem(Base):
    __tablename__ = "group_order_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    group_order_id: Mapped[str] = mapped_column(
        ForeignKey("group_orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    participant_name: Mapped[str] = mapped_column(String(80), nullable=False)
    participant_diet: Mapped[str] = mapped_column(String(20), nullable=False, default=DietType.NONVEG.value)
    participant_allergens: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    group_order: Mapped["GroupOrder"] = relationship(back_populates="items")
    dish: Mapped["Dish"] = relationship()


class UserPreference(Base):
    """Derived preference memory from past orders (G2)."""
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    favorite_restaurants: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    frequent_dishes: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    typical_spice_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_recomputed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False, default="default")
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tool_trace: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
