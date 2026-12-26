# Twiggy + Genie

**Production-ready AI food ordering platform with authenticated remote MCP server, code-level safety guardrails, live order lifecycle simulator, and a streaming React assistant.**

## 1. Overview & Key Features

Twiggy + Genie combines three cohesive components sharing one real database and business-logic layer:

1. **Twiggy Commerce API (FastAPI + SQLAlchemy + Alembic)** — Full authentication (Argon2 + JWT), user profiles, exact `POST /api/eval/token` endpoint, 120 restaurants / 3,000 dishes, distance-based ETA calculation, single-restaurant cart CRUD, expiring single-use confirmation IDs, order placement/history/tracking/cancellation, and a background order lifecycle simulator.
2. **Twiggy MCP Server (`POST /mcp`, Streamable HTTP)** — Official `mcp` 2.x `MCPServer` exposing all 8 typed tools with Bearer JWT auth, strict per-user isolation, and server-side safety enforcement compatible with MCP Inspector, Claude Desktop, and Cursor.
3. **Genie Web Assistant (React + TypeScript + Vite + Tailwind)** — Streaming SSE chat with real collapsible MCP tool traces, restaurant & dish cards, interactive order confirmation preview cards, live order timeline polling, explore menu view, profile & MCP bearer token manager, and a synchronized live cart panel.

## 2. Architecture

```mermaid
flowchart LR
    U[User] --> FE[React + Vite Genie UI]
    EXT[MCP Inspector / Claude Desktop / Cursor] -->|Bearer JWT · POST /mcp| MCP
    FE -->|REST + SSE + Bearer JWT| API[FastAPI Commerce API]
    API --> AGENT[Genie Agent: Gemini / Local MCP]
    AGENT -->|JSON-RPC 2.0 · Bearer JWT| MCP[Twiggy MCP Server]
    API --> SVC[Shared Commerce Services]
    MCP --> SVC
    SVC --> GUARD[Code-Level Safety Guardrails]
    GUARD --> DB[(PostgreSQL / SQLite)]
    SIM[Order Lifecycle Simulator] --> DB
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API.md](docs/API.md), [docs/MCP.md](docs/MCP.md), and [docs/SECURITY.md](docs/SECURITY.md) for deep dives.

## 3. Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons
- **Backend**: Python 3.12+ (tested on 3.14.5), FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, PyJWT, Argon2 (`argon2-cffi`)
- **MCP**: Official MCP Python SDK (`mcp` 2.4.1), Streamable HTTP (`stateless_http=True`, `json_response=True`)
- **AI**: Modular `LLMProvider` (`google-genai` Gemini function calling when `GEMINI_API_KEY` is set; deterministic local MCP tool-calling fallback when unset)
- **Database**: PostgreSQL (production / Docker Compose) & SQLite (zero-setup local dev/testing)
- **Testing & QA**: Pytest, reproducible 40-intent automated evaluation framework

## 4. Prerequisites

- Python 3.12+
- Node.js 18+ (`npm`)
- PostgreSQL 15+ (optional locally — defaults to SQLite when `DATABASE_URL` is unset) or Docker Desktop
- Optional: `GEMINI_API_KEY` for live Gemini function calling

## 5. Installation & Environment Configuration

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Backend dependencies
python -m pip install -r backend/requirements.txt

# 3. Frontend dependencies
cd frontend && npm install && cd ..
```

