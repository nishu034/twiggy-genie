import React, { useEffect, useState } from "react";
import { Package, RefreshCw, Loader2 } from "lucide-react";
import type { Order } from "../types";
import { api } from "../services/api";
import { OrderStatusCard } from "./Cards";

export const OrdersView: React.FC = () => {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const res = await api.listOrders();
      setOrders(res.orders);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load orders");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const timer = setInterval(() => load(true), 5000);
    return () => clearInterval(timer);
  }, []);

  const handleCancel = async (orderId: string) => {
    try {
      await api.cancelOrder(orderId);
      await load(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to cancel order");
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Your Orders</h2>
          <p className="text-xs text-slate-500">Live updates every 5 seconds via the order lifecycle simulator.</p>
        </div>
        <button
          type="button"
          onClick={() => load()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16 text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin mr-2" />
          Loading orders...
        </div>
      ) : orders.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white py-16 text-center">
          <Package className="h-8 w-8 text-slate-300 mb-2" />
          <p className="font-semibold text-sm text-slate-700">No orders yet</p>
          <p className="text-xs text-slate-400 mt-1">Ask Genie to place an order to see live tracking here.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {orders.map((order) => (
            <div key={order.order_id} className="space-y-1">
              <OrderStatusCard order={order} onCancel={handleCancel} />
              <div className="px-2 text-[11px] text-slate-500">
                Items: {order.items.map((i) => `${i.quantity}× ${i.dish_name}`).join(", ")} · Delivered to {order.delivery_address}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
