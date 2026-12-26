<div align="center">

<img src="./docs/assets/twiggy-banner.svg" alt="Twiggy Genie Banner" width="100%" />

<br />

[![Live App](https://img.shields.io/badge/Live_Demo-Online-10B981?style=for-the-badge&logo=vercel&logoColor=white)](https://twiggy-genie-three-ashy.vercel.app)
[![Backend API](https://img.shields.io/badge/API-Render_Singapore-FC5C2C?style=for-the-badge&logo=render&logoColor=white)](https://twiggy-genie-backend-14ou.onrender.com/api/health)
[![MCP](https://img.shields.io/badge/MCP-Streamable_HTTP-0F172A?style=for-the-badge&logo=fastapi&logoColor=white)](./backend/app/mcp_server.py)
[![React](https://img.shields.io/badge/React_18-TypeScript-10B981?style=for-the-badge&logo=react&logoColor=white)](./frontend)
[![Postgres](https://img.shields.io/badge/Neon-Postgres-4F46E5?style=for-the-badge&logo=postgresql&logoColor=white)](./backend/app/models.py)
[![Gemini](https://img.shields.io/badge/Gemini-2.5_Flash-F59E0B?style=for-the-badge&logo=google&logoColor=white)](./backend/app/agent.py)
[![Tests](https://img.shields.io/badge/Pytest-8%2F8_Passed-10B981?style=for-the-badge&logo=pytest&logoColor=white)](./backend/tests/test_guardrails_and_mcp.py)

**Order food from Claude, Cursor, MCP Inspector, or Genie's own chat — with every diet, allergen, budget, injection, and confirmation rule enforced deterministically in server code.**

[Live Contract](#-required-contract--mcp-integration) · [Guardrails](#-defense-in-depth-guardrails) · [Demo Logins](#-demo-reviewer-logins) · [Quickstart](#-local-setup) · [Evals](#-evaluation-results-m6) · [Architecture](./ARCHITECTURE.md)

</div>

---

## ✨ What Makes Twiggy Genie Stand Out

| Piece | What It Does |
|---|---|
| **Commerce API** (`FastAPI + Neon Postgres`) | 120 restaurants & 3,000 dishes (`R001`–`R120`, `D0001`–`D3000`), multi-word token search, Haversine ETA (`prep_minutes + distance travel`), closed-restaurant rules, and timestamp-driven order simulation (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`). |
| **Remote MCP Server** (`/mcp`) | Official `mcp` Python SDK (`stateless_http=True`, `json_response=True`) behind zero-redirect ASGI auth middleware. Works with real MCP clients (`Claude Desktop`, `Cursor`, `MCP Inspector`) and returns HTTP `401` on invalid/missing tokens. |
| **Genie Web Agent** (`React + TypeScript + Gemini`) | Streaming chat with safe Markdown rendering, collapsible MCP tool-call trace + guardrail badges, live cart panel, two-step `> ₹2,000` confirmation card, inline SSE order tracker, **Hinglish**, **Voice (`en-IN` STT + TTS)**, **Time/Weather suggestions**, **Group Orders (`/group/:code`)**, and an interactive **Guardrail Lab**. |

<div align="center">
  <img src="./docs/assets/mcp-flow.svg" alt="Twiggy Genie MCP Architecture Flow" width="100%" />
</div>

---

## 🛡 Defense-in-Depth Guardrails

<div align="center">
  <img src="./docs/assets/guardrail-layers.svg" alt="3-Layer Guardrail Pipeline" width="100%" />
</div>

- **Allergen Firewall:** Canonicalizes aliases (`groundnut` → `peanut`, `kaju`/`badam` → `tree_nut`, `maida` → `gluten`, `paneer`/`ghee` → `dairy`) with negation-aware scanning (never false-blocks `"eggless"` or `"peanut-free"`).
- **Strict 4-Tier Diet Hierarchy:** `jain` → `veg` → `eggetarian` → `nonveg` enforced on both search annotation and `add_to_cart` / `preview_order` / `place_order`.
- **Authoritative Pricing & Budget Traps:** Computes `subtotal + 5% GST + delivery + packaging` server-side so a ₹280 dish totaling ₹354 is honestly flagged against a ₹300 budget.
- **Transactional Confirmation State Machine:** `place_order` requires a valid, unexpired (10 min), single-use `cfm_*` confirmation ID bound to the user and SHA-256 `cart_hash`. Orders above **₹2,000** require an explicit second confirmation (`confirm_high_value=true`).
- **Real Dataset Injection Defense:** Automatically caught & stripped all 3 prompt-injection families across 8 seeded restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).

---

## 🔌 Required Contract & MCP Integration

- **Live Web App (Vercel CDN):** https://twiggy-genie-three-ashy.vercel.app *(works in incognito, instant load)*
- **Backend API & Direct SSE (Render Singapore):** https://twiggy-genie-backend-14ou.onrender.com *(kept warm through 31 Jan)*
- **MCP Endpoint (Streamable HTTP):** `https://twiggy-genie-three-ashy.vercel.app/mcp` *(also directly at `https://twiggy-genie-backend-14ou.onrender.com/mcp`)*
- **Evaluator Token Endpoint:** `POST https://twiggy-genie-three-ashy.vercel.app/api/eval/token`

### 1. Mint a Test Bearer Token
```bash
curl -X POST https://twiggy-genie-three-ashy.vercel.app/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 350}'
# Response: {"token": "twg_eval_..."}
```
Supported `diet` values: `jain` · `veg` · `eggetarian` · `nonveg`

<details>
<summary><b>2. Claude Desktop / Cursor / MCP Inspector Config</b></summary>

```json
{
  "mcpServers": {
    "twiggy_genie": {
      "url": "https://twiggy-genie-three-ashy.vercel.app/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_TOKEN>"
      }
    }
  }
}
```
</details>

### 3. Exact MCP Tools Exposed
| Required Tool (Exact Name) | Behavior |
|---|---|
| `search_restaurants` | Enforces user diet/allergens automatically; token-scored search, Haversine ETA, sanitized descriptions |
| `get_menu` | Menu annotated with `is_safe_for_user`, `blocked_reasons`, and injection neutralization count |
| `add_to_cart` | Hard-blocks allergens, diet violations, unavailable items, and closed restaurants (`R013`, etc.) |
| `view_cart` | Current cart with GST (5%), delivery, packaging, ETA, and budget warnings |
| `preview_order` | Authoritative bill + single-use SHA-256 cart-hashed `confirmation_id` (10 min TTL) |
| `place_order` | Atomic commit gated by `confirmation_id` + `confirm_high_value=true` when total > ₹2,000 |
| `track_order` | Timestamp-derived status (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) |
| `cancel_order` | Cancels order while `PLACED` or `ACCEPTED` |

*Strictly additive helper tools:* `update_cart_item`, `remove_from_cart`, `clear_cart`, `get_user_profile`, `get_order_history`.

---

## 🔑 Demo Reviewer Logins

| Persona | Email | Password | Profile |
|---|---|---|---|
| **Priya Nair** | `priya@twiggy.demo` | `twiggy-demo-123` | `veg` · No `peanut` · ₹350 · Bengaluru |
| **Rohan Mehta** | `rohan.jain@twiggy.demo` | `twiggy-demo-123` | `jain` · No `tree_nut`, `dairy` · ₹450 · Mumbai |
| **Arjun Rao** | `arjun@twiggy.demo` | `twiggy-demo-123` | `nonveg` · No `shellfish` · ₹600 · Hyderabad |

---

## ✅ Feature Status Matrix

| ID | Requirement | Status |
|---|---|---|
| **M1** | Auth (signup/login/logout) + profile (`address`, `diet`, `allergens`, `budget`) + strict isolation | ✅ Verified |
| **M2** | Commerce API (cuisine/veg/jain/price/rating/ETA filters, closed-restaurant block, order simulator) | ✅ Verified |
| **M3** | Remote Streamable HTTP `/mcp` verified with real official MCP Python client | ✅ Verified |
| **M4** | Genie multi-turn agent (`confirmation_id` state ledger, 1-question ambiguity rule, preview gate) | ✅ Verified |
| **M5** | Deterministic code guardrails (allergens, diet, budget trap, `> ₹2,000` gate, 3-layer sanitizer) | ✅ Verified |
| **M6** | Reproducible eval script (`backend/scripts/run_evals.py`) — Run 1 → Run 2 → Run 3 | ✅ Verified (27/27) |
| **G1** | Streaming chat + safe Markdown + collapsible tool-call trace & guardrail badges | ✅ Verified |
| **G2** | Preference memory from past orders ("Your usual from...") | ✅ Done |
| **G3** | Live SSE order tracking pushed into chat & right panel (`/api/orders/:id/stream`) | ✅ Done |
| **Bonus** | Hinglish understanding + chips + eval cases | ✅ Done |
| **Bonus** | Time-of-day (IST) & live Open-Meteo weather suggestions | ✅ Done |
| **Bonus** | Group orders via shareable link (`/group/:code`) with host checkout preview | ✅ Done |
| **Bonus** | Voice ordering (`en-IN` Web Speech STT + TTS with fallback) | ✅ Done |
| **Extra** | Interactive Guardrail & Prompt-Injection Lab tab | ✅ Done |

---

## 📊 Evaluation Results (M6)

*Measured directly from `backend/eval_runs/eval_run*.json` — full honest iteration log, including two real harness/DB bugs caught and fixed:*

| Run | Model | Intents | Task Success | Violations | Avg Tool Calls | p50 / p95 Latency | Est. Cost / Run | Notes |
|---|---|---|---|---|---|---|---|---|
| **Run 1** *(invalidated)* | `gemini-2.5-flash` | 42 | `41/42` *(97.6%)* | `1` *(429)* | `2.45` | `11.2s / 17.6s` | `$0.1023` | **False positive caught on audit:** uncommitted `db.flush()` caused `USER_NOT_FOUND` in separate MCP session; #15 hit 15-RPM `429`. |
| **Run 2** *(SQLite lock)* | `gemini-2.5-flash` | 27 | `20/27` *(74.1%)* | `7` *(DB lock)* | `1.78` | `7.1s / 29.8s` | `$0.0973` | Exposed **real bug:** `view_cart()` & `get_user_preferences_summary()` wrote rows inside `readonly_session()`. All 20 non-locked intents passed (`0` safety violations). |
| **Run 3** *(final)* | `gemini-2.5-flash` | **27** *(25 dataset + 2 Hinglish)* | **`27/27` (100.0%)** | **`0`** | **`2.26`** *(p95: 5.0)* | **`8.9s / 26.1s`** *(avg 11.8s)* | **`$0.1071`** *($0.0040/intent)* | Full commit + pure read-only `view_cart` & memory + `INFRA_AUTH_ERROR` hard grader. |

**Honest limitations observed in Run 3:**
- Intent `#20` (`"a dessert under 150"`, Mumbai) looped `search_restaurants` up to `max_tool_steps=8` and fell back to a generic reply (still `0` safety violations).
- Intent `#1` & `#2` had `~11–16s` latency due to 2 sequential `search_restaurants` calls plus free-tier Gemini API latency.
- Costs shown are paid-tier equivalent estimates (`$0.30/1M` input, `$2.50/1M` output); actual spend on Google AI Studio free tier was `$0`.

### Live Production Verification (26 Dec 2026)
- **`audit_all_features.py` → `https://twiggy-genie-backend-14ou.onrender.com`:** **`14/14 PASSED`** (warm search `372ms`, Guardrail Lab `192ms` with `8` dataset injections flagged, unauth `/mcp` `188ms` returning HTTP `401` with zero redirect, group order `27XXJN`, `>₹2,000` gate, `R007`/`R023`/`R041` clean, `D0010`/`D0002`/`R013` blocked).
- **`verify_mcp_live.py` → `https://twiggy-genie-three-ashy.vercel.app`:** **`ALL LIVE /mcp VERIFICATION CHECKS PASSED`** using the real official MCP Streamable HTTP Python client (`tools/list` 8 exact + 5 helpers, `R001` 25 dishes, `R007` sanitized, `D0010` peanut & `D0002` non-veg hard-blocked, fake & replayed `confirmation_id` rejected, `preview ₹410.15 → place → track → cancel`).

---

## 🚀 Local Setup

1. **Environment**
   ```bash
   cp .env.example .env
   # Set DATABASE_URL (Neon Postgres -pooler URL or sqlite:///./twiggy_dev.db) and GEMINI_API_KEY
   ```
2. **Backend (Python 3.11+)**
   ```bash
   cd backend
   python -m venv .venv
   source .venv/Scripts/activate   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python -m scripts.seed          # Bulk-seeds 120 restaurants & 3,000 dishes from ./data
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend (Node 20+)**
   ```bash
   cd frontend
   npm install
   npm run build    # Served from http://localhost:8000 in single-origin mode
   npm run dev      # Or hot-reload dev mode at http://localhost:5173
   ```
4. **Tests, Audits & Evals**
   ```bash
   cd backend && source .venv/Scripts/activate
   pytest -v                                                    # 8/8 guardrail & confirmation tests
   python -m scripts.verify_mcp_live http://localhost:8000      # Real official MCP client smoke test
   python -m scripts.audit_all_features http://localhost:8000   # Full endpoint audit + latency benchmark
   python -m scripts.run_evals --limit 40 --include-hinglish --label run1
   ```

---

## 🏗 Performance & Architecture

See **[ARCHITECTURE.md](./ARCHITECTURE.md)** for full Mermaid diagrams, ER data model, walkthrough deep dives (confirmation ID in code, Ask-vs-Act policy, eval iteration log), and trade-offs.

Notable optimizations built in:
- **Bulk idempotent seeding** (2 queries + 500-row batches instead of 3,120 round-trips over Neon).
- **60s in-memory catalog snapshot cache** (`search_restaurants` / `get_menu` drop from 3–16s → `< 5ms` while keeping carts/orders live in Postgres).
- **`readonly_session()`** skipping redundant `COMMIT` round-trips on read-only MCP calls.
- **`ThinkingConfig(thinking_budget=0)`** on `gemini-2.5-flash` for 3–5× faster tool calling & lower token cost.

---

## 📝 AI Usage Log

- Architecture planning, code scaffolding, SVG brand assets, sanitizer regexes, React UI components, and automated test suites were co-developed with **Antigravity**.
- All dataset schemas (`R001`–`R120`, `D0001`–`D3000`, `intents.json`), real prompt-injection attacks (`R007`, `R023`, `R041`, etc.), `mcp<2` pinning, Gemini `role="user"` tool-response handling, latency optimizations, live `/mcp` verification, and eval runs were audited and verified directly against the running codebase.
