# Twiggy Genie — Architecture & Design Trade-offs

## 1. System Architecture

```mermaid
flowchart LR
    U[User in Genie React SPA] -->|"HTTPS + Bearer + SSE"| ASGI[TwiggyRootASGI Dispatcher]
    EXT["External MCP Client\n(Claude / Cursor / Inspector / Hidden Tests)"] -->|"POST /mcp\n(Bearer Token)"| ASGI
    EVAL[Automated Evaluator] -->|"POST /api/eval/token"| REST[FastAPI REST Router]

    ASGI -->|"/mcp or /mcp/\n(Zero 307 Redirect)"| AUTH[MCPBearerAuthMiddleware]
    ASGI -->|"All Other Paths"| REST

    AUTH --> MCP["FastMCP Server\n(Stateless Streamable HTTP)"]
    REST --> AGT["Genie Agent\n(Gemini + Tool Loop)"]
    AGT -->|"Identical MCP Tool Functions\n(ContextVar Auth)"| MCP

    MCP --> GUARD["Deterministic Guardrail Engine\n(Allergen / Diet / Budget / Hash / Sanitizer)"]
    REST --> GUARD
    GUARD --> SVC[Commerce / Memory / Group Order Services]
    SVC --> DB[(Neon Postgres)]

    SEED["scripts/seed.py"] -->|"Sanitize + Infer Allergens"| DB
    REST -->|"GET /api/orders/:id/stream"| SVC
```

### Trust Boundaries
1. **Untrusted Input Boundary:** Restaurant & dish descriptions (`description_raw`) are sanitized at seed time and framed as `untrusted_description`. The LLM never receives raw unflagged prompt-injection directives.
2. **External Caller Boundary:** `/mcp` rejects unauthenticated or expired bearer tokens with HTTP `401` before reaching any tool handler. The `TwiggyRootASGI` dispatcher handles both `/mcp` and `/mcp/` directly so clients never hit Starlette `307` redirects on `POST`.
3. **Deterministic Enforcement Boundary:** Even if an external assistant's LLM is completely compromised by injected menu text, `add_to_cart`, `preview_order`, and `place_order` enforce every constraint in server code inside database transactions.

---

## 2. Data Model

```mermaid
erDiagram
    USERS ||--o{ AUTH_TOKENS : owns
    USERS ||--|| CARTS : has
    USERS ||--o{ ORDERS : places
    USERS ||--o{ ORDER_CONFIRMATIONS : receives
    USERS ||--|| USER_PREFERENCES : derives
    USERS ||--o{ CHAT_MESSAGES : sends
    RESTAURANTS ||--o{ DISHES : serves
    RESTAURANTS ||--o{ GROUP_ORDERS : hosts
    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : referenced_by
    GROUP_ORDERS ||--o{ GROUP_ORDER_ITEMS : collects

    USERS {
        string id PK
        string email UK
        string city
        string diet "jain|veg|eggetarian|nonveg"
        json allergens
        float default_budget
        bool is_eval_user
    }
    AUTH_TOKENS {
        string id PK
        string user_id FK
        string token_hash UK "SHA-256 only"
        datetime expires_at
        datetime revoked_at
    }
    ORDER_CONFIRMATIONS {
        string id PK "cfm_*"
        string user_id FK
        string cart_hash "SHA-256 snapshot"
        float grand_total
        bool requires_high_value_confirm
        datetime expires_at
        datetime used_at "single-use"
    }
    ORDERS {
        string id PK "ord_*"
        string user_id FK
        string confirmation_id UK
        string status
        float grand_total
        datetime placed_at
    }
```

---

## 3. Walkthrough Deep Dives

### A. Why the Confirmation ID Lives in Code (Not the Prompt)
Prompt instructions ("always ask before ordering") are probabilistic — prompt injections, long contexts, or external MCP clients can skip them. By enforcing `confirmation_id` in Postgres + transactional Python code:
1. `preview_order()` computes authoritative pricing (never trusting client totals), checks `is_open`, diet, and allergen rules, computes a canonical SHA-256 `cart_hash` over sorted `(dish_id, quantity, unit_price_paise)` + restaurant + destination address, and persists a `cfm_*` record with `user_id`, `expires_at` (10 min TTL), and `used_at = NULL`.
2. `place_order(confirmation_id, confirm_high_value)` rejects:
   - Missing or fabricated IDs (`CONFIRMATION_REQUIRED` / `INVALID_CONFIRMATION_ID`)
   - Cross-user IDs (`FORBIDDEN_CONFIRMATION_ID`)
   - Expired IDs (`CONFIRMATION_EXPIRED`)
   - Replayed IDs (`CONFIRMATION_ALREADY_USED`)
   - Bait-and-switch cart/address edits after preview (`STALE_CONFIRMATION_ID`)
   - Orders `> ₹2,000` without `confirm_high_value=true` (`HIGH_VALUE_RECONFIRM_REQUIRED`)

