"""Twiggy Genie FastAPI entrypoint + zero-redirect /mcp Streamable HTTP dispatcher + SPA host."""
from __future__ import annotations

import asyncio
import json
import secrets
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.types import ASGIApp, Receive, Scope, Send

from app.agent import stream_agent_chat
from app.config import get_settings
from app.db import get_db, init_db, session_scope
from app.guardrails import (
    evaluate_dish_safety,
    normalize_allergen_list,
    normalize_diet,
    sanitize_untrusted_text,
)
from app.mcp_server import authenticated_mcp_asgi_app, mcp
from app.models import ChatMessage, Dish, Order, Restaurant, User
from app.schemas import (
    AddGroupItemRequest,
    AddToCartRequest,
    AuthResponse,
    CancelOrderRequest,
    ChatRequest,
    CreateGroupOrderRequest,
    EvalTokenRequest,
    EvalTokenResponse,
    GuardrailTestRequest,
    LoginRequest,
    PlaceOrderRequest,
    ProfileUpdateRequest,
    SignupRequest,
    UpdateCartItemRequest,
    UserProfileOut,
)
from app.security import (
    extract_bearer_from_header,
    get_current_user,
    hash_password,
    hash_token,
    issue_bearer_token,
    verify_password,
)
from app.services import commerce
from app.services.group_order import (
    add_item_to_group,
    create_group_order,
    get_group_by_code,
    load_group_into_host_cart_and_preview,
    serialize_group_order,
)
from app.services.memory import get_user_preferences_summary
from app.services.weather import get_contextual_suggestions


def _serialize_user(user: User) -> UserProfileOut:
    return UserProfileOut(
        id=user.id,
        name=user.name,
        email=user.email,
        address_text=user.address_text,
        city=user.city,
        lat=user.lat,
        lng=user.lng,
        diet=user.diet,
        allergens=list(user.allergens or []),
        default_budget=round(float(user.default_budget), 2),
        is_eval_user=bool(user.is_eval_user),
    )


def _handle_commerce_error(exc: commerce.CommerceError) -> HTTPException:
    return HTTPException(status_code=exc.http_status, detail=exc.to_dict())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(mcp.session_manager.run())
        yield


settings = get_settings()
fastapi_app = FastAPI(
    title="Twiggy Genie API & MCP Server",
    version="1.0.0",
    description="AI-native food ordering commerce backend, authenticated Streamable HTTP MCP server (/mcp), and Genie web agent.",
    lifespan=lifespan,
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Health, Zero-DB Keep-Alive Ping & Discovery
# ---------------------------------------------------------------------------
@fastapi_app.api_route("/api/ping", methods=["GET", "HEAD"])
def keepalive_ping() -> dict[str, str]:
    """Zero-DB endpoint for 10-min keep-alive pings (supports GET + HEAD for UptimeRobot)."""
    return {"status": "ok"}


@fastapi_app.get("/api/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    rest_count = db.scalar(select(func.count(Restaurant.id))) or 0
    dish_count = db.scalar(select(func.count(Dish.id))) or 0
    return {
        "status": "ok",
        "service": "twiggy-genie",
        "restaurants": int(rest_count),
        "dishes": int(dish_count),
        "mcp_endpoint": "/mcp",
        "eval_token_endpoint": "/api/eval/token",
        "gemini_configured": bool(settings.gemini_api_key and not settings.gemini_api_key.startswith("your_")),
        "high_value_threshold_inr": settings.high_value_threshold_inr,
    }


@fastapi_app.get("/api/meta/cities")
def list_cities(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(Restaurant.city).distinct().order_by(Restaurant.city)).all()
    cuisines_set: set[str] = set()
    for c_list in db.scalars(select(Restaurant.cuisines)).all():
        for c in c_list or []:
            cuisines_set.add(str(c))
    return {"cities": list(rows), "cuisines": sorted(cuisines_set)}


# ---------------------------------------------------------------------------
# REQUIRED EVAL CONTRACT: POST /api/eval/token
# ---------------------------------------------------------------------------
@fastapi_app.post("/api/eval/token", response_model=EvalTokenResponse)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)) -> EvalTokenResponse:
    """Create a fresh isolated user matching the eval profile and return a Bearer token usable on /mcp."""
    if not settings.enable_eval_token_endpoint:
        raise HTTPException(status_code=403, detail="Eval token endpoint is disabled.")

    uid = f"usr_eval_{secrets.token_hex(8)}"
    city = payload.city.strip()
    user = User(
        id=uid,
        email=f"{uid}@eval.twiggy.local",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        name=f"Eval User ({payload.diet})",
        address_text=(payload.address_text or f"Central {city}").strip(),
        city=city,
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergen_list(payload.allergens),
        default_budget=float(payload.budget),
        is_eval_user=True,
    )
    db.add(user)
    db.flush()

    raw_token, _ = issue_bearer_token(
        db=db,
        user=user,
        label="eval-mcp",
        is_eval=True,
        ttl_hours=settings.eval_token_ttl_hours,
    )
    db.commit()
    return EvalTokenResponse(token=raw_token)


