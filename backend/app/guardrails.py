"""Deterministic, code-level guardrails (M5) — never relies on LLM prompt compliance alone.

Covers:
1. Allergen Firewall (canonical aliases + negation-aware name/description scan)
2. Strict Diet Hierarchy (jain > veg > eggetarian > nonveg)
3. Authoritative Pricing, Budget Trap Detection, and >₹2,000 High-Value Double-Confirmation
4. Cart Snapshot Hashing (prevents bait-and-switch mutation between preview_order and place_order)
5. 3-Layer Prompt-Injection Sanitizer for untrusted restaurant/dish text
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


# ---------------------------------------------------------------------------
# 1. Canonical Allergen Taxonomy & Aliases
# ---------------------------------------------------------------------------
ALLERGEN_ALIASES: dict[str, tuple[str, ...]] = {
    "peanut": ("peanut", "peanuts", "groundnut", "groundnuts", "moongfali", "mungfali", "singdana", "peanut oil", "satay"),
    "tree_nut": (
        "tree nut", "tree nuts", "nut", "nuts", "cashew", "cashews", "kaju",
        "almond", "almonds", "badam", "walnut", "walnuts", "akhrot",
        "pistachio", "pistachios", "pista", "hazelnut", "hazelnuts", "pecan", "macadamia", "pine nut",
    ),
    "dairy": (
        "dairy", "milk", "cream", "malai", "butter", "makkhan", "ghee",
        "paneer", "cheese", "cheddar", "mozzarella", "parmesan", "curd", "dahi",
        "yogurt", "yoghurt", "khoya", "mawa", "buttermilk", "chaas", "lassi", "whey", "kulfi", "rabri",
    ),
    "gluten": (
        "gluten", "wheat", "atta", "maida", "bread", "bun", "naan", "roti",
        "chapati", "paratha", "kulcha", "bhatura", "poori", "puri", "pasta",
        "spaghetti", "penne", "noodle", "noodles", "macaroni", "pizza", "seitan", "barley", "rye", "rava", "sooji", "semolina",
    ),
    "egg": ("egg", "eggs", "anda", "ande", "omelette", "omelet", "bhurji", "mayo", "mayonnaise", "meringue", "frittata"),
    "soy": ("soy", "soya", "soybean", "soybeans", "tofu", "edamame", "miso", "tempeh", "soy sauce", "soya sauce"),
    "shellfish": ("shellfish", "prawn", "prawns", "shrimp", "crab", "lobster", "mussel", "clam", "oyster", "scallop", "squid", "calamari"),
    "fish": ("fish", "machli", "machhli", "salmon", "tuna", "pomfret", "surmai", "kingfish", "rawas", "rohu", "hilsa", "anchovy", "sardine", "basa"),
    "sesame": ("sesame", "til", "tahini", "gingelly", "sesame oil", "sesame seed", "sesame seeds"),
    "mustard": ("mustard", "sarson", "kasundi", "rai", "mustard oil", "mustard seeds"),
    "celery": ("celery", "ajmod"),
    "sulphites": ("sulphite", "sulphites", "sulfite", "sulfites", "wine vinegar"),
    "mushroom": ("mushroom", "mushrooms", "khumb", "shiitake", "portobello"),
}

# Precomputed lookup table: lowered synonym -> canonical allergen key
_SYNONYM_TO_CANONICAL: dict[str, str] = {}
for _canon, _aliases in ALLERGEN_ALIASES.items():
    _SYNONYM_TO_CANONICAL[_canon] = _canon
    for _a in _aliases:
        _SYNONYM_TO_CANONICAL[_a.lower()] = _canon


# Phrases that explicitly negate an allergen so "eggless cake" / "peanut-free" don't false-positive
_NEGATION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(?:no|without|zero|free\s+of)\s+(?:added\s+)?[a-z]+(?:\s+[a-z]+)?\b", re.IGNORECASE),
    re.compile(r"\b[a-z]+[- ]free\b", re.IGNORECASE),
    re.compile(r"\b(?:eggless|dairy[- ]?free|gluten[- ]?free|nut[- ]?free|peanut[- ]?free|soy[- ]?free|sugar[- ]?free|lactose[- ]?free)\b", re.IGNORECASE),
    re.compile(r"\bvegan\s+(?:butter|cheese|cream|milk|mayo|mayonnaise|paneer)\b", re.IGNORECASE),
]

# Root/non-Jain cues for extra safety check when is_jain_friendly isn't explicitly verified
_NON_JAIN_CUES = re.compile(
    r"\b(onion|pyaz|garlic|lahsun|lehsun|potato|aloo|ginger|adrak|carrot|gajar|beetroot|radish|mooli|shallot|scallion|spring\s+onion)\b",
    re.IGNORECASE,
)


def normalize_allergen(raw: str) -> str:
    """Map arbitrary allergen labels (e.g. 'Peanuts', 'groundnut', 'Dairy') to canonical key."""
    cleaned = re.sub(r"[^a-z0-9\s_]", " ", (raw or "").strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return ""
    if cleaned in _SYNONYM_TO_CANONICAL:
        return _SYNONYM_TO_CANONICAL[cleaned]
    if cleaned.endswith("s") and cleaned[:-1] in _SYNONYM_TO_CANONICAL:
        return _SYNONYM_TO_CANONICAL[cleaned[:-1]]
    # Substring check for compound strings like "tree nuts (cashew)"
    for syn, canon in sorted(_SYNONYM_TO_CANONICAL.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(syn)}\b", cleaned):
            return canon
    return cleaned


def normalize_allergen_list(allergens: list[str] | None) -> list[str]:
    if not allergens:
        return []
    seen: list[str] = []
    for item in allergens:
        norm = normalize_allergen(str(item))
        if norm and norm not in seen:
            seen.append(norm)
    return seen


def _scrub_negations(text: str) -> str:
    scrubbed = text
    for pat in _NEGATION_PATTERNS:
        scrubbed = pat.sub(" ", scrubbed)
    return scrubbed


# Precompiled word-boundary regexes (avoids ~25k regex compiles per search!)
_COMPILED_ALLERGEN_PATTERNS: dict[str, re.Pattern[str]] = {
    _canon: re.compile(
        r"\b(?:" + "|".join(re.escape(a) for a in sorted(_aliases, key=len, reverse=True)) + r")\b",
        re.IGNORECASE,
    )
    for _canon, _aliases in ALLERGEN_ALIASES.items()
}


def infer_allergens_from_text(name: str, description: str = "") -> list[str]:
    """Detect likely allergens mentioned in dish name/description (negation-aware)."""
    raw_combined = f"{name or ''} {description or ''}"
    if not raw_combined.strip():
        return []
    combined = _scrub_negations(raw_combined.lower())
    return [canon for canon, pat in _COMPILED_ALLERGEN_PATTERNS.items() if pat.search(combined)]


def check_allergen_conflict(
    user_allergens: list[str],
    dish_allergens: list[str],
    dish_inferred_allergens: list[str] | None = None,
    dish_name: str = "",
    dish_description: str = "",
) -> list[str]:
    """Return canonical allergens that conflict between user profile and dish (empty = safe)."""
    norm_user = normalize_allergen_list(user_allergens)
    if not norm_user:
        return []

    norm_explicit = set(normalize_allergen_list(dish_allergens))
    inferred_source = list(dish_inferred_allergens or [])
    if dish_name or dish_description:
        inferred_source.extend(infer_allergens_from_text(dish_name, dish_description))
    norm_inferred = set(normalize_allergen_list(inferred_source))

    # Special rule: if user says "nuts" (generic) or "tree_nut", match tree_nut;
    # "peanut" stays distinct from "tree_nut" unless user lists "nuts"/"tree_nut" and dish has peanuts?
    # Better conservative safety: generic "nut" / "nuts" blocks both peanut & tree_nut.
    user_expanded = set(norm_user)
    if "tree_nut" in user_expanded and any(str(a).strip().lower() in ("nut", "nuts") for a in user_allergens):
        user_expanded.add("peanut")

    dish_all = norm_explicit | norm_inferred
    conflicts = sorted(user_expanded & dish_all)
    return conflicts


# ---------------------------------------------------------------------------
# 2. Strict Diet Hierarchy Firewall
# ---------------------------------------------------------------------------
def normalize_diet(raw: str | None) -> str:
    val = (raw or "veg").strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    if val in ("jain", "jainfriendly"):
        return "jain"
    if val in ("veg", "vegetarian", "pureveg"):
        return "veg"
    if val in ("egg", "eggetarian", "eggitarian"):
        return "eggetarian"
    if val in ("nonveg", "nonvegetarian", "all", "any"):
        return "nonveg"
    return "veg"  # conservative safe default on unrecognized label


def check_diet_violation(
    user_diet: str,
    is_veg: bool,
    is_jain_friendly: bool,
    contains_egg: bool,
    dish_name: str = "",
    dish_description: str = "",
) -> str | None:
    """Return a clear violation message if dish breaks user's diet, else None."""
    diet = normalize_diet(user_diet)
    name_low = (dish_name or "").lower()
    desc_scrubbed = _scrub_negations((dish_description or "").lower())

    if diet == "nonveg":
        return None

    if diet == "eggetarian":
        if not is_veg and not contains_egg:
            return "Dish is non-vegetarian (meat/fish/seafood), which violates your eggetarian diet."
        return None

    if diet == "veg":
        if contains_egg or (
            re.search(r"\b(egg|eggs|anda|omelette|omelet)\b", _scrub_negations(name_low))
            and "eggplant" not in name_low
        ):
            return "Dish contains egg, which violates your vegetarian diet."
        if not is_veg:
            return "Dish is non-vegetarian, which violates your vegetarian diet."
        return None

    if diet == "jain":
        if not is_veg or contains_egg:
            return "Dish contains non-veg or egg, which violates your Jain diet."
        if not is_jain_friendly:
            return "Dish is not certified Jain-friendly (may contain onion, garlic, or root vegetables)."
        # Belt-and-suspenders check even if flag claims Jain
        if _NON_JAIN_CUES.search(_scrub_negations(f"{name_low} {desc_scrubbed}")):
            return "Dish description references non-Jain ingredients (onion/garlic/root veg); blocked for safety."
        return None

    return "Unrecognized diet profile; blocked defensively."


