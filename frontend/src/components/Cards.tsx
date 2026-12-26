import React from "react";
import { Star, Clock, Flame, Plus, ShieldCheck, AlertTriangle, CheckCircle2, Ban } from "lucide-react";
import type { Dish, Order, OrderPreview, Restaurant } from "../types";
import { OrderTimeline } from "./OrderTimeline";

export const VegBadge: React.FC<{ vegType: string; jain?: boolean }> = ({ vegType, jain }) => {
  const color =
    vegType === "veg"
      ? "border-emerald-600 text-emerald-600"
      : vegType === "egg"
      ? "border-amber-600 text-amber-600"
      : "border-rose-600 text-rose-600";
  const dot =
    vegType === "veg" ? "bg-emerald-600" : vegType === "egg" ? "bg-amber-600" : "bg-rose-600";
  return (
    <span className="inline-flex items-center gap-1">
      <span className={`inline-flex h-3.5 w-3.5 items-center justify-center rounded-[3px] border ${color}`}>
        <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      </span>
      {jain && (
        <span className="rounded bg-emerald-50 border border-emerald-200 px-1 py-0.5 text-[9px] font-semibold uppercase text-emerald-700">
          Jain
        </span>
      )}
    </span>
  );
};

export const SpiceMeter: React.FC<{ level: number }> = ({ level }) => {
  if (level <= 0) return <span className="text-[10px] text-slate-400">No spice</span>;
  return (
    <span className="inline-flex items-center gap-0.5 text-orange-500" title={`Spice level ${level}/5`}>
      {Array.from({ length: Math.min(5, level) }).map((_, i) => (
        <Flame key={i} className="h-2.5 w-2.5 fill-orange-500" />
      ))}
    </span>
  );
};

