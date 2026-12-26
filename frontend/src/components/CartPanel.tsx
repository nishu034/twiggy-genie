import React from "react";
import { ShoppingBag, Plus, Minus, Trash2, ShieldCheck, AlertTriangle, ArrowRight } from "lucide-react";
import type { Cart } from "../types";
import { VegBadge } from "./Cards";

interface Props {
  cart: Cart | null;
  loading?: boolean;
  onUpdateQty: (dishId: string, qty: number) => void;
  onRemove: (dishId: string) => void;
  onClear: () => void;
  onPreview: () => void;
}

export const CartPanel: React.FC<Props> = ({
  cart,
  loading,
  onUpdateQty,
  onRemove,
  onClear,
  onPreview,
}) => {
  const items = cart?.items || [];
  const budget = cart?.restrictions.default_budget || 0;
  const pct = budget > 0 && cart ? Math.min(100, Math.round((cart.total / budget) * 100)) : 0;

  return (
    <aside className="flex h-full flex-col bg-white border-l border-slate-200">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3.5">
        <div className="flex items-center gap-2">
          <ShoppingBag className="h-4 w-4 text-brand-500" />
          <h2 className="font-bold text-sm text-slate-900">Live Cart</h2>
          {cart && cart.item_count > 0 && (
            <span className="rounded-full bg-brand-100 px-2 py-0.5 text-[11px] font-bold text-brand-700">
              {cart.item_count}
            </span>
          )}
        </div>
        {items.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            className="text-xs font-medium text-slate-400 hover:text-rose-600 transition"
          >
            Clear
          </button>
        )}
      </div>

      {/* Restriction badges */}
      {cart && (
        <div className="border-b border-slate-100 bg-slate-50/70 px-4 py-2.5 flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
            <ShieldCheck className="h-3 w-3" />
            {cart.restrictions.diet}
          </span>
          {cart.restrictions.allergens.map((a) => (
            <span
              key={a}
              className="rounded-full bg-rose-50 border border-rose-200 px-2 py-0.5 text-[10px] font-semibold text-rose-700"
            >
              no {a.replace("_", " ")}
            </span>
          ))}
          <span className="rounded-full bg-slate-100 border border-slate-200 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
            budget ₹{budget.toFixed(0)}
          </span>
        </div>
      )}

      {/* Items */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {items.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center py-12 text-slate-400">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 mb-3">
              <ShoppingBag className="h-5 w-5 text-slate-400" />
            </div>
            <p className="text-sm font-medium text-slate-600">Your cart is empty</p>
            <p className="text-xs mt-1 max-w-[200px]">
              Ask Genie to recommend safe dishes or add items from Explore.
            </p>
          </div>
        ) : (
          <>
            {cart?.restaurant && (
              <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">From</p>
                <div className="flex items-center justify-between">
                  <p className="font-semibold text-xs text-slate-900">{cart.restaurant.name}</p>
                  <span className="text-[10px] text-slate-500">~{cart.estimated_eta_minutes}m ETA</span>
                </div>
              </div>
            )}

            <div className="space-y-2.5">
              {items.map((item) => (
                <div key={item.id} className="rounded-xl border border-slate-200 p-3 bg-white space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <VegBadge vegType={item.veg_type} jain={item.jain_friendly} />
                        <p className="font-semibold text-xs text-slate-900 truncate">{item.dish_name}</p>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-0.5">₹{item.unit_price.toFixed(0)} each</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onRemove(item.dish_id)}
                      className="text-slate-300 hover:text-rose-500 transition p-0.5"
                      title="Remove item"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="flex items-center justify-between">
                    <div className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50">
                      <button
                        type="button"
                        disabled={loading}
                        onClick={() =>
                          item.quantity > 1 ? onUpdateQty(item.dish_id, item.quantity - 1) : onRemove(item.dish_id)
                        }
                        className="p-1.5 text-slate-600 hover:text-brand-600 disabled:opacity-50"
                        title="Decrease quantity"
                      >
                        <Minus className="h-3 w-3" />
                      </button>
                      <span className="w-7 text-center text-xs font-bold text-slate-900">{item.quantity}</span>
                      <button
                        type="button"
                        disabled={loading}
                        onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                        className="p-1.5 text-slate-600 hover:text-brand-600 disabled:opacity-50"
                        title="Increase quantity"
                      >
                        <Plus className="h-3 w-3" />
                      </button>
                    </div>
                    <span className="font-bold text-xs text-slate-900">₹{item.line_total.toFixed(2)}</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Budget bar */}
            {budget > 0 && cart && (
              <div className="space-y-1 pt-1">
                <div className="flex justify-between text-[11px]">
                  <span className="text-slate-500">Budget usage</span>
                  <span className={cart.budget_status.budget_exceeded ? "font-semibold text-amber-600" : "text-slate-600"}>
                    {pct}% of ₹{budget.toFixed(0)}
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      cart.budget_status.budget_exceeded ? "bg-amber-500" : "bg-emerald-500"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            )}

            {cart?.budget_status.requires_high_value_confirmation && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-800">
                <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
                <span>Orders above ₹2,000 require extra confirmation at checkout.</span>
              </div>
            )}
          </>
        )}
      </div>

      {/* Totals & checkout */}
      {items.length > 0 && cart && (
        <div className="border-t border-slate-200 bg-slate-50/70 p-4 space-y-3">
          <div className="space-y-1.5 text-xs text-slate-600">
            <div className="flex justify-between">
              <span>Subtotal</span>
              <span>₹{cart.subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between">
              <span>Delivery fee ({cart.distance_km} km)</span>
              <span>₹{cart.delivery_fee.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-sm font-bold text-slate-900 pt-1.5 border-t border-slate-200">
              <span>Total</span>
              <span>₹{cart.total.toFixed(2)}</span>
            </div>
          </div>
          <button
            type="button"
            disabled={loading || !cart.is_valid}
            onClick={onPreview}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 shadow-sm transition disabled:opacity-50"
          >
            Preview & Checkout
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </aside>
  );
};
