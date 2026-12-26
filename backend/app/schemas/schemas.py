from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


# ---------- Auth & Profile ----------

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    delivery_address: str = Field(default="City Center", max_length=500)
    city: str = Field(default="Bengaluru", min_length=1, max_length=80)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: float = Field(default=500.0, gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class EvalTokenRequest(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=1, max_length=80)
    budget: float = Field(default=500.0, gt=0)


class EvalTokenResponse(BaseModel):
    token: str


class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    delivery_address: str
    city: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: str
    allergens: list[str]
    default_budget: float


class UserPreferenceOut(BaseModel):
    preferred_spice_level: Optional[int] = None
    preferred_cuisines: list[str] = Field(default_factory=list)
    max_eta_minutes: Optional[int] = None


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    is_eval_user: bool
    created_at: datetime
    profile: UserProfileOut
    preferences: Optional[UserPreferenceOut] = None


class AuthResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    user: UserOut


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    delivery_address: Optional[str] = Field(default=None, min_length=1, max_length=500)
    city: Optional[str] = Field(default=None, min_length=1, max_length=80)
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: Optional[DietType] = None
    allergens: Optional[list[str]] = None
    default_budget: Optional[float] = Field(default=None, gt=0)
    preferred_spice_level: Optional[int] = Field(default=None, ge=0, le=5)
    preferred_cuisines: Optional[list[str]] = None
    max_eta_minutes: Optional[int] = Field(default=None, ge=10, le=180)


# ---------- Cart ----------

class AddToCartRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_dish_id: Optional[str] = Field(default=None, max_length=16)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=1, le=50)


# ---------- Orders ----------

class PreviewOrderRequest(BaseModel):
    delivery_address: Optional[str] = Field(default=None, min_length=3, max_length=500)
    explicit_budget: Optional[float] = Field(default=None, gt=0)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=1, max_length=120)
    high_value_confirmed: bool = False
    budget_override_confirmed: bool = False


# ---------- Chat / Genie ----------

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None


class ToolTraceOut(BaseModel):
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str  # "completed" | "awaiting_confirmation" | "error"
    summary: str = ""
    latency_ms: float = 0.0
    result_preview: Optional[Any] = None


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    tool_traces: Optional[list[dict[str, Any]]] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetailOut(BaseModel):
    id: str
    title: str
    context_state: dict[str, Any]
    messages: list[MessageOut]
    created_at: datetime
    updated_at: datetime
