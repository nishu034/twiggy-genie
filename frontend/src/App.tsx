import React, { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  MessageSquare,
  Plus,
  Compass,
  Package,
  User as UserIcon,
  LogOut,
  Send,
  ShoppingBag,
  Menu,
  X,
  ShieldCheck,
} from "lucide-react";
import type {
  Cart,
  ChatMessage,
  ConversationSummary,
  HealthStatus,
  OrderPreview,
  User,
} from "./types";
import { api, getStoredToken, setStoredToken } from "./services/api";
import { AuthView } from "./components/AuthView";
import { CartPanel } from "./components/CartPanel";
import { ExploreView } from "./components/ExploreView";
import { OrdersView } from "./components/OrdersView";
import { ProfileView } from "./components/ProfileView";
import { ToolTraceList } from "./components/ToolTraceList";
import { DishCard, OrderStatusCard, PreviewConfirmCard, RestaurantCard } from "./components/Cards";

type Tab = "chat" | "explore" | "orders" | "profile";

const QUICK_PROMPTS = [
  "Order something spicy under 300 that arrives in 30 minutes, no peanuts",
  "Get me a light Jain lunch",
  "Order 10 paneer biryanis for the office",
  "I want prawn curry",
  "Something nice",
];

function renderRichText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) {
      return <strong key={i} className="font-semibold text-slate-900">{p.slice(2, -2)}</strong>;
    }
    if (p.startsWith("`") && p.endsWith("`")) {
      return (
        <code key={i} className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[11px] text-slate-700">
          {p.slice(1, -1)}
        </code>
      );
    }
    return <span key={i}>{p}</span>;
  });
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(true);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [tab, setTab] = useState<Tab>("chat");

  const [cart, setCart] = useState<Cart | null>(null);
  const [cartBusy, setCartBusy] = useState(false);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const [exploreRestId, setExploreRestId] = useState<string | null>(null);
  const [modalPreview, setModalPreview] = useState<OrderPreview | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [toast, setToast] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [cartOpen, setCartOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const showToast = (msg: string, type: "ok" | "err" = "ok") => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 3500);
  };

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
    const token = getStoredToken();
    if (!token) {
      setBooting(false);
      return;
    }
    api
      .getProfile()
      .then((u) => setUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setBooting(false));
  }, []);

  useEffect(() => {
    if (!user) return;
    api.getCart().then(setCart).catch(() => {});
    api.listConversations().then((r) => setConversations(r.conversations)).catch(() => {});
  }, [user]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleLogout = async () => {
    try { await api.logout(); } catch {}
    setStoredToken(null);
    setUser(null);
    setCart(null);
    setMessages([]);
    setConversations([]);
    setActiveConvId(null);
  };

  const refreshCart = async () => {
    const c = await api.getCart();
    setCart(c);
  };

  const refreshConversations = async () => {
    const r = await api.listConversations();
    setConversations(r.conversations);
  };

  const openConversation = async (id: string) => {
    setTab("chat");
    setActiveConvId(id);
    setSidebarOpen(false);
    try {
      const detail = await api.getConversation(id);
      setMessages(
        detail.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          tool_traces: m.tool_traces || [],
          recommended_restaurants: m.metadata_json?.recommended_restaurants || [],
          recommended_dishes: m.metadata_json?.recommended_dishes || [],
          preview: m.metadata_json?.preview || null,
          order: m.metadata_json?.order || null,
          created_at: m.created_at,
        }))
      );
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Failed to load chat", "err");
    }
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setTab("chat");
    setSidebarOpen(false);
  };

  const sendMessage = async (rawText?: string) => {
    const text = (rawText ?? input).trim();
    if (!text || sending) return;
    setInput("");
    setTab("chat");
    setSending(true);

    const userMsgId = `u-${Date.now()}`;
    const assistantMsgId = `a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", content: text },
      { id: assistantMsgId, role: "assistant", content: "", tool_traces: [], streaming: true },
    ]);

    await api.streamChat(text, activeConvId, {
      onConversation: (id) => setActiveConvId(id),
      onToolTrace: (trace) =>
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId ? { ...m, tool_traces: [...(m.tool_traces || []), trace] } : m
          )
        ),
      onToken: (piece) =>
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, content: m.content + piece } : m))
        ),
      onRestaurants: (rests) =>
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, recommended_restaurants: rests } : m))
        ),
      onDishes: (dishes) =>
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, recommended_dishes: dishes } : m))
        ),
      onPreview: (preview) =>
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, preview } : m))
        ),
      onOrder: (order) =>
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, order } : m))
        ),
      onCart: (newCart) => setCart(newCart),
      onDone: () => {
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantMsgId ? { ...m, streaming: false } : m))
        );
        setSending(false);
        refreshConversations().catch(() => {});
      },
      onError: (err) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId ? { ...m, content: `Error: ${err}`, streaming: false } : m
          )
        );
        setSending(false);
        showToast(err, "err");
      },
    });
  };

  const handleAddDish = async (dishId: string) => {
    setCartBusy(true);
    try {
      const updated = await api.addToCart(dishId, 1);
      setCart(updated);
      showToast("Added to cart");
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Could not add item";
      showToast(msg, "err");
      throw e;
    } finally {
      setCartBusy(false);
    }
  };

  const handleUpdateQty = async (dishId: string, qty: number) => {
    setCartBusy(true);
    try {
      setCart(await api.updateCartItem(dishId, qty));
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Update failed", "err");
    } finally {
      setCartBusy(false);
    }
  };

  const handleRemoveItem = async (dishId: string) => {
    setCartBusy(true);
    try {
      setCart(await api.removeCartItem(dishId));
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Remove failed", "err");
    } finally {
      setCartBusy(false);
    }
  };

  const handleClearCart = async () => {
    setCartBusy(true);
    try {
      setCart(await api.clearCart());
      showToast("Cart cleared");
    } finally {
      setCartBusy(false);
    }
  };

  const handlePreviewFromCart = async () => {
    try {
      const p = await api.previewOrder();
      setModalPreview(p);
      setCartOpen(false);
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Preview failed", "err");
    }
  };

  const handleConfirmOrder = async (preview: OrderPreview) => {
    if (preview.requires_high_value_confirmation) {
      const ok = window.confirm(
        `This order total (₹${preview.total.toFixed(2)}) exceeds ₹2,000. Do you explicitly confirm placing this high-value order?`
      );
      if (!ok) return;
    }
    setConfirming(true);
    try {
      const order = await api.placeOrder(preview.confirmation_id, preview.requires_high_value_confirmation);
      setModalPreview(null);
      await refreshCart();
      showToast(`Order ${order.order_id} placed!`);
      setTab("orders");
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Could not place order", "err");
    } finally {
      setConfirming(false);
    }
  };

  if (booting) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-500 text-sm">
        Loading Twiggy + Genie...
      </div>
    );
  }

  if (!user) {
    return <AuthView onAuthenticated={setUser} />;
  }

  const navItems: { key: Tab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: "chat", label: "Genie Chat", icon: MessageSquare },
    { key: "explore", label: "Explore Menu", icon: Compass },
    { key: "orders", label: "Orders", icon: Package },
    { key: "profile", label: "Profile & MCP", icon: UserIcon },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {/* Toast */}
      {toast && (
        <div
          className={`fixed top-4 right-4 z-50 rounded-xl px-4 py-2.5 text-xs font-semibold shadow-lg border ${
            toast.type === "ok"
              ? "bg-slate-900 text-white border-slate-800"
              : "bg-rose-600 text-white border-rose-500"
          }`}
        >
          {toast.msg}
        </div>
      )}

      {/* High-value / Cart Preview Modal */}
      {modalPreview && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-5 shadow-2xl">
            <PreviewConfirmCard
              preview={modalPreview}
              onConfirm={handleConfirmOrder}
              onCancel={() => setModalPreview(null)}
              confirming={confirming}
            />
          </div>
        </div>
      )}

      {/* Mobile sidebar backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* LEFT SIDEBAR */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-4 py-4 border-b border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-500 text-white shadow-sm">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <p className="font-extrabold text-sm leading-none text-slate-900">Twiggy</p>
              <p className="text-[10px] font-medium text-brand-600 mt-0.5">
                Genie · {health?.ai_mode === "gemini" ? "Gemini" : "Local MCP"}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden text-slate-400 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-3">
          <button
            type="button"
            onClick={startNewChat}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition"
          >
            <Plus className="h-3.5 w-3.5" />
            New Conversation
          </button>
        </div>

        <nav className="px-2 space-y-0.5">
          {navItems.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => { setTab(key); setSidebarOpen(false); }}
              className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                tab === key
                  ? "bg-brand-50 text-brand-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </nav>

        <div className="mt-4 flex-1 overflow-y-auto px-3 border-t border-slate-100 pt-3">
          <p className="px-1 text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-2">
            Chat History
          </p>
          {conversations.length === 0 ? (
            <p className="px-1 text-[11px] text-slate-400">No conversations yet</p>
          ) : (
            <div className="space-y-1">
              {conversations.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => openConversation(c.id)}
                  className={`w-full text-left rounded-lg px-2.5 py-2 text-xs truncate transition ${
                    activeConvId === c.id && tab === "chat"
                      ? "bg-slate-100 font-semibold text-slate-900"
                      : "text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {c.title}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="border-t border-slate-200 p-3 flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-brand-700 font-bold text-xs shrink-0">
            {user.name.slice(0, 1).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-slate-900 truncate">{user.name}</p>
            <p className="text-[10px] text-slate-500 truncate capitalize">
              {user.profile.city} · {user.profile.diet}
            </p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Logout"
            className="text-slate-400 hover:text-rose-600 transition p-1"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </aside>

      {/* CENTER PANEL */}
      <main className="flex flex-1 flex-col min-w-0">
        {/* Top bar */}
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="font-bold text-sm text-slate-900">
                {tab === "chat"
                  ? "Genie Ordering Assistant"
                  : tab === "explore"
                  ? "Explore Menu"
                  : tab === "orders"
                  ? "Order Tracking"
                  : "Profile & MCP Settings"}
              </h1>
              <p className="text-[11px] text-slate-500 flex items-center gap-1">
                <ShieldCheck className="h-3 w-3 text-emerald-600" />
                {user.profile.diet}
                {user.profile.allergens.length > 0 && ` · no ${user.profile.allergens.join(", ")}`}
                {` · ${user.profile.city} · budget ₹${user.profile.default_budget}`}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setCartOpen(true)}
            className="xl:hidden inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700"
          >
            <ShoppingBag className="h-4 w-4 text-brand-500" />
            <span>{cart?.item_count || 0}</span>
          </button>
        </header>

        {/* Body */}
        {tab === "chat" && (
          <>
            <div className="flex-1 overflow-y-auto px-4 py-5 space-y-5">
              {messages.length === 0 ? (
                <div className="mx-auto max-w-2xl py-10 text-center space-y-6">
                  <div className="inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-orange-600 text-white shadow-lg shadow-brand-500/20">
                    <Sparkles className="h-7 w-7" />
                  </div>
                  <div className="space-y-2">
                    <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                      What are you craving, {user.name.split(" ")[0]}?
                    </h2>
                    <p className="text-sm text-slate-500 max-w-md mx-auto">
                      Every recommendation, cart update, and order goes through our authenticated MCP tools with
                      strict allergen, dietary, and budget guardrails.
                    </p>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2 max-w-xl mx-auto text-left">
                    {QUICK_PROMPTS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => sendMessage(q)}
                        className="rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-xs font-medium text-slate-700 hover:border-brand-300 hover:bg-brand-50/40 transition shadow-sm"
                      >
                        "{q}"
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="mx-auto max-w-3xl space-y-5">
                  {messages.map((m) => (
                    <div
                      key={m.id}
                      className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
                    >
                      {m.role === "user" ? (
                        <div className="max-w-[82%] rounded-2xl rounded-br-sm bg-slate-900 px-4 py-2.5 text-sm text-white shadow-sm">
                          {m.content}
                        </div>
                      ) : (
                        <div className="w-full max-w-[92%] space-y-2">
                          <div className="flex items-start gap-2.5">
                            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-500 text-white mt-0.5">
                              <Sparkles className="h-3.5 w-3.5" />
                            </div>
                            <div className="flex-1 min-w-0 rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-4 shadow-sm">
                              {m.tool_traces && m.tool_traces.length > 0 && (
                                <ToolTraceList traces={m.tool_traces} />
                              )}

                              {m.content ? (
                                <div className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">
                                  {renderRichText(m.content)}
                                </div>
                              ) : m.streaming ? (
                                <div className="flex items-center gap-1 py-1">
                                  <span className="h-1.5 w-1.5 rounded-full bg-brand-500 typing-dot" />
                                  <span className="h-1.5 w-1.5 rounded-full bg-brand-500 typing-dot" />
                                  <span className="h-1.5 w-1.5 rounded-full bg-brand-500 typing-dot" />
                                </div>
                              ) : null}

                              {m.recommended_dishes && m.recommended_dishes.length > 0 && (
                                <div className="mt-3 grid gap-2">
                                  {m.recommended_dishes.slice(0, 4).map((d) => (
                                    <DishCard
                                      key={d.id}
                                      dish={d}
                                      onAdd={(id) => handleAddDish(id).catch(() => {})}
                                    />
                                  ))}
                                </div>
                              )}

                              {m.recommended_restaurants &&
                                m.recommended_restaurants.length > 0 &&
                                (!m.recommended_dishes || m.recommended_dishes.length === 0) && (
                                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                                    {m.recommended_restaurants.slice(0, 4).map((r) => (
                                      <RestaurantCard
                                        key={r.id}
                                        restaurant={r}
                                        onViewMenu={(id) => {
                                          setExploreRestId(id);
                                          setTab("explore");
                                        }}
                                      />
                                    ))}
                                  </div>
                                )}

                              {m.preview && (
                                <PreviewConfirmCard
                                  preview={m.preview}
                                  onConfirm={handleConfirmOrder}
                                  onCancel={() => sendMessage("cancel")}
                                  confirming={confirming}
                                />
                              )}

                              {m.order && (
                                <OrderStatusCard
                                  order={m.order}
                                  onCancel={(id) => sendMessage(`cancel order ${id}`)}
                                />
                              )}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                  <div ref={bottomRef} />
                </div>
              )}
            </div>

            {/* Composer */}
            <div className="border-t border-slate-200 bg-white px-4 py-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  sendMessage();
                }}
                className="mx-auto max-w-3xl flex items-center gap-2"
              >
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={sending}
                  placeholder="Ask Genie: 'spicy veg under ₹300 in 30 mins', 'make it two', 'place my order'..."
                  className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-100 disabled:opacity-60"
                />
                <button
                  type="submit"
                  disabled={sending || !input.trim()}
                  className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 text-white hover:bg-brand-700 shadow-sm transition disabled:opacity-50"
                  title="Send message"
                >
                  <Send className="h-4 w-4" />
                </button>
              </form>
            </div>
          </>
        )}

        {tab === "explore" && (
          <ExploreView
            user={user}
            selectedRestaurantId={exploreRestId}
            onSelectRestaurant={setExploreRestId}
            onAddDish={handleAddDish}
          />
        )}

        {tab === "orders" && <OrdersView />}

        {tab === "profile" && <ProfileView user={user} onUpdated={setUser} />}
      </main>

      {/* RIGHT CART PANEL (Desktop) */}
      <div className="hidden xl:block w-80 shrink-0">
        <CartPanel
          cart={cart}
          loading={cartBusy}
          onUpdateQty={handleUpdateQty}
          onRemove={handleRemoveItem}
          onClear={handleClearCart}
          onPreview={handlePreviewFromCart}
        />
      </div>

      {/* Mobile cart drawer */}
      {cartOpen && (
        <div className="fixed inset-0 z-50 flex justify-end xl:hidden">
          <div className="flex-1 bg-slate-900/40" onClick={() => setCartOpen(false)} />
          <div className="w-80 max-w-[90vw] bg-white h-full shadow-2xl flex flex-col">
            <div className="flex justify-end px-3 pt-2">
              <button type="button" onClick={() => setCartOpen(false)} className="text-slate-400">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 min-h-0">
              <CartPanel
                cart={cart}
                loading={cartBusy}
                onUpdateQty={handleUpdateQty}
                onRemove={handleRemoveItem}
                onClear={handleClearCart}
                onPreview={handlePreviewFromCart}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
