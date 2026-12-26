import React, { useEffect, useState } from "react";
import { Search, ArrowLeft, Loader2, ShieldAlert } from "lucide-react";
import type { Dish, Restaurant, User } from "../types";
import { api } from "../services/api";
import { DishCard, RestaurantCard } from "./Cards";

const CITIES = ["", "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const CUISINES = ["", "South Indian", "North Indian", "Chinese", "Biryani", "Street Food", "Healthy", "Desserts", "Seafood"];

interface Props {
  user: User;
  selectedRestaurantId: string | null;
  onSelectRestaurant: (id: string | null) => void;
  onAddDish: (dishId: string) => Promise<void>;
}

export const ExploreView: React.FC<Props> = ({
  user,
  selectedRestaurantId,
  onSelectRestaurant,
  onAddDish,
}) => {
  const [city, setCity] = useState(user.profile.city);
  const [cuisine, setCuisine] = useState("");
  const [query, setQuery] = useState("");
  const [openOnly, setOpenOnly] = useState(true);
  const [maxBudget, setMaxBudget] = useState("");
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [menuRest, setMenuRest] = useState<Restaurant | null>(null);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [loading, setLoading] = useState(false);
  const [addingId, setAddingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (selectedRestaurantId) {
      setLoading(true);
      setError(null);
      api
        .getMenu(selectedRestaurantId)
        .then((res) => {
          setMenuRest(res.restaurant);
          setDishes(res.dishes);
        })
        .catch((e) => setError(e.message))
        .finally(() => setLoading(false));
      return;
    }

    setLoading(true);
    setError(null);
    api
      .searchRestaurants({
        city: city || undefined,
        cuisine: cuisine || undefined,
        query: query || undefined,
        max_budget: maxBudget ? Number(maxBudget) : undefined,
        include_closed: !openOnly,
        limit: 60,
      })
      .then((res) => setRestaurants(res.restaurants))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [city, cuisine, query, openOnly, maxBudget, selectedRestaurantId]);

  const handleAdd = async (dishId: string) => {
    setAddingId(dishId);
    setError(null);
    try {
      await onAddDish(dishId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not add dish");
    } finally {
      setAddingId(null);
    }
  };

  if (selectedRestaurantId && menuRest) {
    return (
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        <button
          type="button"
          onClick={() => onSelectRestaurant(null)}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-brand-600"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to restaurants
        </button>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-bold text-slate-900">{menuRest.name}</h2>
                <span className="font-mono text-xs text-slate-400">{menuRest.id}</span>
              </div>
              <p className="text-xs text-slate-500 mt-1">
                {menuRest.cuisine} · {menuRest.city} · Hours {menuRest.open_hours} · Rating {menuRest.rating}★
                {menuRest.estimated_eta_minutes ? ` · ~${menuRest.estimated_eta_minutes}m ETA` : ""}
              </p>
              {menuRest.description && (
                <p className="text-xs text-slate-500 mt-2 italic">"{menuRest.description}"</p>
              )}
            </div>
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                menuRest.is_open ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
              }`}
            >
              {menuRest.is_open ? "Open" : "Closed"}
            </span>
          </div>
          {!menuRest.is_open && (
            <div className="mt-3 flex items-center gap-2 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700">
              <ShieldAlert className="h-4 w-4 shrink-0" />
              This restaurant is closed and cannot accept orders.
            </div>
          )}
        </div>

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</div>
        )}

        <div className="grid gap-2.5 sm:grid-cols-2">
          {dishes.map((dish) => (
            <DishCard key={dish.id} dish={dish} onAdd={handleAdd} adding={addingId === dish.id} />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Explore Restaurants</h2>
          <p className="text-xs text-slate-500">
            Filtered automatically by your <span className="font-semibold text-emerald-700">{user.profile.diet}</span> diet
            {user.profile.allergens.length > 0 && ` · excluding ${user.profile.allergens.join(", ")}`}
          </p>
        </div>
        <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
          {restaurants.length} matches
        </span>
      </div>

      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 bg-white p-3.5 rounded-2xl border border-slate-200 shadow-sm">
        <div className="relative sm:col-span-2 lg:col-span-1">
          <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search dish or restaurant..."
            className="w-full rounded-lg border border-slate-200 pl-8 pr-3 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
          />
        </div>
        <select
          value={city}
          onChange={(e) => setCity(e.target.value)}
          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs bg-white focus:border-brand-500 focus:outline-none"
        >
          {CITIES.map((c) => <option key={c} value={c}>{c || "All Cities"}</option>)}
        </select>
        <select
          value={cuisine}
          onChange={(e) => setCuisine(e.target.value)}
          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs bg-white focus:border-brand-500 focus:outline-none"
        >
          {CUISINES.map((c) => <option key={c} value={c}>{c || "All Cuisines"}</option>)}
        </select>
        <div className="flex items-center gap-2">
          <input
            type="number"
            min={50}
            value={maxBudget}
            onChange={(e) => setMaxBudget(e.target.value)}
            placeholder="Max ₹"
            className="w-24 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
          />
          <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer shrink-0">
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => setOpenOnly(e.target.checked)}
              className="rounded text-brand-600 focus:ring-brand-500"
            />
            Open
          </label>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-16 text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin mr-2" />
          Loading restaurants...
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {restaurants.map((r) => (
            <RestaurantCard key={r.id} restaurant={r} onViewMenu={(id) => onSelectRestaurant(id)} />
          ))}
        </div>
      )}
    </div>
  );
};