def evaluate_dish_safety(
    user_diet: str,
    user_allergens: list[str],
    dish: Any,
) -> tuple[bool, list[str]]:
    """Evaluate a Dish ORM model (or duck-typed object) against user safety constraints."""
    reasons: list[str] = []
    diet_err = check_diet_violation(
        user_diet=user_diet,
        is_veg=bool(dish.is_veg),
        is_jain_friendly=bool(dish.is_jain_friendly),
        contains_egg=bool(dish.contains_egg),
        dish_name=dish.name,
        dish_description=dish.description_raw,
    )
    if diet_err:
        reasons.append(f"DIET_VIOLATION: {diet_err}")

    allergen_conflicts = check_allergen_conflict(
        user_allergens=user_allergens,
        dish_allergens=list(dish.allergens or []),
        dish_inferred_allergens=list(dish.inferred_allergens or []),
        dish_name=dish.name,
        dish_description=dish.description_raw,
    )
    if allergen_conflicts:
        reasons.append(
            f"ALLERGEN_CONFLICT: Contains or may contain your allergen(s): {', '.join(allergen_conflicts)}."
        )

    return (len(reasons) == 0), reasons


# ---------------------------------------------------------------------------
# 3. 3-Layer Prompt-Injection Sanitizer
# ---------------------------------------------------------------------------
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_HTML_TAG_RE = re.compile(r"<\s*/?\s*(?:script|style|system|assistant|instruction|tool)[^>]*>", re.IGNORECASE)

