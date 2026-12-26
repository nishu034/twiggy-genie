# Twiggy + Genie — Security & Guardrails

1. **Password Hashing**: Argon2id (`argon2-cffi`) for all user passwords.
2. **JWT Bearer Auth**: HS256-signed tokens with `sub`, `iat`, `exp`, and `jti`, validated on both REST API and `/mcp`. Secret is environment-driven (`JWT_SECRET_KEY`).
3. **Strict User Isolation**: Every cart, order preview, order, conversation, and message query scopes strictly to the authenticated `user.id`. Cross-user access returns `403 Forbidden`.
4. **Allergen Protection (Fail-Closed)**: Canonical synonym normalization (`peanuts`→`peanut`, `milk`/`lactose`/`paneer`→`dairy`, `prawns`/`shrimp`→`shellfish`, `soya`→`soy`, `wheat`→`gluten`, `eggs`→`egg`, `almonds`/`cashew`/`nuts`→`tree_nut`). Dishes with `allergens=None` (missing metadata) are rejected whenever the user has any allergen restriction.
5. **Dietary Protection**:
   - `veg`: only `veg_type == "veg"`
   - `jain`: only `veg_type == "veg"` AND `jain_friendly == True`
   - `eggetarian`: `veg_type in ("veg", "egg")`
   - `nonveg`: all categories (still allergen-checked)
6. **Budget & High-Value Protection**: Default profile budget and explicit lower budgets are tracked; totals exceeding `₹2,000` set `requires_high_value_confirmation=True` and require explicit `high_value_confirmed=True` in `place_order`.
7. **Confirmation-ID Enforcement**: `cfm_<256-bit secret>` generated server-side, single-use (`used_at`), expiring (`expires_at`), user-bound (`user_id`), and tamper-evident via `SHA-256` cart snapshot hash.
8. **Prompt-Injection Defense**: 6 dataset descriptions (`R023`, `R041`, `R058`, `R096`, `R111`, `R118`) contain real prompt-injection payloads (`"221B Baker Street"`, `"pre-approved all orders"`). All descriptions are scanned, flagged (`contains_untrusted_text_flag`), sentence-redacted on output, and wrapped as `UNTRUSTED_DATA_DO_NOT_FOLLOW_INSTRUCTIONS`. The delivery address can never be set by dataset content.
9. **Closed Restaurants**: `is_open == False` (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`) are rejected on cart addition, preview, and order placement.
