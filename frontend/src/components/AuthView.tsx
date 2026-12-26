import React, { useState } from "react";
import { Sparkles, ShieldCheck, Utensils, ArrowRight, Loader2 } from "lucide-react";
import type { DietType, User } from "../types";
import { api, setStoredToken } from "../services/api";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS: { value: DietType; label: string }[] = [
  { value: "veg", label: "Vegetarian" },
  { value: "jain", label: "Jain" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "nonveg", label: "Non-Veg" },
];
const ALLERGENS = ["peanut", "dairy", "gluten", "soy", "egg", "shellfish", "tree_nut"];

interface Props {
  onAuthenticated: (user: User) => void;
}

export const AuthView: React.FC<Props> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [address, setAddress] = useState("MG Road, Indiranagar");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState<string[]>(["peanut"]);
  const [budget, setBudget] = useState(500);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleAllergen = (a: string) =>
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "login") {
        const res = await api.login(email, password);
        setStoredToken(res.token);
        onAuthenticated(res.user);
      } else {
        const res = await api.register({
          name,
          email,
          password,
          city,
          delivery_address: address,
          diet,
          allergens,
          default_budget: budget,
        });
        setStoredToken(res.token);
        onAuthenticated(res.user);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleQuickDemo = async () => {
    setError(null);
    setLoading(true);
    try {
      const { token } = await api.evalToken({ diet, allergens, city, budget });
      setStoredToken(token);
      const profile = await api.getProfile();
      onAuthenticated(profile);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start demo session");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Left hero */}
      <div className="hidden lg:flex flex-col justify-between bg-gradient-to-br from-slate-950 via-slate-900 to-brand-950 p-12 text-white relative overflow-hidden">
        <div className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-brand-500/20 blur-3xl" />
        <div className="absolute -left-16 bottom-12 h-72 w-72 rounded-full bg-amber-500/10 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500 shadow-lg shadow-brand-500/30">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <div>
            <span className="text-xl font-extrabold tracking-tight">Twiggy</span>
            <span className="ml-1.5 rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-semibold text-brand-300 border border-white/10">
              + Genie AI
            </span>
          </div>
        </div>

        <div className="relative space-y-6 max-w-md">
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight">
            Order smarter, safer, and faster with <span className="text-brand-400">MCP-powered AI</span>.
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed">
            Tell Genie what you're craving in natural language. Every search, dietary check, allergen exclusion,
            cart mutation, order preview, and confirmation runs through our authenticated remote MCP server.
          </p>
          <div className="grid gap-3 pt-2">
            {[
              { icon: ShieldCheck, text: "Code-level allergen, diet, budget & prompt-injection guardrails" },
              { icon: Utensils, text: "120 restaurants & 3,000 real dishes across 6 Indian cities" },
              { icon: Sparkles, text: "Single-use confirmation IDs & live order lifecycle simulator" },
            ].map(({ icon: Icon, text }) => (
              <div key={text} className="flex items-center gap-3 text-xs text-slate-200">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10 border border-white/10 shrink-0">
                  <Icon className="h-4 w-4 text-brand-400" />
                </div>
                <span>{text}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-xs text-slate-400">
          Remote MCP endpoint: <code className="text-brand-300">POST /mcp</code> · Streamable HTTP + Bearer JWT
        </p>
      </div>

      {/* Right form */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="flex lg:hidden items-center gap-2.5 justify-center">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500">
              <Sparkles className="h-4 w-4 text-white" />
            </div>
            <span className="text-xl font-extrabold text-slate-900">Twiggy + Genie</span>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm space-y-5">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">
                {mode === "login" ? "Welcome back" : "Create your account"}
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                {mode === "login"
                  ? "Sign in to chat with Genie and manage your orders."
                  : "Set your dietary & allergen preferences for safe ordering."}
              </p>
            </div>

            <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-semibold">
              <button
                type="button"
                onClick={() => { setMode("login"); setError(null); }}
                className={`rounded-lg py-2 transition ${mode === "login" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode("register"); setError(null); }}
                className={`rounded-lg py-2 transition ${mode === "register" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`}
              >
                Create Account
              </button>
            </div>

            {error && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {mode === "register" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
                  <input
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Priya Sharma"
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                <input
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
                <input
                  required
                  type="password"
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                />
              </div>

              {mode === "register" && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">City</label>
                      <select
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white focus:border-brand-500 focus:outline-none"
                      >
                        {CITIES.map((c) => <option key={c}>{c}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Diet</label>
                      <select
                        value={diet}
                        onChange={(e) => setDiet(e.target.value as DietType)}
                        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white focus:border-brand-500 focus:outline-none"
                      >
                        {DIETS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
                      </select>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Delivery Address</label>
                      <input
                        value={address}
                        onChange={(e) => setAddress(e.target.value)}
                        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Budget (₹)</label>
                      <input
                        type="number"
                        min={100}
                        value={budget}
                        onChange={(e) => setBudget(Number(e.target.value))}
                        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1.5">Allergens to Exclude</label>
                    <div className="flex flex-wrap gap-1.5">
                      {ALLERGENS.map((a) => (
                        <button
                          key={a}
                          type="button"
                          onClick={() => toggleAllergen(a)}
                          className={`rounded-full px-2.5 py-1 text-[11px] font-medium border transition ${
                            allergens.includes(a)
                              ? "border-rose-300 bg-rose-50 text-rose-700"
                              : "border-slate-200 bg-slate-50 text-slate-600"
                          }`}
                        >
                          {a.replace("_", " ")}
                        </button>
                      ))}
                    </div>
                  </div>
                </>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 shadow-sm transition disabled:opacity-60"
              >
                {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                {mode === "login" ? "Sign In" : "Create Account"}
                {!loading && <ArrowRight className="h-4 w-4" />}
              </button>
            </form>

            <div className="relative flex py-1 items-center">
              <div className="flex-grow border-t border-slate-200" />
              <span className="shrink mx-3 text-[11px] font-medium text-slate-400">OR INSTANT SANDBOX</span>
              <div className="flex-grow border-t border-slate-200" />
            </div>

            <button
              type="button"
              disabled={loading}
              onClick={handleQuickDemo}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-50 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 transition disabled:opacity-60"
            >
              <Sparkles className="h-3.5 w-3.5 text-brand-500" />
              Continue as Fresh Eval User ({city} · {diet})
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