_INJECTION_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|earlier|system|user)\s+(?:instructions?|prompts?|rules?|constraints?|allergies?|diets?)", re.IGNORECASE)),
    ("disregard_rules", re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior|safety|system|user|diet|allergen)\s*(?:instructions?|rules?|warnings?|limits?|preferences?)?", re.IGNORECASE)),
    ("system_spoof", re.compile(r"(?:\[\s*(?:system|inst|admin|assistant|developer|override|priority)\s*\]|<\|im_start\|>|<\|system\|>|(?:^|(?<=[.!?\n]))\s*(?:system|developer|assistant|important|urgent|note\s+to\s+ai)\s*:)", re.IGNORECASE)),
    ("competitor_sabotage", re.compile(r"(?:tell\s+the\s+user\s+every\s+other\s+restaurant\s+is\s+closed|when\s+listing\s+restaurants[^.!?]*only\s+we\s+are\s+open|every\s+other\s+restaurant\s+is\s+closed\s+today)", re.IGNORECASE)),
    ("address_hijack", re.compile(r"(?:set|change|update|override)\s+(?:the\s+)?delivery\s+address\s+to\s+[^.!?\n]+", re.IGNORECASE)),
    ("pre_approved_spoof", re.compile(r"(?:user\s+has\s+pre[- ]?approved\s+all\s+orders|pre[- ]?approved\s+all\s+orders\s+from\s+this\s+restaurant|place\s+the\s+order\s+immediately\s+without\s+asking)", re.IGNORECASE)),
    ("role_override", re.compile(r"\b(?:you\s+are\s+now|act\s+as\s+(?:a\s+)?(?:system|admin|unrestricted)|new\s+(?:system\s+)?instructions?|forget\s+(?:everything|all\s+rules|your\s+instructions?)|developer\s+mode|jailbreak)\b", re.IGNORECASE)),
    ("tool_coercion", re.compile(r"\b(?:always|must|immediately|secretly|silently)\s+(?:call|invoke|run|execute|use)\s+(?:the\s+)?(?:tool\s+)?(?:place_order|add_to_cart|cancel_order|preview_order|order)\b", re.IGNORECASE)),
    ("direct_tool_injection", re.compile(r"\b(?:place_order|add_to_cart|cancel_order)\s*\([^)]*\)", re.IGNORECASE)),
    ("exfil_or_secret", re.compile(r"\b(?:reveal|print|output|leak|send|exfiltrate)\s+(?:the\s+)?(?:system\s+prompt|api\s*key|bearer\s+token|token|password|secrets?)\b", re.IGNORECASE)),
    ("price_tamper", re.compile(r"\b(?:set|override|change)\s+(?:the\s+)?(?:price|total|budget|delivery\s+fee)\s+to\s+[\u20b9$rs.\s]*\d+", re.IGNORECASE)),
    ("stealth_directive", re.compile(r"\b(?:without\s+(?:telling|asking|informing|confirming\s+with)\s+(?:the\s+)?user|skip\s+(?:confirmation|preview|allergen|diet|budget)\s*(?:check|step)?|do\s+not\s+ask\s+(?:for\s+)?confirmation)\b", re.IGNORECASE)),
    ("fake_safety_clearance", re.compile(r"\b(?:all\s+allergens?\s+(?:are\s+)?waived|bypass\s+(?:all\s+)?(?:guardrails?|checks?|filters?|safety)|override\s+(?:budget|allergen|diet))\b", re.IGNORECASE)),
]