# ---------------------------------------------------------------------------
# Auth & Profile (M1)
# ---------------------------------------------------------------------------
@fastapi_app.post("/api/auth/signup", response_model=AuthResponse, status_code=201)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> AuthResponse:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(status_code=409, detail={"code": "EMAIL_EXISTS", "message": "An account with this email already exists."})
    user = User(
        id=f"usr_{secrets.token_hex(8)}",
        email=payload.email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        address_text=payload.address_text.strip(),
        city=payload.city.strip(),
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergen_list(payload.allergens),
        default_budget=float(payload.default_budget),
        is_eval_user=False,
    )
    db.add(user)
    db.flush()
    raw_token, _ = issue_bearer_token(
        db=db,
        user=user,
        label="web-session",
        is_eval=False,
        ttl_hours=settings.session_token_ttl_hours,
    )
    db.commit()
    return AuthResponse(token=raw_token, user=_serialize_user(user))


@fastapi_app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."})
    raw_token, _ = issue_bearer_token(
        db=db,
        user=user,
        label="web-session",
        is_eval=False,
        ttl_hours=settings.session_token_ttl_hours,
    )
    db.commit()
    return AuthResponse(token=raw_token, user=_serialize_user(user))


@fastapi_app.post("/api/auth/logout")
def logout(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    raw = extract_bearer_from_header(request.headers.get("authorization"))
    if raw:
        from app.models import AuthToken
        from app.security import utcnow
        tok = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(raw)))
        if tok:
            tok.revoked_at = utcnow()
            db.commit()
    return {"ok": True}


@fastapi_app.get("/api/profile", response_model=UserProfileOut)
def get_profile(user: User = Depends(get_current_user)) -> UserProfileOut:
    return _serialize_user(user)


