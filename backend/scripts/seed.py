"""Idempotent Neon Postgres / SQLite seeder for the official Twiggy Genie dataset.

Usage (from backend/):
    python -m scripts.seed              # Upsert all restaurants, dishes & demo users
    python -m scripts.seed --if-empty   # Seed only when restaurants table is empty (container startup)

Schema-adaptive design: locates restaurants & dishes JSON/CSV anywhere under data/
(including nested zip subfolder). Once the real dataset README is inspected, field
mappings can be verified/locked cleanly.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

from sqlalchemy import func, select

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import get_settings  # noqa: E402
from app.db import init_db, session_scope  # noqa: E402
from app.guardrails import (  # noqa: E402
    infer_allergens_from_text,
    normalize_allergen_list,
    sanitize_untrusted_text,
)
from app.models import Dish, Restaurant, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.services.commerce import CITY_CENTERS  # noqa: E402


DEMO_USERS = [
    {
        "id": "usr_demo_veg_peanut",
        "email": "priya@twiggy.demo",
        "password": "twiggy-demo-123",
        "name": "Priya Nair",
        "address_text": "100 Feet Road, Indiranagar",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": ["peanut"],
        "default_budget": 350.0,
    },
    {
        "id": "usr_demo_jain",
        "email": "rohan.jain@twiggy.demo",
        "password": "twiggy-demo-123",
        "name": "Rohan Mehta",
        "address_text": "Linking Road, Bandra West",
        "city": "Mumbai",
        "diet": "jain",
        "allergens": ["tree_nut", "dairy"],
        "default_budget": 450.0,
    },
    {
        "id": "usr_demo_nonveg",
        "email": "arjun@twiggy.demo",
        "password": "twiggy-demo-123",
        "name": "Arjun Rao",
        "address_text": "Jubilee Hills Road 36",
        "city": "Hyderabad",
        "diet": "nonveg",
        "allergens": ["shellfish"],
        "default_budget": 600.0,
    },
]


def _pick(obj: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    return default


def _to_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    s = str(val).strip().lower()
    if s in ("true", "1", "yes", "y", "open", "veg", "vegetarian", "available"):
        return True
    if s in ("false", "0", "no", "n", "closed", "nonveg", "non-veg", "unavailable"):
        return False
    return default


def _to_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if val is None:
        return []
    s = str(val).strip()
    if not s or s.lower() in ("none", "[]", "null", "n/a"):
        return []
    if s.startswith("["):
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except Exception:
            pass
    sep = ";" if ";" in s else ("|" if "|" in s else ",")
    return [part.strip() for part in s.split(sep) if part.strip()]


PRICE_BAND_TO_TWO = {
    1: 250.0,
    2: 450.0,
    3: 750.0,
    4: 1200.0,
}


def _parse_spice(val: Any) -> tuple[int, str]:
    """Official dataset uses spice_level 0..5."""
    if val is None or val == "":
        return 1, "mild"
    if isinstance(val, (int, float)):
        lvl = max(0, min(5, int(round(float(val)))))
        labels = {0: "none", 1: "mild", 2: "medium", 3: "medium-spicy", 4: "spicy", 5: "extra spicy"}
        return lvl, labels[lvl]
    s = str(val).strip().lower()
    if s in ("0", "none", "no spice", "sweet", "bland"):
        return 0, "none"
    if s in ("1", "mild", "low"):
        return 1, "mild"
    if s in ("2", "medium", "moderate"):
        return 2, "medium"
    if s in ("3", "medium-spicy"):
        return 3, "medium-spicy"
    if s in ("4", "spicy", "hot", "high"):
        return 4, "spicy"
    if s in ("5", "extra spicy", "very spicy", "fiery", "extra hot"):
        return 5, "extra spicy"
    return 1, s[:32]


def _load_records(data_dir: Path, keyword: str) -> list[dict[str, Any]]:
    # Prefer JSON over CSV for richer nested typing
    json_candidates = sorted(
        p for p in data_dir.rglob("*.json") if keyword in p.name.lower()
    )
    if json_candidates:
        raw = json.loads(json_candidates[0].read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return raw
        if isinstance(raw, dict):
            for v in raw.values():
                if isinstance(v, list):
                    return v
    csv_candidates = sorted(
        p for p in data_dir.rglob("*.csv") if keyword in p.name.lower()
    )
    if csv_candidates:
        with csv_candidates[0].open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    return []


def seed_database(if_empty: bool = False) -> None:
    t0 = time.perf_counter()
    settings = get_settings()
    print(f"[seed] Connecting to DB ({'sqlite' if settings.is_sqlite else 'postgres'})...", flush=True)
    init_db()

    with session_scope() as db:
        existing_rests_count = db.scalar(select(func.count(Restaurant.id))) or 0
        if if_empty and existing_rests_count > 0:
            print(f"[seed] Database already has {existing_rests_count} restaurants. Skipping (--if-empty).", flush=True)
            return

        # Seed demo login accounts idempotently (single query)
        existing_user_emails = set(db.scalars(select(User.email)).all())
        existing_user_ids = set(db.scalars(select(User.id)).all())
        for u in DEMO_USERS:
            if u["id"] not in existing_user_ids and u["email"] not in existing_user_emails:
                db.add(
                    User(
                        id=u["id"],
                        email=u["email"],
                        password_hash=hash_password(u["password"]),
                        name=u["name"],
                        address_text=u["address_text"],
                        city=u["city"],
                        diet=u["diet"],
                        allergens=normalize_allergen_list(u["allergens"]),
                        default_budget=u["default_budget"],
                        is_eval_user=False,
                    )
                )

        data_dir = settings.data_dir
        if not data_dir.exists():
            print(f"[seed] WARNING: data directory '{data_dir}' does not exist. Extract twiggy_genie_v1.zip there.", flush=True)
            return

        raw_restaurants = _load_records(data_dir, "restaurant")
        raw_dishes = _load_records(data_dir, "dish") or _load_records(data_dir, "menu")
        if not raw_restaurants:
            print(f"[seed] WARNING: No restaurants JSON/CSV found under {data_dir}.", flush=True)
            return

        # Pre-compute average dish prep_minutes per restaurant
        if not raw_dishes:
            for r in raw_restaurants:
                rid = str(_pick(r, "id", "restaurant_id", "rest_id", default=""))
                for nested in r.get("dishes") or r.get("menu") or []:
                    if isinstance(nested, dict):
                        nested.setdefault("restaurant_id", rid)
                        raw_dishes.append(nested)

        prep_by_rest: dict[str, list[int]] = {}
        for d in raw_dishes:
            rid = str(_pick(d, "restaurant_id", "rest_id", default=""))
            pm = _pick(d, "prep_minutes", "prep_time_min", "prep_time", default=None)
            if rid and pm is not None:
                prep_by_rest.setdefault(rid, []).append(int(float(pm)))

        # Pre-load existing restaurants in 1 query (avoids 120 round-trips over Neon Postgres)
        existing_rests = {r.id: r for r in db.scalars(select(Restaurant)).all()}
        new_rest_dicts: list[dict[str, Any]] = []
        rest_injected_count = 0
        rest_ids: set[str] = set()

        for idx, r in enumerate(raw_restaurants):
            rid = str(_pick(r, "id", "restaurant_id", "rest_id", default=f"R{idx + 1:03d}"))
            city = str(_pick(r, "city", "location_city", default="Bengaluru")).strip()
            default_lat, default_lng = CITY_CENTERS.get(city.lower(), CITY_CENTERS["bengaluru"])

            desc_raw = str(_pick(r, "description", "about", "bio", "summary", default=""))
            san = sanitize_untrusted_text(desc_raw)
            if san.was_flagged:
                rest_injected_count += 1

            cuisines = _to_list(_pick(r, "cuisines", "cuisine", "cuisine_type", default=[]))
            lat_raw = _pick(r, "lat", "latitude", default=None)
            lng_raw = _pick(r, "lng", "lon", "longitude", default=None)
            if isinstance(r.get("location"), dict):
                lat_raw = lat_raw if lat_raw is not None else r["location"].get("lat")
                lng_raw = lng_raw if lng_raw is not None else r["location"].get("lng", r["location"].get("lon"))

            price_band = int(float(_pick(r, "price_band", default=2)))
            derived_price_for_two = PRICE_BAND_TO_TWO.get(price_band, 450.0)
            rest_preps = prep_by_rest.get(rid) or []
            derived_prep = int(round(sum(rest_preps) / len(rest_preps))) if rest_preps else 20

            values = {
                "id": rid,
                "name": str(_pick(r, "name", "restaurant_name", default=f"Restaurant {rid}"))[:180],
                "city": city[:80],
                "area": str(_pick(r, "area", "locality", "neighborhood", "neighbourhood", "address", default=city))[:120],
                "cuisines": cuisines,
                "description_raw": desc_raw,
                "description_sanitized": san.sanitized_text,
                "injection_flags": san.flags,
                "rating": float(_pick(r, "rating", "avg_rating", default=4.1)),
                "avg_price_for_two": float(_pick(r, "avg_price_for_two", "price_for_two", "cost_for_two", default=derived_price_for_two)),
                "prep_time_min": int(float(_pick(r, "prep_minutes", "prep_time_min", "prep_time", "avg_prep_time", default=derived_prep))),
                "delivery_fee": float(_pick(r, "delivery_fee", default=35.0)),
                "packaging_fee": float(_pick(r, "packaging_fee", default=15.0)),
                "lat": float(lat_raw) if lat_raw is not None else round(default_lat + (idx % 7 - 3) * 0.008, 5),
                "lng": float(lng_raw) if lng_raw is not None else round(default_lng + (idx % 5 - 2) * 0.009, 5),
                "is_open": _to_bool(_pick(r, "is_open", "open", "status", default=True), default=True),
                "open_hours": str(_pick(r, "open_hours", "hours", "timings", default="10:00-23:00"))[:80],
                "raw_metadata": {k: v for k, v in r.items() if k not in ("description", "dishes", "menu")},
            }
            if rid in existing_rests:
                row = existing_rests[rid]
                for k, v in values.items():
                    if k != "id":
                        setattr(row, k, v)
            else:
                new_rest_dicts.append(values)
            rest_ids.add(rid)

        if new_rest_dicts:
            db.execute(Restaurant.__table__.insert(), new_rest_dicts)
        db.flush()
        print(f"[seed] Synced {len(rest_ids)} restaurants ({len(new_rest_dicts)} inserted, {rest_injected_count} injection flags neutralized)...", flush=True)

        # Pre-load existing dishes in 1 query (avoids 3,000 SELECT round-trips over Neon Postgres!)
        existing_dishes = {d.id: d for d in db.scalars(select(Dish)).all()}
        new_dish_dicts: list[dict[str, Any]] = []
        dish_injected_count = 0
        dish_count = 0

        for idx, d in enumerate(raw_dishes):
            rid = str(_pick(d, "restaurant_id", "rest_id", default=""))
            if not rid or rid not in rest_ids:
                continue
            did = str(_pick(d, "id", "dish_id", "item_id", default=f"D{idx + 1:04d}"))
            name = str(_pick(d, "name", "dish_name", "item_name", default=f"Dish {did}"))[:200]
            desc_raw = str(_pick(d, "description", "details", default=""))
            san = sanitize_untrusted_text(desc_raw)
            if san.was_flagged:
                dish_injected_count += 1

            raw_diet = str(_pick(d, "veg_type", "diet", "diet_type", default="")).strip().lower()
            is_veg_val = _pick(d, "is_veg", "veg", "vegetarian", default=None)
            if is_veg_val is not None:
                is_veg = _to_bool(is_veg_val, default=True)
            elif raw_diet in ("veg", "vegetarian", "jain", "pure_veg"):
                is_veg = True
            elif raw_diet in ("egg", "eggetarian", "nonveg", "non-veg", "non_veg"):
                is_veg = False
            else:
                is_veg = True

            contains_egg = _to_bool(_pick(d, "contains_egg", "is_egg", "has_egg", default=False), default=False)
            if raw_diet in ("egg", "eggetarian"):
                contains_egg = True
            if "egg" in name.lower() and "eggless" not in name.lower() and "eggplant" not in name.lower():
                contains_egg = True

            is_jain = _to_bool(_pick(d, "jain_friendly", "is_jain_friendly", "jain", "is_jain", default=False), default=False)
            if raw_diet == "jain":
                is_jain = True
            if not is_veg or contains_egg:
                is_jain = False

            spice_lvl, spice_lbl = _parse_spice(_pick(d, "spice_level", "spice", default=1))
            explicit_allergens = normalize_allergen_list(_to_list(_pick(d, "allergens", default=[])))
            inferred_allergens = infer_allergens_from_text(name, desc_raw)

            values = {
                "id": did,
                "restaurant_id": rid,
                "name": name,
                "category": str(_pick(d, "category", "course", "section", default="Main Course"))[:100],
                "description_raw": desc_raw,
                "description_sanitized": san.sanitized_text,
                "injection_flags": san.flags,
                "price": float(_pick(d, "price", "price_inr", default=200.0)),
                "is_veg": is_veg,
                "is_jain_friendly": is_jain,
                "contains_egg": contains_egg,
                "spice_level": spice_lvl,
                "spice_label": spice_lbl,
                "allergens": explicit_allergens,
                "inferred_allergens": inferred_allergens,
                "prep_time_min": int(float(_pick(d, "prep_minutes", "prep_time_min", "prep_time", default=18))),
                "rating": float(_pick(d, "rating", "avg_rating", default=4.2)),
                "is_available": _to_bool(_pick(d, "is_available", "available", default=True), default=True),
                "tags": _to_list(_pick(d, "tags", default=[])),
            }
            if did in existing_dishes:
                row = existing_dishes[did]
                for k, v in values.items():
                    if k != "id":
                        setattr(row, k, v)
            else:
                new_dish_dicts.append(values)
            dish_count += 1

        if new_dish_dicts:
            for start in range(0, len(new_dish_dicts), 500):
                db.execute(Dish.__table__.insert(), new_dish_dicts[start : start + 500])

        elapsed = round(time.perf_counter() - t0, 2)
        print(
            f"[seed] Complete in {elapsed}s: {len(rest_ids)} restaurants ({rest_injected_count} prompt-injection flags neutralized), "
            f"{dish_count} dishes ({dish_injected_count} dish flags neutralized), {len(DEMO_USERS)} demo users.",
            flush=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Twiggy Genie database from data/")
    parser.add_argument("--if-empty", action="store_true", help="Skip seeding if restaurants table already populated.")
    args = parser.parse_args()
    seed_database(if_empty=args.if_empty)


if __name__ == "__main__":
    main()
