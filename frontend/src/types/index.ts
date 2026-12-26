export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export interface UserProfile {
  delivery_address: string;
  city: string;
  lat?: number | null;
  lng?: number | null;
  diet: DietType;
  allergens: string[];
  default_budget: number;
}

export interface UserPreferences {
  preferred_spice_level?: number | null;
  preferred_cuisines: string[];
  max_eta_minutes?: number | null;
}

export interface User {
  id: string;
  name: string;
  email: string;
  is_eval_user: boolean;
  created_at: string;
  profile: UserProfile;
  preferences?: UserPreferences;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  allergen_metadata_known?: boolean;
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
  restaurant_is_open?: boolean;
  estimated_eta_minutes?: number;
  safe_for_user?: boolean;
  diet_ok?: boolean;
  allergen_ok?: boolean;
  allergen_conflicts?: string[];
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description?: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  distance_km?: number;
  travel_minutes?: number;
  estimated_eta_minutes?: number;
  delivery_fee?: number;
  matching_dish_count?: number;
  sample_dishes?: Dish[];
  contains_untrusted_text_flag?: boolean;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
}

export interface Cart {
  cart_id: string;
  user_id: string;
  restaurant: Restaurant | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  total: number;
  distance_km: number;
  estimated_eta_minutes: number;
  restrictions: {
    diet: string;
    allergens: string[];
    default_budget: number;
  };
  budget_status: {
    effective_budget: number | null;
    budget_exceeded: boolean;
    high_value_threshold: number;
    requires_high_value_confirmation: boolean;
  };
  is_valid: boolean;
  validation_issues: string[];
}

export interface OrderPreview {
  confirmation_id: string;
  status: string;
  restaurant: Restaurant;
  items: Array<{
    dish_id: string;
    dish_name: string;
    veg_type: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }>;
  delivery_address: string;
  subtotal: number;
  delivery_fee: number;
  total: number;
  estimated_eta_minutes: number;
  expires_at: string;
  requires_high_value_confirmation: boolean;
  budget_exceeded: boolean;
  effective_budget: number | null;
  warnings: string[];
  summary: string;
}

export interface OrderTimelineEntry {
  from_status: string | null;
  status: string;
  note: string;
  timestamp: string;
}

export interface Order {
  order_id: string;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  can_cancel: boolean;
  restaurant: Restaurant;
  delivery_address: string;
  items: Array<{
    dish_id: string;
    dish_name: string;
    veg_type: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }>;
  subtotal: number;
  delivery_fee: number;
  total: number;
  estimated_eta_minutes: number;
  placed_at: string;
  updated_at: string;
  delivered_at: string | null;
  cancelled_at: string | null;
  latest_update: OrderTimelineEntry | null;
  timeline: OrderTimelineEntry[];
}

export interface ToolTrace {
  tool: string;
  arguments: Record<string, unknown>;
  status: "completed" | "awaiting_confirmation" | "error";
  summary: string;
  latency_ms: number;
  result_preview?: unknown;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_traces?: ToolTrace[];
  recommended_restaurants?: Restaurant[];
  recommended_dishes?: Dish[];
  preview?: OrderPreview | null;
  order?: Order | null;
  created_at?: string;
  streaming?: boolean;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface HealthStatus {
  status: string;
  service: string;
  restaurants: number;
  dishes: number;
  ai_mode: string;
  mcp_endpoint: string;
  simulator_enabled: boolean;
}
