import React from "react";
import { Check, Clock, MapPin, PackageCheck, Truck, XCircle, ChefHat } from "lucide-react";
import type { Order } from "../types";

const STEPS = [
  { key: "PLACED", label: "Placed", icon: PackageCheck },
  { key: "ACCEPTED", label: "Accepted", icon: Check },
  { key: "PREPARING", label: "Preparing", icon: ChefHat },
  { key: "OUT_FOR_DELIVERY", label: "On the way", icon: Truck },
  { key: "DELIVERED", label: "Delivered", icon: MapPin },
] as const;

export const OrderTimeline: React.FC<{ order: Order }> = ({ order }) => {
  if (order.status === "CANCELLED") {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
        <XCircle className="h-4 w-4 shrink-0" />
        <span className="font-medium">Order Cancelled</span>
        {order.cancelled_at && (
          <span className="ml-auto text-[11px] opacity-80">
            {new Date(order.cancelled_at).toLocaleTimeString()}
          </span>
        )}
      </div>
    );
  }

  const activeIdx = STEPS.findIndex((s) => s.key === order.status);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-1">
        {STEPS.map((step, i) => {
          const done = i <= activeIdx;
          const current = i === activeIdx;
          const Icon = step.icon;
          return (
            <React.Fragment key={step.key}>
              <div className="flex flex-col items-center gap-1 min-w-[54px]">
                <div
                  className={`flex h-7 w-7 items-center justify-center rounded-full border text-xs transition-all ${
                    done
                      ? current
                        ? "border-brand-600 bg-brand-500 text-white shadow-sm ring-4 ring-brand-100"
                        : "border-emerald-600 bg-emerald-600 text-white"
                      : "border-slate-200 bg-slate-50 text-slate-400"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                </div>
                <span
                  className={`text-[10px] font-medium text-center leading-tight ${
                    done ? (current ? "text-brand-700" : "text-emerald-700") : "text-slate-400"
                  }`}
                >
                  {step.label}
                </span>
              </div>
              {i < STEPS.length - 1 && (
                <div
                  className={`h-0.5 flex-1 rounded-full mb-4 ${
                    i < activeIdx ? "bg-emerald-500" : "bg-slate-200"
                  }`}
                />
              )}
            </React.Fragment>
          );
        })}
      </div>

      {order.latest_update && (
        <div className="flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600 border border-slate-100">
          <Clock className="h-3.5 w-3.5 mt-0.5 text-brand-500 shrink-0" />
          <div className="flex-1">
            <span className="font-medium text-slate-800">{order.latest_update.status.replace(/_/g, " ")}:</span>{" "}
            {order.latest_update.note}
          </div>
          <span className="text-[10px] text-slate-400 shrink-0">
            {new Date(order.latest_update.timestamp).toLocaleTimeString()}
          </span>
        </div>
      )}
    </div>
  );
};