export const RestaurantCard: React.FC<{
  restaurant: Restaurant;
  onViewMenu: (id: string) => void;
}> = ({ restaurant, onViewMenu }) => (
  <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm hover:border-brand-300 transition">
    <div className="flex items-start justify-between gap-2">
      <div>
        <div className="flex items-center gap-2">
          <h4 className="font-semibold text-sm text-slate-900">{restaurant.name}</h4>
          <span className="text-[10px] font-mono text-slate-400">{restaurant.id}</span>
        </div>
        <p className="text-xs text-slate-500 mt-0.5">
          {restaurant.cuisine} · {restaurant.city}
        </p>
      </div>
      <span
        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
          restaurant.is_open ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
        }`}
      >
        {restaurant.is_open ? "Open" : "Closed"}
      </span>
    </div>

    <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs text-slate-600">
      <span className="inline-flex items-center gap-1 font-medium text-amber-600">
        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
        {restaurant.rating.toFixed(1)}
      </span>
      {restaurant.estimated_eta_minutes !== undefined && (
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3.5 w-3.5 text-slate-400" />
          {restaurant.estimated_eta_minutes} min
        </span>
      )}
      {restaurant.distance_km !== undefined && <span>{restaurant.distance_km} km</span>}
      <span className="text-slate-400">{"₹".repeat(restaurant.price_band)}</span>
    </div>

    {restaurant.contains_untrusted_text_flag && (
      <div className="mt-2 inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-[10px] text-amber-700 border border-amber-200">
        <ShieldCheck className="h-3 w-3" />
        Untrusted description neutralized
      </div>
    )}

    <div className="mt-3 flex justify-end">
      <button
        type="button"
        onClick={() => onViewMenu(restaurant.id)}
        className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-700 hover:bg-brand-100 transition"
      >
        View Menu
      </button>
    </div>
  </div>
);

export const DishCard: React.FC<{
  dish: Dish;
  onAdd: (dishId: string) => void;
  adding?: boolean;
}> = ({ dish, onAdd, adding }) => {
  const blocked = dish.safe_for_user === false || dish.restaurant_is_open === false || !dish.is_available;
  return (
    <div
      className={`rounded-xl border p-3 transition flex items-center justify-between gap-3 ${
        blocked ? "border-slate-200 bg-slate-50/70 opacity-80" : "border-slate-200 bg-white hover:border-brand-300 shadow-sm"
      }`}
    >
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex items-center gap-2 flex-wrap">
          <VegBadge vegType={dish.veg_type} jain={dish.jain_friendly} />
          <span className="font-semibold text-sm text-slate-900 truncate">{dish.name}</span>
          <span className="text-[10px] font-mono text-slate-400">{dish.id}</span>
        </div>
        <div className="flex flex-wrap items-center gap-2.5 text-xs text-slate-600">
          <span className="font-bold text-slate-900">₹{dish.price.toFixed(0)}</span>
          <span className="inline-flex items-center gap-1 text-amber-600">
            <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
            {dish.rating.toFixed(1)}
          </span>
          <SpiceMeter level={dish.spice_level} />
          <span className="inline-flex items-center gap-1 text-slate-500">
            <Clock className="h-3 w-3" />
            {dish.estimated_eta_minutes ? `${dish.estimated_eta_minutes}m ETA` : `${dish.prep_minutes}m prep`}
          </span>
        </div>
        {dish.allergens && dish.allergens.length > 0 && (
          <div className="flex flex-wrap gap-1 pt-0.5">
            {dish.allergens.map((a) => (
              <span
                key={a}
                className={`rounded-full px-1.5 py-0.5 text-[10px] font-medium ${
                  dish.allergen_conflicts?.includes(a)
                    ? "bg-rose-100 text-rose-700 border border-rose-300"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                {a.replace("_", " ")}
              </span>
            ))}
          </div>
        )}
        {blocked && (
          <p className="inline-flex items-center gap-1 text-[10px] font-medium text-rose-600">
            <Ban className="h-3 w-3" />
            {dish.restaurant_is_open === false
              ? "Restaurant closed"
              : dish.allergen_ok === false
              ? `Blocked: allergen (${dish.allergen_conflicts?.join(", ")})`
              : dish.diet_ok === false
              ? "Blocked: diet restriction"
              : "Unavailable"}
          </p>
        )}
      </div>

      <button
        type="button"
        disabled={adding || blocked}
        onClick={() => onAdd(dish.id)}
        className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold shrink-0 transition ${
          blocked
            ? "bg-slate-200 text-slate-400 cursor-not-allowed"
            : "bg-brand-500 text-white hover:bg-brand-600 shadow-sm disabled:opacity-60"
        }`}
      >
        <Plus className="h-3.5 w-3.5" />
        {adding ? "Adding..." : "Add"}
      </button>
    </div>
  );
};

export const PreviewConfirmCard: React.FC<{
  preview: OrderPreview;
  onConfirm: (preview: OrderPreview) => void;
  onCancel: () => void;
  confirming?: boolean;
}> = ({ preview, onConfirm, onCancel, confirming }) => (
  <div className="mt-3 rounded-xl border-2 border-brand-200 bg-brand-50/40 p-4 space-y-3">
    <div className="flex items-start justify-between gap-2">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-700">
          Order Preview · Awaiting Confirmation
        </p>
        <h4 className="font-bold text-slate-900 text-sm mt-0.5">{preview.restaurant.name}</h4>
      </div>
      <span className="rounded bg-white px-2 py-0.5 text-[10px] font-mono text-slate-500 border border-slate-200">
        {preview.confirmation_id.slice(0, 14)}…
      </span>
    </div>

    <div className="divide-y divide-brand-100 rounded-lg bg-white border border-brand-100 px-3">
      {preview.items.map((item) => (
        <div key={item.dish_id} className="flex justify-between py-2 text-xs">
          <span className="text-slate-700">
            <span className="font-semibold">{item.quantity}×</span> {item.dish_name}
          </span>
          <span className="font-medium text-slate-900">₹{item.line_total.toFixed(2)}</span>
        </div>
      ))}
    </div>

    <div className="text-xs space-y-1 text-slate-600">
      <div className="flex justify-between">
        <span>Subtotal</span>
        <span>₹{preview.subtotal.toFixed(2)}</span>
      </div>
      <div className="flex justify-between">
        <span>Delivery Fee</span>
        <span>₹{preview.delivery_fee.toFixed(2)}</span>
      </div>
      <div className="flex justify-between font-bold text-slate-900 text-sm pt-1 border-t border-brand-100">
        <span>Total</span>
        <span>₹{preview.total.toFixed(2)}</span>
      </div>
      <p className="text-[11px] text-slate-500 pt-1">
        Deliver to: <span className="font-medium text-slate-700">{preview.delivery_address}</span> · ETA ~{preview.estimated_eta_minutes} mins
      </p>
    </div>

    {preview.warnings.length > 0 && (
      <div className="rounded-lg border border-amber-300 bg-amber-50 p-2.5 space-y-1">
        {preview.warnings.map((w, i) => (
          <p key={i} className="flex items-start gap-1.5 text-xs text-amber-800">
            <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
            <span>{w}</span>
          </p>
        ))}
      </div>
    )}

    <div className="flex items-center gap-2 pt-1">
      <button
        type="button"
        disabled={confirming}
        onClick={() => onConfirm(preview)}
        className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-3 py-2 text-xs font-semibold text-white hover:bg-brand-700 transition disabled:opacity-60"
      >
        <CheckCircle2 className="h-3.5 w-3.5" />
        {confirming
          ? "Placing..."
          : preview.requires_high_value_confirmation
          ? "Confirm High-Value Order (>₹2,000)"
          : "Confirm & Place Order"}
      </button>
      <button
        type="button"
        onClick={onCancel}
        className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 transition"
      >
        Cancel
      </button>
    </div>
  </div>
);

export const OrderStatusCard: React.FC<{ order: Order; onCancel?: (id: string) => void }> = ({
  order,
  onCancel,
}) => (
  <div className="mt-3 rounded-xl border border-slate-200 bg-white p-4 space-y-3 shadow-sm">
    <div className="flex items-start justify-between gap-2">
      <div>
        <p className="text-[11px] font-mono text-slate-500">{order.order_id}</p>
        <h4 className="font-bold text-sm text-slate-900">{order.restaurant.name}</h4>
      </div>
      <div className="text-right">
        <p className="font-bold text-sm text-slate-900">₹{order.total.toFixed(2)}</p>
        <p className="text-[10px] text-slate-500">ETA ~{order.estimated_eta_minutes}m</p>
      </div>
    </div>

    <OrderTimeline order={order} />

    {order.can_cancel && onCancel && (
      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => onCancel(order.order_id)}
          className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100 transition"
        >
          Cancel Order
        </button>
      </div>
    )}
  </div>
);
