# Twiggy MCP Server Reference

- **Endpoint:** `POST /mcp` (also handles `/mcp/` with no redirect)
- **Transport:** Streamable HTTP (`stateless_http=True`, `json_response=True`)
- **Authentication:** `Authorization: Bearer <jwt>` (token from `/api/auth/login`, `/api/auth/register`, or `/api/eval/token`)
- **Unauthenticated response:** HTTP `401 Unauthorized`

## Exposed Tools (8)

| # | Tool | Required Inputs | Optional Inputs | Safety Enforcement |
|---|------|----------------|-----------------|--------------------|
| 1 | `search_restaurants` | `city` | `cuisine`, `diet`, `allergens`, `max_budget`, `max_eta_minutes`, `min_rating`, `spice_level` | Excludes closed restaurants; merges user profile diet/allergens; marks output as untrusted data |
| 2 | `get_menu` | `restaurant_id` | — | Flags per-dish `safe_for_user`, `diet_ok`, `allergen_ok`, `allergen_conflicts`; sanitizes description |
| 3 | `add_to_cart` | `dish_id` | `quantity` (default 1, range 1–50), `replace_dish_id` | Blocks closed restaurants, diet violations, allergen conflicts, unknown allergen metadata, invalid quantities |
| 4 | `view_cart` | — | — | Returns user-isolated cart, ETA, restrictions, budget status |
| 5 | `preview_order` | — | `delivery_address`, `explicit_budget` | Re-validates all items; creates expiring single-use `confirmation_id`; flags `> ₹2,000` |
| 6 | `place_order` | `confirmation_id` | `high_value_confirmed` (default false) | Single-use, user-bound, unexpired, cart-hash verified, re-validated transactionally |
| 7 | `track_order` | `order_id` | — | Verifies order ownership; returns live timeline & ETA |
| 8 | `cancel_order` | `order_id` | — | Verifies order ownership & cancellable status (`PLACED`/`ACCEPTED`) |

## Example JSON-RPC Requests

### List tools
```bash
curl -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

### Call `get_menu` on `R001`
```bash
curl -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"get_menu","arguments":{"restaurant_id":"R001"}}}'
```

## Connecting External Clients

### MCP Inspector
```bash
npx @modelcontextprotocol/inspector
```
- Transport Type: `Streamable HTTP`
- URL: `http://127.0.0.1:8000/mcp`
- Header: `Authorization: Bearer <TOKEN>`

### Claude Desktop / Cursor (`mcpServers` config)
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
