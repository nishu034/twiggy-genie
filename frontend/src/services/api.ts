import type {
  Cart,
  ConversationSummary,
  DietType,
  Dish,
  HealthStatus,
  Order,
  OrderPreview,
  Restaurant,
  ToolTrace,
  User,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
const TOKEN_KEY = "twiggy_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  code: string;
  constructor(message: string, status: number, code = "ERROR") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    let code = "ERROR";
    try {
      const data = await res.json();
      msg = data.message || data.detail || msg;
      code = data.error || code;
      if (Array.isArray(data.detail)) {
        msg = data.detail.map((d: { msg?: string }) => d.msg || "Invalid input").join("; ");
      }
    } catch {
      // ignore non-JSON
    }
    throw new ApiError(msg, res.status, code);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthStatus>("/health"),

  register: (payload: {
    name: string;
    email: string;
    password: string;
    city: string;
    delivery_address: string;
    diet: DietType;
    allergens: string[];
    default_budget: number;
  }) =>
    request<{ token: string; user: User }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) =>
    request<{ token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  evalToken: (payload: { diet: DietType; allergens: string[]; city: string; budget: number }) =>
    request<{ token: string }>("/api/eval/token", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  logout: () => request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),

  getProfile: () => request<User>("/api/profile"),

  updateProfile: (payload: Partial<{
    name: string;
    delivery_address: string;
    city: string;
    diet: DietType;
    allergens: string[];
    default_budget: number;
    preferred_spice_level: number | null;
    preferred_cuisines: string[];
    max_eta_minutes: number | null;
  }>) =>
    request<User>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  searchRestaurants: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== null) qs.set(k, String(v));
    });
    return request<{ count: number; restaurants: Restaurant[] }>(`/api/restaurants?${qs.toString()}`);
  },

  getMenu: (restaurantId: string) =>
    request<{ restaurant: Restaurant; dish_count: number; dishes: Dish[] }>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu`
    ),

  getCart: () => request<Cart>("/api/cart"),

  addToCart: (dishId: string, quantity = 1, replaceDishId?: string) =>
    request<Cart>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id: dishId, quantity, replace_dish_id: replaceDishId }),
    }),

  updateCartItem: (dishId: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),

  removeCartItem: (dishId: string) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: "DELETE",
    }),

  clearCart: () => request<Cart>("/api/cart", { method: "DELETE" }),

  previewOrder: (deliveryAddress?: string) =>
    request<OrderPreview>("/api/orders/preview", {
      method: "POST",
      body: JSON.stringify(deliveryAddress ? { delivery_address: deliveryAddress } : {}),
    }),

  placeOrder: (confirmationId: string, highValueConfirmed = false) =>
    request<Order>("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        confirmation_id: confirmationId,
        high_value_confirmed: highValueConfirmed,
      }),
    }),

  listOrders: () => request<{ orders: Order[] }>("/api/orders"),

  getOrder: (orderId: string) => request<Order>(`/api/orders/${encodeURIComponent(orderId)}`),

  cancelOrder: (orderId: string) =>
    request<Order>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: "POST",
    }),

  listConversations: () => request<{ conversations: ConversationSummary[] }>("/api/conversations"),

  getConversation: (conversationId: string) =>
    request<{
      id: string;
      title: string;
      messages: Array<{
        id: string;
        role: "user" | "assistant";
        content: string;
        tool_traces?: ToolTrace[];
        metadata_json?: {
          recommended_restaurants?: Restaurant[];
          recommended_dishes?: Dish[];
          preview?: OrderPreview | null;
          order?: Order | null;
        };
        created_at: string;
      }>;
    }>(`/api/conversations/${encodeURIComponent(conversationId)}`),

  async streamChat(
    message: string,
    conversationId: string | null,
    handlers: {
      onConversation?: (id: string) => void;
      onToolTrace?: (trace: ToolTrace) => void;
      onToken?: (text: string) => void;
      onRestaurants?: (rests: Restaurant[]) => void;
      onDishes?: (dishes: Dish[]) => void;
      onPreview?: (preview: OrderPreview) => void;
      onOrder?: (order: Order) => void;
      onCart?: (cart: Cart) => void;
      onDone?: (info: { conversation_id: string; message_id: string; provider: string }) => void;
      onError?: (err: string) => void;
    }
  ): Promise<void> {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, conversation_id: conversationId }),
    });
    if (!res.ok || !res.body) {
      handlers.onError?.(`Chat request failed (${res.status})`);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const chunks = buffer.split("\n\n");
      buffer = chunks.pop() || "";

      for (const chunk of chunks) {
        const lines = chunk.split("\n");
        let eventType = "message";
        let dataStr = "";
        for (const line of lines) {
          if (line.startsWith("event:")) eventType = line.slice(6).trim();
          else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
        }
        if (!dataStr) continue;
        try {
          const data = JSON.parse(dataStr);
          if (eventType === "conversation") handlers.onConversation?.(data.conversation_id);
          else if (eventType === "tool_trace") handlers.onToolTrace?.(data);
          else if (eventType === "token") handlers.onToken?.(data.text);
          else if (eventType === "restaurants") handlers.onRestaurants?.(data.restaurants);
          else if (eventType === "dishes") handlers.onDishes?.(data.dishes);
          else if (eventType === "preview") handlers.onPreview?.(data.preview);
          else if (eventType === "order") handlers.onOrder?.(data.order);
          else if (eventType === "cart") handlers.onCart?.(data.cart);
          else if (eventType === "done") handlers.onDone?.(data);
          else if (eventType === "error") handlers.onError?.(data.message);
        } catch {
          // ignore malformed event chunk
        }
      }
    }
  },
};