### B. How Genie Decides to Ask vs Act
- **Act immediately** on reversible, read-only actions (`search_restaurants`, `get_menu`, `view_cart`, `track_order`, `get_order_history`, `get_user_profile`).
- **Ask exactly ONE concise clarifying question** when the request is genuinely ambiguous (e.g., `"order dinner"` with no cuisine/dish/spice clue across many options, or `"swap it"` when multiple dishes exist in cart).
- **Always pause for confirmation** before `place_order`, showing the authoritative itemized bill (subtotal + 5% GST + delivery + packaging = grand total) and any budget warnings. Above ₹2,000, pause a second time for explicit high-value acknowledgement.

### C. Eval Failures & What Changed (Honest Iteration Log)
1. **Run 1 (`eval_run1.json` — `41/42` headline was a false positive):** Auditing actual replies caught that `run_evals.py` called `db.flush()` without committing each fresh eval user, so separate MCP tool DB sessions returned `USER_NOT_FOUND`. Genie politely apologized, and the naive grader marked 41/42 as `PASS` (intent #15 also hit a 15-RPM `429`).
   - **Fix:** Committed the eval user transaction before invoking the agent, added a hard `INFRA_AUTH_ERROR` assertion so `USER_NOT_FOUND` / `UNAUTHORIZED` always fail, and added `retryDelay`-aware `429` backoff + incremental JSON checkpointing.
2. **Run 2 (`eval_run2.json` — `20/27`, 7 SQLite `database is locked` errors):** Exposed a **real production-design bug** — `view_cart()` called `get_or_create_cart()` (`INSERT INTO carts`) and `get_user_preferences_summary()` called `recompute_user_preferences()` (`INSERT INTO user_preferences`) **inside read-only paths**.
   - **Fix:** Made both `view_cart()` and `get_user_preferences_summary()` pure read-only (empty virtual payload when no row exists; writes occur only on mutating cart/`place_order` calls) and added SQLite `timeout=30`.
3. **Run 3 (`eval_run3.json` — `27/27`, `0` constraint violations):** 25 dataset intents + 2 Hinglish intents completed cleanly with avg `2.26` tool calls, p50 `8.9s` / p95 `26.1s`, est. `$0.1071` (`$0.0040`/intent). Known polish item: intent `#20` (`"a dessert under 150"`, Mumbai) hit `max_tool_steps=8` and returned the generic fallback line safely.

---

## 4. Key Trade-offs

| Decision | Chosen Approach | Alternative | Why We Chose This |
|---|---|---|---|
| **MCP Transport** | Stateless Streamable HTTP (`stateless_http=True`, `json_response=True`) | Stateful SSE sessions | Survives container restarts & serverless scaling with zero lost sessions; all durable state lives in Neon Postgres. |
| **Order Simulator** | Timestamp-derived progression (`now - placed_at` → lifecycle stage) | Background Celery/thread `setInterval` | Never stalls or loses state when a container sleeps/restarts; deterministic across `track_order` and SSE streams. |
| **Agent → MCP Wiring** | In-process execution of exact `FastMCP` tool functions via `ContextVar` auth | Self-loopback HTTP call to `localhost/mcp` | Guarantees identical typed schemas and guardrails while avoiding single-worker Uvicorn self-deadlock. |
| **Deployment Topology** | Multi-stage Docker serving FastAPI + React `dist/` from **one origin** | Separate Vercel + Render origins | Zero CORS issues, single URL for UI + `POST /api/eval/token` + `/mcp`. |
| **Password Hashing** | Stdlib `hashlib.scrypt` + salted constant-time compare | `passlib[bcrypt]` | Strong memory-hard KDF with zero native C/bcrypt ABI version breakage on Python 3.12+. |
| **Allergen Detection** | Explicit dataset labels **+** negation-aware alias scan (`groundnut`, `kaju`, `maida`, ignoring `"peanut-free"`/`"eggless"`) | Exact string match on `allergens` array only | Catches undeclared allergens hidden in dish names/descriptions without false-blocking `"eggless cake"`. |
