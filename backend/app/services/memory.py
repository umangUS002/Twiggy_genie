"""G2 Preference memory derived from past orders ('Your usual from Meghana's?')."""
from __future__ import annotations

import secrets
from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dish, Order, OrderStatus, UserPreference
from app.security import utcnow


def recompute_user_preferences(db: Session, user_id: str) -> UserPreference:
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.user_id == user_id, Order.status != OrderStatus.CANCELLED.value)
            .order_by(Order.placed_at.desc())
            .limit(50)
        ).all()
    )
    rest_counts: Counter[tuple[str, str]] = Counter()
    dish_counts: Counter[tuple[str, str, str, str]] = Counter()
    dish_ids: set[str] = set()
    for o in orders:
        for item in o.items_json or []:
            did = str(item.get("dish_id", ""))
            if did:
                dish_ids.add(did)

    # Single batched lookup instead of N+1 db.get(Dish, ...) over remote Neon
    spice_by_dish: dict[str, int] = {}
    if dish_ids:
        for did, slvl in db.execute(select(Dish.id, Dish.spice_level).where(Dish.id.in_(dish_ids))).all():
            spice_by_dish[str(did)] = int(slvl)

    spice_sum = 0
    spice_n = 0
    for o in orders:
        if o.restaurant_id:
            rest_counts[(o.restaurant_id, o.restaurant_name)] += 1
        for item in o.items_json or []:
            did = str(item.get("dish_id", ""))
            dname = str(item.get("name", ""))
            qty = int(item.get("quantity", 1))
            if did and dname:
                dish_counts[(did, dname, o.restaurant_id or "", o.restaurant_name)] += qty
                if did in spice_by_dish:
                    spice_sum += spice_by_dish[did] * qty
                    spice_n += qty

    fav_rests = [
        {"restaurant_id": rid, "name": rname, "orders": count}
        for (rid, rname), count in rest_counts.most_common(5)
    ]
    freq_dishes = [
        {"dish_id": did, "name": dname, "restaurant_id": rid, "restaurant_name": rname, "times_ordered": count}
        for (did, dname, rid, rname), count in dish_counts.most_common(8)
    ]
    typical_spice = round(spice_sum / spice_n) if spice_n else None

    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    if not pref:
        pref = UserPreference(id=f"pref_{secrets.token_hex(8)}", user_id=user_id)
        db.add(pref)

    pref.favorite_restaurants = fav_rests
    pref.frequent_dishes = freq_dishes
    pref.typical_spice_level = typical_spice
    pref.order_count = len(orders)
    pref.last_recomputed_at = utcnow()
    db.flush()
    return pref


def get_user_preferences_summary(db: Session, user_id: str) -> dict[str, Any]:
    """Pure read-only summary (recompute runs on place_order so reads never take write locks)."""
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    if not pref:
        return {
            "order_count": 0,
            "favorite_restaurants": [],
            "frequent_dishes": [],
            "typical_spice_level": None,
            "usual_suggestion": None,
        }

    usual_prompt = None
    if pref.frequent_dishes:
        top = pref.frequent_dishes[0]
        usual_prompt = f"Want your usual {top['name']} from {top['restaurant_name']}?"

    return {
        "order_count": pref.order_count,
        "favorite_restaurants": list(pref.favorite_restaurants or []),
        "frequent_dishes": list(pref.frequent_dishes or []),
        "typical_spice_level": pref.typical_spice_level,
        "usual_suggestion": usual_prompt,
    }