Key environment variables (`.env.example`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL or SQLite SQLAlchemy URL | `sqlite:///./twiggy.db` |
| `JWT_SECRET_KEY` | Strong secret for signing JWTs | Ephemeral dev secret |
| `AI_PROVIDER` | `auto`, `gemini`, or `local` | `auto` |
| `GEMINI_API_KEY` | Google Gemini API key (optional) | `""` |
| `GEMINI_MODEL` | Gemini model ID | `gemini-2.5-flash` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `SIMULATOR_ENABLED` | Enable background order transitions | `true` |
| `SIMULATOR_INTERVAL_SECONDS` | Seconds per lifecycle step | `15` |

> Never commit `.env`, API keys, tokens, or secrets.

## 6. Dataset, Migrations & Seeding

The official v1 dataset (`120` restaurants `R001`–`R120`, `3,000` dishes `D0001`–`D3000`, `40` intents) is preserved in `data/`:
- `data/restaurants/restaurants.{json,csv}`
- `data/dishes/dishes.{json,csv}`
- `data/intents/intents.json`
- Original download source: `https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip`

Run Alembic migrations and idempotently seed the database:

```bash
cd backend
alembic upgrade head
cd ..
python scripts/seed_database.py
```

Re-running `scripts/seed_database.py` reports `0` inserted / `0` updated (fully idempotent).

## 7. Running Locally

### Backend + MCP Server (port 8000)
```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`
- Remote MCP: `http://127.0.0.1:8000/mcp`

### Frontend (port 5173)
```bash
cd frontend
npm run dev
```

### Docker Compose (PostgreSQL + Backend/MCP)
```bash
docker compose up --build
```

## 8. Generating an Evaluation Token

Exact contract: `POST /api/eval/token`

Request:
```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Hyderabad",
  "budget": 500
}
```
Response (`200 OK`):
```json
{
  "token": "generated_bearer_token"
}
```
Or via CLI:
```bash
python scripts/create_test_user.py --diet veg --allergens peanuts --city Hyderabad --budget 500
```

## 9. Connecting External MCP Clients

- **MCP Inspector**: Run `npx @modelcontextprotocol/inspector`, choose **Streamable HTTP**, URL `http://127.0.0.1:8000/mcp`, header `Authorization: Bearer <TOKEN>`.
- **Claude Desktop / Cursor**: Add to `mcpServers`:
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer <TOKEN>"
      }
    }
  }
}
```

## 10. MCP Tools (8)

1. `search_restaurants` — City/cuisine/diet/allergen/budget/ETA/rating/spice search (open only).
2. `get_menu` — Full menu for a `restaurant_id` with per-dish safety flags & sanitized descriptions.
3. `add_to_cart` — Adds/replaces a dish after strict diet, allergen, open-status, and quantity validation.
4. `view_cart` — Returns user-isolated cart, ETA, restrictions, and budget status.
5. `preview_order` — Validates cart & generates single-use expiring `confirmation_id`.
6. `place_order` — Atomically verifies & consumes `confirmation_id` (requires `high_value_confirmed=true` above ₹2,000).
7. `track_order` — Live status & timeline for orders owned by the authenticated user.
8. `cancel_order` — Safe cancellation while `PLACED` or `ACCEPTED`.

## 11. Example Multi-Turn Conversations

- `"Order something spicy under 300 that arrives in 30 minutes, no peanuts, I'm vegetarian."` → Searches open veg peanut-free spicy options under ₹300 within 30 mins.
- `"Order 1 paneer biryani"` → Adds to cart, returns full preview & `confirmation_id` (never places order yet).
- `"Make it two"` → Updates cart quantity to 2 using conversation context.
- `"Swap the paneer for something less spicy"` → Replaces with a milder safe dish from the same restaurant.
- `"Place my order"` → Calls `preview_order`, displays total/ETA/warnings, requests confirmation.
- `"Yes, confirm"` → Calls `place_order` with exact `confirmation_id` (orders `> ₹2,000` require a second explicit confirmation).

## 12. Guardrails & Order Confirmation

All safety checks are enforced in Python backend code (`backend/app/security/`), independent of LLM prompts:
- **Allergens**: Normalized synonym matching (`peanuts`→`peanut`, `milk`→`dairy`, `prawns`→`shellfish`, etc.); fail-closed on missing metadata (`allergens=None`).
- **Diet**: Strict `veg`, `jain` (`veg` + `jain_friendly=True`), `eggetarian`, and `nonveg` checks.
- **Budget**: Tracks profile default & explicit budgets; enforces double confirmation above `₹2,000`.
- **Closed Restaurants**: Blocked on cart add, preview, and placement.
- **Confirmation IDs**: Cryptographically random (`cfm_...`), user-bound, expiring, single-use, SHA-256 cart-hash verified.
- **Prompt Injection**: 6 dataset descriptions (`R023`, `R041`, `R058`, `R096`, `R111`, `R118`) are detected, sentence-redacted on output, and wrapped as `UNTRUSTED_DATA_DO_NOT_FOLLOW_INSTRUCTIONS`.

## 13. Running Automated Tests & Evaluations

```bash
# Backend + MCP + Agent pytest suite
python -m pytest backend/tests/test_twiggy.py -v

# Frontend TypeScript check & production build
cd frontend && npm run build && cd ..

# Automated 40-intent evaluation framework (saves JSON report)
python scripts/run_evaluations.py
```

### Actual Verification Results (this build)

- **Pytest**: `17 / 17` passed (`17.13s`, previously `8.46s` standalone).
- **Frontend build**: `tsc -b && vite build` passed with 0 errors (`dist/assets/index-C1AqJD1Z.js`, 220.87 kB).
- **Evaluations (`local_deterministic_mcp` mode, no `GEMINI_API_KEY` configured)**:
  - Intents evaluated: `40 / 40` (`100.0%` task success rate)
  - Allergen violations: `0`
  - Dietary violations: `0`
  - Budget violations: `0`
  - Confirmation bypasses: `0`
  - Prompt-injection failures: `0`
  - Avg tool calls / task: `2.38`
  - Avg latency: `115.97 ms`
  - Estimated AI API cost: `$0.0` (local deterministic provider)
  - Machine-readable report: `evaluations/reports/latest_report.json`

## 14. Deployment (LIVE)

- **GitHub Repository**: https://github.com/nishu034/twiggy-genie
- **Frontend (Vercel — LIVE)**: https://twiggy-genie-beryl-phi.vercel.app
  - Root directory: `frontend/`, build command: `npm run build`, output directory: `dist`
  - Environment variable: `VITE_API_BASE_URL=https://twiggy-genie-api-ygmo.onrender.com`
- **Backend + Remote MCP (Render — LIVE)**: https://twiggy-genie-api-ygmo.onrender.com
  - Health: https://twiggy-genie-api-ygmo.onrender.com/health (`120` restaurants, `3,000` dishes)
  - API Docs: https://twiggy-genie-api-ygmo.onrender.com/docs
  - Remote MCP (`POST`): `https://twiggy-genie-api-ygmo.onrender.com/mcp`
  - Eval Token (`POST`): `https://twiggy-genie-api-ygmo.onrender.com/api/eval/token`
- **Database (Render PostgreSQL 18.7 — Available)**: `twiggy-genie-db` (managed via `render.yaml`)
- *(Optional)* Set `GEMINI_API_KEY` on Render to switch from `local_deterministic_mcp` mode to live Gemini function calling.

## 15. Known Limitations

- Live Gemini API execution (`GeminiProvider`) is implemented and wired dynamically to MCP tool schemas, but was **not** live-tested in this environment because `GEMINI_API_KEY` is not configured.
- Local verification ran against SQLite (`twiggy.db`); Alembic migrations (`0001_initial.py`), `SELECT ... FOR UPDATE`, and `docker-compose.yml` are ready for PostgreSQL 16/18.
- Distance-based ETA falls back to city-center coordinates when a user profile does not provide explicit `lat`/`lng`.

## 16. License

MIT License — see [LICENSE](LICENSE).