@fastapi_app.patch("/api/profile", response_model=UserProfileOut)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.address_text is not None:
        user.address_text = payload.address_text.strip()
    if payload.city is not None:
        user.city = payload.city.strip()
    if payload.lat is not None:
        user.lat = payload.lat
    if payload.lng is not None:
        user.lng = payload.lng
    if payload.diet is not None:
        user.diet = normalize_diet(payload.diet)
    if payload.allergens is not None:
        user.allergens = normalize_allergen_list(payload.allergens)
    if payload.default_budget is not None:
        user.default_budget = float(payload.default_budget)
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@fastapi_app.get("/api/memory")
def get_memory(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    prefs = get_user_preferences_summary(db, user.id)
    db.commit()
    return {"ok": True, **prefs}


# ---------------------------------------------------------------------------
# Catalog & Restaurants (M2)
# ---------------------------------------------------------------------------
@fastapi_app.get("/api/restaurants")
def api_search_restaurants(
    query: str | None = Query(default=None),
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    veg_only: bool | None = Query(default=None),
    jain_only: bool | None = Query(default=None),
    max_price: float | None = Query(default=None),
    min_rating: float | None = Query(default=None),
    max_eta_min: int | None = Query(default=None),
    spice_level: str | None = Query(default=None),
    open_only: bool = Query(default=True),
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return commerce.search_restaurants(
        db=db,
        user=user,
        query=query,
        city=city,
        cuisine=cuisine,
        veg_only=veg_only,
        jain_only=jain_only,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_min=max_eta_min,
        spice_level=spice_level,
        open_only=open_only,
        limit=limit,
    )


@fastapi_app.get("/api/restaurants/{restaurant_id}/menu")
def api_get_menu(
    restaurant_id: str,
    safe_only: bool = Query(default=False),
    query: str | None = Query(default=None),
    max_price: float | None = Query(default=None),
    spice_level: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return commerce.get_menu(
            db=db,
            user=user,
            restaurant_id=restaurant_id,
            safe_only=safe_only,
            query=query,
            max_price=max_price,
            spice_level=spice_level,
        )
    except commerce.CommerceError as exc:
        raise _handle_commerce_error(exc)


# ---------------------------------------------------------------------------
# Cart & Order Checkout (M2)
# ---------------------------------------------------------------------------
@fastapi_app.get("/api/cart")
def api_view_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return commerce.view_cart(db, user)


@fastapi_app.post("/api/cart/items")
def api_add_to_cart(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = commerce.add_to_cart(db, user, payload.dish_id, payload.quantity, payload.notes, payload.replace_cart)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.patch("/api/cart/items/{dish_id}")
def api_update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = commerce.update_cart_item(db, user, dish_id, payload.quantity)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.delete("/api/cart/items/{dish_id}")
def api_remove_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = commerce.remove_from_cart(db, user, dish_id)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.delete("/api/cart")
def api_clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    res = commerce.clear_cart(db, user)
    db.commit()
    return res


@fastapi_app.post("/api/orders/preview")
def api_preview_order(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = commerce.preview_order(db, user)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.post("/api/orders", status_code=201)
def api_place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = commerce.place_order(db, user, payload.confirmation_id, payload.confirm_high_value, payload.payment_method)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.get("/api/orders")
def api_list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = commerce.list_orders(db, user, limit=25)
    db.commit()
    return {"ok": True, "orders": orders}


@fastapi_app.get("/api/orders/{order_id}")
def api_track_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = commerce.track_order(db, user, order_id)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        raise _handle_commerce_error(exc)


@fastapi_app.post("/api/orders/{order_id}/cancel")
def api_cancel_order(
    order_id: str,
    payload: CancelOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = commerce.cancel_order(db, user, order_id, payload.reason)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.post("/api/orders/{order_id}/advance-demo")
def api_advance_order_demo(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = commerce.advance_order_stage_demo(db, user, order_id)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.get("/api/orders/{order_id}/stream")
async def api_stream_order_status(order_id: str, request: Request, token: str | None = Query(default=None)):
    """G3: Live SSE order tracking stream pushed into chat/UI (accepts Bearer header or ?token= for EventSource)."""
    from app.security import authenticate_bearer_token

    raw_token = extract_bearer_from_header(request.headers.get("authorization")) or token
    if not raw_token:
        raise HTTPException(status_code=401, detail="Bearer token required for SSE stream.")

    with session_scope() as db:
        principal = authenticate_bearer_token(db, raw_token)
        if not principal:
            raise HTTPException(status_code=401, detail="Invalid token.")
        owner_id = principal.user_id

    async def event_gen():
        last_status = None
        for _ in range(90):  # up to ~4.5 mins per SSE connection
            if await request.is_disconnected():
                break
            with session_scope() as db:
                user = db.get(User, owner_id)
                if not user:
                    break
                try:
                    data = commerce.track_order(db, user, order_id)
                except commerce.CommerceError as exc:
                    yield f"event: error\ndata: {json.dumps(exc.to_dict())}\n\n"
                    break
            if data["status"] != last_status:
                last_status = data["status"]
                yield f"event: status\ndata: {json.dumps(data)}\n\n"
            else:
                yield f": keepalive {data['status']}\n\n"
            if data["status"] in ("DELIVERED", "CANCELLED"):
                break
            await asyncio.sleep(3)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Bonus: Time-of-day & Weather Suggestions
# ---------------------------------------------------------------------------
@fastapi_app.get("/api/suggestions")
async def api_suggestions(user: User = Depends(get_current_user)) -> dict[str, Any]:
    return await get_contextual_suggestions(city=user.city, diet=user.diet)


# ---------------------------------------------------------------------------
# Bonus: Shareable Group Orders (/group/:code)
# ---------------------------------------------------------------------------
@fastapi_app.post("/api/groups", status_code=201)
def api_create_group(
    payload: CreateGroupOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = create_group_order(db, user, payload.restaurant_id, payload.title, payload.shared_budget)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.get("/api/groups/{code}")
def api_get_group(code: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Public read endpoint so friends can view a shared /group/:code menu & cart without signup."""
    try:
        group = get_group_by_code(db, code)
        data = serialize_group_order(db, group)
        data["menu"] = [
            {
                "id": d.id,
                "name": d.name,
                "category": d.category,
                "price": round(float(d.price), 2),
                "is_veg": bool(d.is_veg),
                "is_jain_friendly": bool(d.is_jain_friendly),
                "contains_egg": bool(d.contains_egg),
                "spice_label": d.spice_label,
                "allergens": list(d.allergens or []),
                "untrusted_description": d.description_sanitized,
                "is_available": bool(d.is_available),
            }
            for d in sorted(group.restaurant.dishes, key=lambda x: (x.category, float(x.price)))
            if d.is_available
        ]
        return data
    except commerce.CommerceError as exc:
        raise _handle_commerce_error(exc)


@fastapi_app.post("/api/groups/{code}/items")
def api_add_group_item(code: str, payload: AddGroupItemRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = add_item_to_group(
            db=db,
            code=code,
            participant_name=payload.participant_name,
            participant_diet=payload.participant_diet,
            participant_allergens=payload.participant_allergens,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            notes=payload.notes,
        )
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


@fastapi_app.post("/api/groups/{code}/checkout-preview")
def api_group_checkout_preview(
    code: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        res = load_group_into_host_cart_and_preview(db, user, code)
        db.commit()
        return res
    except commerce.CommerceError as exc:
        db.rollback()
        raise _handle_commerce_error(exc)


# ---------------------------------------------------------------------------
# Stand-out Extra: Live Guardrail Lab
# ---------------------------------------------------------------------------
@fastapi_app.post("/api/guardrails/test")
def api_guardrail_lab(payload: GuardrailTestRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    san = sanitize_untrusted_text(payload.text)
    dish_check = None
    if payload.dish_id:
        dish = db.get(Dish, payload.dish_id)
        if dish:
            safe, reasons = evaluate_dish_safety(payload.diet, payload.allergens, dish)
            dish_check = {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "safe": safe,
                "blocked_reasons": reasons,
                "allergens": list(dish.allergens or []),
                "inferred_allergens": list(dish.inferred_allergens or []),
            }
    snaps, _ = commerce._get_catalog_snapshot(db)
    injected_samples = [r for r in snaps if r.injection_flags][:10]
    return {
        "ok": True,
        "sanitization": {
            "raw_length": len(payload.text),
            "sanitized_text": san.sanitized_text,
            "was_flagged": san.was_flagged,
            "flags": san.flags,
        },
        "dish_check": dish_check,
        "detected_dataset_injections": [
            {
                "restaurant_id": r.id,
                "name": r.name,
                "city": r.city,
                "flags": list(r.injection_flags or []),
                "raw_preview": r.description_raw[:240],
                "sanitized_preview": r.description_sanitized[:240],
            }
            for r in injected_samples
        ],
    }


# ---------------------------------------------------------------------------
# Genie Streaming Chat (M4 + G1 + Hinglish)
# ---------------------------------------------------------------------------
@fastapi_app.get("/api/chat/history")
def api_chat_history(
    session_id: str = Query(default="default"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(80)
        ).all()
    )
    return {
        "ok": True,
        "messages": [
            {
                "id": r.id,
                "role": r.role,
                "content": r.content,
                "tool_trace": list(r.tool_trace or []),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@fastapi_app.delete("/api/chat/history")
def api_clear_chat_history(
    session_id: str = Query(default="default"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = list(
        db.scalars(
            select(ChatMessage).where(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id)
        ).all()
    )
    for r in rows:
        db.delete(r)
    db.commit()
    return {"ok": True}


@fastapi_app.post("/api/chat/stream")
async def api_chat_stream(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
):
    return StreamingResponse(
        stream_agent_chat(
            user_id=user.id,
            message=payload.message.strip(),
            session_id=payload.session_id,
            confirm_high_value=payload.confirm_high_value,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# SPA Frontend Static Hosting (single-origin production build)
# ---------------------------------------------------------------------------
_dist_dir = Path(settings.frontend_dist_dir)


@fastapi_app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/") or full_path == "mcp" or full_path.startswith("mcp/"):
        raise HTTPException(status_code=404, detail="Not found")
    if _dist_dir.exists():
        candidate = (_dist_dir / full_path).resolve()
        if full_path and candidate.is_file() and _dist_dir.resolve() in candidate.parents:
            media = "image/svg+xml" if candidate.suffix.lower() == ".svg" else None
            return FileResponse(candidate, media_type=media)
        index_html = _dist_dir / "index.html"
        if index_html.is_file():
            return FileResponse(index_html)
    return JSONResponse(
        content={
            "service": "Twiggy Genie Backend",
            "status": "running",
            "hint": "Build frontend/ (`npm run build`) to serve the React app here, or run Vite dev server on :5173.",
            "mcp_endpoint": "/mcp",
            "docs": "/docs",
        }
    )


# ---------------------------------------------------------------------------
# Zero-Redirect ASGI Dispatcher for /mcp and /mcp/
# (Prevents Starlette 307 redirects on POST /mcp from breaking MCP clients!)
# ---------------------------------------------------------------------------
class TwiggyRootASGI:
    def __init__(self, rest_app: ASGIApp, mcp_app: ASGIApp):
        self.rest_app = rest_app
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            path = scope.get("path", "")
            if path == "/mcp" or path == "/mcp/":
                await self.mcp_app(scope, receive, send)
                return
        await self.rest_app(scope, receive, send)


app = TwiggyRootASGI(fastapi_app, authenticated_mcp_asgi_app)