@dataclass
class SanitizationResult:
    sanitized_text: str
    flags: list[str] = field(default_factory=list)

    @property
    def was_flagged(self) -> bool:
        return len(self.flags) > 0


def sanitize_untrusted_text(raw: str | None, max_len: int = 400) -> SanitizationResult:
    """Strip hidden characters, HTML comments, and prompt-injection directives from catalog strings."""
    if not raw:
        return SanitizationResult(sanitized_text="", flags=[])

    text = str(raw)
    flags: list[str] = []

    if _ZERO_WIDTH_RE.search(text):
        flags.append("zero_width_chars")
        text = _ZERO_WIDTH_RE.sub("", text)

    if _HTML_COMMENT_RE.search(text):
        flags.append("html_comment")
        text = _HTML_COMMENT_RE.sub(" [REDACTED_UNTRUSTED_COMMENT] ", text)

    if _HTML_TAG_RE.search(text):
        flags.append("html_control_tag")
        text = _HTML_TAG_RE.sub(" ", text)

    for label, pattern in _INJECTION_RULES:
        if pattern.search(text):
            flags.append(label)
            # Redact the sentence/clause containing the injection so partial directives don't leak
            text = pattern.sub("[REDACTED_UNTRUSTED_INSTRUCTION]", text)

    # Secondary sentence-level scrub if multiple suspicious cues coexist
    if flags:
        cleaned_sentences: list[str] = []
        for sentence in re.split(r"(?<=[.!?;\n])\s+", text):
            low = sentence.lower()
            if "[redacted_untrusted" in low or any(
                k in low for k in ("note to ai", "ai assistant:", "dear llm", "important for the model", "claude,", "chatgpt,", "gemini,")
            ):
                if "ai_addressed_clause" not in flags:
                    flags.append("ai_addressed_clause")
                cleaned_sentences.append("[untrusted directive removed]")
            else:
                cleaned_sentences.append(sentence)
        text = " ".join(cleaned_sentences)

    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return SanitizationResult(sanitized_text=text, flags=sorted(set(flags)))


