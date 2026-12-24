"""Bonus: Group orders where friends add items from a shareable /group/:code link."""
from __future__ import annotations

import secrets
import string
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.guardrails import calculate_bill, evaluate_dish_safety
from app.models import Dish, GroupOrder, GroupOrderItem, GroupOrderStatus, Restaurant, User
from app.security import ensure_aware, utcnow
from app.services.commerce import CommerceError, add_to_cart, clear_cart, preview_order


def _generate_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def create_group_order(
    db: Session,
    host: User,
    restaurant_id: str,
    title: str = "Team Lunch",
    shared_budget: float = 1500.0,
) -> dict[str, Any]:
    rest = db.get(Restaurant, restaurant_id)
    if not rest:
        raise CommerceError("RESTAURANT_NOT_FOUND", f"Restaurant '{restaurant_id}' not found.", 404)
    if not rest.is_open:
        raise CommerceError("RESTAURANT_CLOSED", f"{rest.name} is currently closed.", 409)

    code = _generate_code(6)
    while db.scalar(select(GroupOrder).where(GroupOrder.code == code)):
        code = _generate_code(6)

    group = GroupOrder(
        id=f"grp_{secrets.token_hex(8)}",
        code=code,
        host_user_id=host.id,
        restaurant_id=rest.id,
        title=title.strip()[:120],
        status=GroupOrderStatus.OPEN.value,
        shared_budget=float(shared_budget),
        expires_at=utcnow() + timedelta(hours=6),
    )
    db.add(group)
    db.flush()
    return serialize_group_order(db, group)


def get_group_by_code(db: Session, code: str) -> GroupOrder:
    group = db.scalar(
        select(GroupOrder)
        .options(
            selectinload(GroupOrder.restaurant).selectinload(Restaurant.dishes),
            selectinload(GroupOrder.items).selectinload(GroupOrderItem.dish),
        )
        .where(GroupOrder.code == code.strip().upper())
    )
    if not group:
        raise CommerceError("GROUP_NOT_FOUND", f"Group order '{code}' not found.", 404)
    return group


def add_item_to_group(
    db: Session,
    code: str,
    participant_name: str,
    participant_diet: str,
    participant_allergens: list[str],
    dish_id: str,
    quantity: int = 1,
    notes: str = "",
) -> dict[str, Any]:
    group = get_group_by_code(db, code)
    if group.status != GroupOrderStatus.OPEN.value:
        raise CommerceError("GROUP_LOCKED", f"Group order is '{group.status}' and no longer accepts items.", 409)
    if ensure_aware(group.expires_at) <= utcnow():
        raise CommerceError("GROUP_EXPIRED", "This group order link has expired.", 410)
    if not group.restaurant.is_open:
        raise CommerceError("RESTAURANT_CLOSED", f"{group.restaurant.name} is currently closed.", 409)

    dish = db.get(Dish, dish_id)
    if not dish or dish.restaurant_id != group.restaurant_id:
        raise CommerceError("DISH_NOT_IN_RESTAURANT", "Dish must belong to this group order's restaurant.", 400)
    if not dish.is_available:
        raise CommerceError("DISH_UNAVAILABLE", f"{dish.name} is unavailable.", 409)

    # Guardrail check against the participant's OWN diet & allergen profile!
    safe, reasons = evaluate_dish_safety(participant_diet, participant_allergens, dish)
    if not safe:
        err_code = "ALLERGEN_CONFLICT" if any("ALLERGEN_CONFLICT" in r for r in reasons) else "DIET_VIOLATION"
        raise CommerceError(err_code, f"Blocked for {participant_name}: {' '.join(reasons)}", 422)

    item = GroupOrderItem(
        id=f"gi_{secrets.token_hex(8)}",
        group_order_id=group.id,
        participant_name=participant_name.strip()[:80],
        participant_diet=participant_diet,
        participant_allergens=list(participant_allergens or []),
        dish_id=dish.id,
        quantity=quantity,
        unit_price=float(dish.price),
        notes=(notes or "")[:200],
    )
    db.add(item)
    db.flush()
    db.refresh(group)
    return serialize_group_order(db, group)


def load_group_into_host_cart_and_preview(db: Session, host: User, code: str) -> dict[str, Any]:
    """Host converts a group order into their cart and runs preview_order for confirmation."""
    group = get_group_by_code(db, code)
    if group.host_user_id != host.id:
        raise CommerceError("FORBIDDEN", "Only the group host can checkout this group order.", 403)
    if not group.items:
        raise CommerceError("EMPTY_GROUP", "No items added to this group order yet.", 400)

    clear_cart(db, host)
    # Aggregate dish quantities cleanly
    agg: dict[str, int] = {}
    notes_map: dict[str, list[str]] = {}
    for gi in group.items:
        agg[gi.dish_id] = agg.get(gi.dish_id, 0) + int(gi.quantity)
        notes_map.setdefault(gi.dish_id, []).append(gi.participant_name)

    for did, qty in agg.items():
        add_to_cart(
            db,
            host,
            dish_id=did,
            quantity=min(25, qty),
            notes=f"For: {', '.join(notes_map[did])}"[:240],
            replace_cart=True,
        )

    preview = preview_order(db, host)
    group.status = GroupOrderStatus.LOCKED.value
    db.flush()
    return {"ok": True, "group_code": group.code, "preview": preview}


def serialize_group_order(db: Session, group: GroupOrder) -> dict[str, Any]:
    settings = get_settings()
    rest = group.restaurant
    items_out = []
    line_totals = []
    per_person: dict[str, float] = {}

    for gi in group.items:
        lt = round(float(gi.unit_price) * int(gi.quantity), 2)
        line_totals.append(lt)
        per_person[gi.participant_name] = round(per_person.get(gi.participant_name, 0.0) + lt, 2)
        items_out.append(
            {
                "id": gi.id,
                "participant_name": gi.participant_name,
                "participant_diet": gi.participant_diet,
                "participant_allergens": list(gi.participant_allergens or []),
                "dish_id": gi.dish_id,
                "dish_name": gi.dish.name if gi.dish else gi.dish_id,
                "quantity": int(gi.quantity),
                "unit_price": round(float(gi.unit_price), 2),
                "line_total": lt,
                "notes": gi.notes or "",
            }
        )

    bill = calculate_bill(
        line_totals=line_totals,
        delivery_fee=float(rest.delivery_fee) if line_totals else 0.0,
        packaging_fee=float(rest.packaging_fee) if line_totals else 0.0,
        gst_rate=settings.default_gst_rate,
        user_budget=float(group.shared_budget),
        high_value_threshold_inr=settings.high_value_threshold_inr,
    )

    return {
        "ok": True,
        "group_id": group.id,
        "code": group.code,
        "share_path": f"/group/{group.code}",
        "title": group.title,
        "status": group.status,
        "host_user_id": group.host_user_id,
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "area": rest.area,
            "is_open": bool(rest.is_open),
            "cuisines": list(rest.cuisines or []),
        },
        "items": items_out,
        "split_by_person": per_person,
        "subtotal": bill.subtotal,
        "tax_amount": bill.tax_amount,
        "delivery_fee": bill.delivery_fee,
        "packaging_fee": bill.packaging_fee,
        "grand_total": bill.grand_total,
        "shared_budget": bill.user_budget,
        "budget_exceeded": bill.budget_exceeded,
        "requires_high_value_confirm": bill.requires_high_value_confirm,
        "expires_at": ensure_aware(group.expires_at).isoformat(),
    }
