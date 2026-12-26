# Twiggy + Genie — REST API Reference

## Health
- `GET /health` or `GET /api/health` — Returns service status, restaurant/dish counts, AI mode, and MCP endpoint.

## Authentication & Evaluation
- `POST /api/auth/register` — Register user + profile + cart. Returns `{token, token_type, user}`.
- `POST /api/auth/login` — Authenticate with email/password. Returns `{token, token_type, user}`.
- `POST /api/auth/logout` — Stateless logout acknowledgement.
- `GET /api/profile` — Get authenticated user profile & preferences.
- `PUT /api/profile` / `PATCH /api/profile` — Update name, address, city, diet, allergens, default_budget, preferences.

### Automated Evaluation Token Endpoint
`POST /api/eval/token`

Request:
```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Hyderabad",
  "budget": 500
}
```
Supported `diet` values: `veg`, `jain`, `eggetarian`, `nonveg`.

Response (`200 OK`):
```json
{
  "token": "generated_bearer_token"
}
```
Malformed requests (invalid diet, empty city, non-positive budget, non-list allergens) return `422 Unprocessable Entity`.

## Commerce
- `GET /api/restaurants` — Filters: `city`, `cuisine`, `diet`, `allergens` (comma-separated), `max_budget`, `max_eta_minutes`, `min_rating`, `spice_level`, `include_closed`, `query`, `limit`.
- `GET /api/restaurants/{restaurant_id}/menu` — Full restaurant details + all dishes with user safety flags when authenticated.
- `GET /api/dishes/{dish_id}` — Single dish details + restaurant + ETA.

## Cart (Authenticated)
- `GET /api/cart` — Current user's cart with totals, ETA, restrictions, and budget status.
- `POST /api/cart/items` — Body: `{dish_id, quantity, replace_dish_id?}`. Runs all safety guardrails first.
- `PATCH /api/cart/items/{dish_id}` — Body: `{quantity}`. Re-validates diet, allergens, and restaurant open status.
- `DELETE /api/cart/items/{dish_id}` — Remove single item.
- `DELETE /api/cart` — Clear cart.

## Orders (Authenticated)
- `POST /api/orders/preview` — Optional body: `{delivery_address?, explicit_budget?}`. Generates single-use expiring `confirmation_id`.
- `POST /api/orders` — Body: `{confirmation_id, high_value_confirmed?}`. Atomically places order.
- `GET /api/orders` — User's order history.
- `GET /api/orders/{order_id}` — Track order + status timeline.
- `POST /api/orders/{order_id}/cancel` — Cancel if status is `PLACED` or `ACCEPTED`.

## Genie AI Chat (Authenticated)
- `GET /api/conversations` — List user conversations.
- `GET /api/conversations/{conversation_id}` — Load messages and tool traces.
- `POST /api/chat` — Synchronous turn `{message, conversation_id?}`.
- `POST /api/chat/stream` — Server-Sent Events stream emitting `status`, `conversation`, `tool_trace`, `token`, `restaurants`, `dishes`, `preview`, `order`, `cart`, `done`, `error`.