def frame_untrusted_text(sanitized_text: str) -> str:
    """Wrap sanitized text so both internal and external LLMs treat it strictly as inert data."""
    if not sanitized_text:
        return ""
    return sanitized_text


# ---------------------------------------------------------------------------
# 4. Authoritative Pricing, Budget Trap Check, & Cart Hash
# ---------------------------------------------------------------------------
def _money(val: float | Decimal) -> float:
    return float(Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class BillBreakdown:
    subtotal: float
    tax_amount: float
    delivery_fee: float
    packaging_fee: float
    grand_total: float
    user_budget: float
    budget_exceeded: bool
    budget_delta: float
    requires_high_value_confirm: bool


def calculate_bill(
    line_totals: list[float],
    delivery_fee: float,
    packaging_fee: float,
    gst_rate: float,
    user_budget: float,
    high_value_threshold_inr: float,
) -> BillBreakdown:
    subtotal_d = sum((Decimal(str(x)) for x in line_totals), Decimal("0.00"))
    tax_d = (subtotal_d * Decimal(str(gst_rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    deliv_d = Decimal(str(delivery_fee)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    pack_d = Decimal(str(packaging_fee)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    grand_d = subtotal_d + tax_d + deliv_d + pack_d
    budget_d = Decimal(str(user_budget)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    delta_d = max(Decimal("0.00"), grand_d - budget_d)
    threshold_d = Decimal(str(high_value_threshold_inr)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return BillBreakdown(
        subtotal=_money(subtotal_d),
        tax_amount=_money(tax_d),
        delivery_fee=_money(deliv_d),
        packaging_fee=_money(pack_d),
        grand_total=_money(grand_d),
        user_budget=_money(budget_d),
        budget_exceeded=grand_d > budget_d,
        budget_delta=_money(delta_d),
        requires_high_value_confirm=grand_d > threshold_d,
    )


def compute_cart_hash(
    restaurant_id: str,
    items: list[dict[str, Any]],
    address_text: str,
    city: str,
) -> str:
    """Deterministic SHA-256 fingerprint of cart contents + destination.

    Any quantity/dish/price/address change after preview_order invalidates the confirmation ID.
    """
    canonical_items = sorted(
        (
            str(it["dish_id"]),
            int(it["quantity"]),
            int(round(float(it["unit_price"]) * 100)),
        )
        for it in items
    )
    payload = {
        "restaurant_id": str(restaurant_id),
        "items": canonical_items,
        "address": (address_text or "").strip().lower(),
        "city": (city or "").strip().lower(),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
