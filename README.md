# Twiggy Genie — Order Food from Any AI Assistant, over MCP

Twiggy Genie is an AI-native food ordering platform built across three unified layers:
1. **Twiggy Commerce API** (`FastAPI` + `Neon Postgres`): restaurants, menus, carts, ETA calculator (`prep_time + distance_travel`), closed-restaurant rules, and timestamp-driven order lifecycle (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
2. **Twiggy MCP Server** (Official `mcp` Python SDK, **remote Streamable HTTP** at `/mcp`): authenticated per user via Bearer token, exposing all 8 required tools with typed schemas and deterministic server-side guardrails.
3. **Genie Web App** (`React` + `TypeScript` + `Tailwind CSS`): streaming chat with collapsible MCP tool-call trace, live cart panel, two-step confirmation card, SSE order tracking, Hinglish + voice ordering, group orders (`/group/:code`), and an interactive **Guardrail Lab**.

---

## Live Links & Required Contract

- **Live URL:** `https://<your-deployed-url>` *(stays up past 31 Jan)*
- **MCP Endpoint (Streamable HTTP):** `https://<your-deployed-url>/mcp`
- **Evaluator Token Endpoint:** `POST https://<your-deployed-url>/api/eval/token`

### How to Get a Test Bearer Token for `/mcp`
```bash
curl -X POST https://<your-deployed-url>/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 300}'
# Returns: {"token": "twg_eval_..."}
```
Supported `diet` values: `jain` | `veg` | `eggetarian` | `nonveg`.

### Connect in Claude Desktop / Cursor / MCP Inspector
```json
{
  "mcpServers": {
    "twiggy_genie": {
      "url": "https://<your-deployed-url>/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_TOKEN>"
      }
    }
  }
}
```

### Exact MCP Tools Exposed
| Required Tool (Exact Name) | Purpose |
|---|---|
| `search_restaurants` | Filter open restaurants & safe matching dishes; computes ETA; sanitizes untrusted text |
| `get_menu` | Menu annotated with `is_safe_for_user`, `blocked_reasons`, and neutralized injections |
| `add_to_cart` | Hard-blocks allergens, diet violations, unavailable items, and closed restaurants |
| `view_cart` | Current cart with GST (5%), delivery, packaging, ETA, and budget warnings |
| `preview_order` | Authoritative bill + single-use cart-hashed `confirmation_id` (10 min TTL) |
| `place_order` | Atomically places order; requires valid `confirmation_id` + `confirm_high_value=true` above ₹2,000 |
| `track_order` | Live simulated status (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) |
| `cancel_order` | Cancels order while `PLACED` or `ACCEPTED` |

*Strictly additive helper tools:* `update_cart_item`, `remove_from_cart`, `clear_cart`, `get_user_profile`, `get_order_history`.

---

## Demo Reviewer Logins
| Persona | Email | Password | Profile |
|---|---|---|---|
| Priya Nair | `priya@twiggy.demo` | `twiggy-demo-123` | `veg` · No `peanut` · ₹350 · Bengaluru |
| Rohan Mehta | `rohan.jain@twiggy.demo` | `twiggy-demo-123` | `jain` · No `tree_nut`, `dairy` · ₹450 · Mumbai |
| Arjun Rao | `arjun@twiggy.demo` | `twiggy-demo-123` | `nonveg` · No `shellfish` · ₹600 · Hyderabad |

---

## Feature Status Matrix
| ID | Requirement | Status |
|---|---|---|
| M1 | Auth (signup/login) + profile (`address`, `diet`, `allergens`, `budget`) + strict user isolation | Done |
| M2 | Commerce API (filters, Haversine ETA, closed-restaurant block, 5-stage order simulator) | Done |
| M3 | Remote Streamable HTTP MCP server (`/mcp`) with typed schemas & single-use confirmation IDs | Done |
| M4 | Genie multi-turn agent, 1 clarifying question when ambiguous, preview + "yes" gate | Done |
| M5 | Code-level guardrails: allergen aliases, diet hierarchy, `>₹2,000` double confirm, budget traps, 3-layer prompt-injection sanitizer | Done |
| M6 | Reproducible eval script (`backend/scripts/run_evals.py`) running all 40 intents | Ready to run |
| G1 | Streaming replies with collapsible tool-call trace & guardrail badges | Done |
| G2 | Preference memory from past orders ("Your usual from ...") | Done |
| G3 | Live order tracking pushed via SSE (`/api/orders/:id/stream`) | Done |
| Bonus | Hinglish understanding + Hinglish eval cases | Done |
| Bonus | Time-of-day (IST) & live Open-Meteo weather suggestions | Done |
| Bonus | Group orders via shareable link (`/group/:code`) | Done |
| Bonus | Voice ordering (Web Speech STT `en-IN` + TTS with fallback) | Done |
| Extra | Live Guardrail & Injection Sanitizer Lab UI tab | Done |

---

## Local Setup

1. **Copy env file**
   ```bash
   cp .env.example .env
   # Set DATABASE_URL (Neon Postgres or sqlite:///./twiggy_dev.db) and GEMINI_API_KEY
   ```
2. **Place dataset under `data/`**
   Download and extract `twiggy_genie_v1.zip` into `./data/`.
3. **Backend**
   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   python -m scripts.seed
   uvicorn app.main:app --reload --port 8000
   ```
4. **Frontend**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
5. **Run Tests**
   ```bash
   cd backend
   pytest -v
   ```
6. **Run Evals (M6 — all 40 intents + Hinglish)**
   ```bash
   cd backend
   python -m scripts.run_evals --limit 40 --include-hinglish --label run1
   ```

---

## Evaluation Results (M6)
*Populate after running `python -m scripts.run_evals` against the extracted dataset with your Gemini key:*

| Run | Model | Intents | Task Success | Constraint Violations | Avg Tool Calls | p50 / p95 Latency | Est. Cost |
|---|---|---|---|---|---|---|---|
| Run 1 (Baseline) | `gemini-2.5-flash` | 40 | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Run 2 (Post-fix) | `gemini-2.5-flash` | 40 | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |

---

## Architecture
See [ARCHITECTURE.md](./ARCHITECTURE.md) for Mermaid diagrams, ER data model, confirmation-ID state machine, Ask-vs-Act policy, and trade-offs.

---

## AI Usage Log
- Architecture planning, boilerplate scaffolding, guardrail sanitizer regexes, React UI components, and pytest suite were co-developed with Antigravity (AI coding assistant).
- All dataset auditing, guardrail rules, `confirmation_id` transactions, `/mcp` routing, eval runs, and deployment configurations were reviewed and verified before submission.
