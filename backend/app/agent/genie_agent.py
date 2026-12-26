from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.agent.mcp_bridge import AuthenticatedMCPBridge
from app.agent.providers import AgentTurnResult, get_llm_provider
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import utcnow
from app.models.entities import Conversation, Message, User
from app.services import auth_service, commerce_service


def list_conversations(db: Session, user: User) -> list[dict[str, Any]]:
    convs = db.execute(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    ).scalars().all()
    out = []
    for c in convs:
        cnt = db.execute(select(func.count(Message.id)).where(Message.conversation_id == c.id)).scalar() or 0
        out.append({
            "id": c.id,
            "title": c.title,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
            "message_count": int(cnt),
        })
    return out


def get_conversation_detail(db: Session, user: User, conversation_id: str) -> dict[str, Any]:
    conv = db.execute(
        select(Conversation)
        .options(joinedload(Conversation.messages))
        .where(Conversation.id == conversation_id)
    ).unique().scalar_one_or_none()
    if conv is None:
        raise NotFoundError("Conversation not found.", error_code="CONVERSATION_NOT_FOUND")
    if conv.user_id != user.id:
        raise ForbiddenError("You do not have access to this conversation.")
    return {
        "id": conv.id,
        "title": conv.title,
        "context_state": dict(conv.context_state or {}),
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_traces": m.tool_traces,
                "metadata_json": m.metadata_json,
                "created_at": m.created_at.isoformat(),
            }
            for m in sorted(conv.messages, key=lambda x: x.created_at)
        ],
    }


def _get_or_create_conversation(
    db: Session,
    user: User,
    conversation_id: Optional[str],
    first_message: str,
) -> Conversation:
    if conversation_id:
        conv = db.execute(
            select(Conversation)
            .options(joinedload(Conversation.messages))
            .where(Conversation.id == conversation_id)
        ).unique().scalar_one_or_none()
        if conv is None:
            raise NotFoundError("Conversation not found.", error_code="CONVERSATION_NOT_FOUND")
        if conv.user_id != user.id:
            raise ForbiddenError("You do not have access to this conversation.")
        return conv

    title = first_message.strip()[:56] + ("..." if len(first_message.strip()) > 56 else "")
    conv = Conversation(user_id=user.id, title=title or "New order chat", context_state={})
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


async def run_genie_turn(
    db: Session,
    user: User,
    bearer_token: str,
    message: str,
    conversation_id: Optional[str] = None,
) -> dict[str, Any]:
    conv = _get_or_create_conversation(db, user, conversation_id, message)

    history = [
        {"role": m.role, "content": m.content}
        for m in sorted(conv.messages, key=lambda x: x.created_at)[-12:]
    ]
    user_msg = Message(conversation_id=conv.id, role="user", content=message.strip())
    db.add(user_msg)
    conv.updated_at = utcnow()
    db.commit()

    profile_dict = auth_service.serialize_user(user)["profile"]
    mcp = AuthenticatedMCPBridge(bearer_token)
    provider, provider_name = get_llm_provider()

    result: AgentTurnResult = await provider.run_turn(
        user_message=message.strip(),
        user_profile=profile_dict,
        history=history,
        context_state=dict(conv.context_state or {}),
        mcp=mcp,
    )

    cart_data = result.cart if result.cart is not None else commerce_service.serialize_cart(db, user)
    meta = {
        "provider": provider_name,
        "recommended_restaurants": result.recommended_restaurants,
        "recommended_dishes": result.recommended_dishes,
        "preview": result.preview,
        "order": result.order,
        "estimated_cost_usd": result.estimated_cost_usd,
    }
    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=result.reply,
        tool_traces=result.tool_traces,
        metadata_json=meta,
    )
    db.add(assistant_msg)
    conv.context_state = result.updated_context
    conv.updated_at = utcnow()
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv.id,
        "message_id": assistant_msg.id,
        "reply": result.reply,
        "provider": provider_name,
        "tool_traces": result.tool_traces,
        "recommended_restaurants": result.recommended_restaurants,
        "recommended_dishes": result.recommended_dishes,
        "preview": result.preview,
        "order": result.order,
        "cart": cart_data,
        "estimated_cost_usd": result.estimated_cost_usd,
    }


def _sse_event(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def stream_genie_turn(
    db: Session,
    user: User,
    bearer_token: str,
    message: str,
    conversation_id: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """Stream real MCP tool traces and assistant text chunks over Server-Sent Events."""
    try:
        yield _sse_event("status", {"message": "Understanding your request..."})
        payload = await run_genie_turn(db, user, bearer_token, message, conversation_id)

        yield _sse_event("conversation", {"conversation_id": payload["conversation_id"]})

        for trace in payload["tool_traces"]:
            yield _sse_event("tool_trace", trace)

        # Stream reply in readable chunks for responsive UI rendering
        reply = payload["reply"]
        words = reply.split(" ")
        chunk_size = 4
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i:i + chunk_size])
            if i + chunk_size < len(words):
                piece += " "
            yield _sse_event("token", {"text": piece})

        if payload["recommended_restaurants"]:
            yield _sse_event("restaurants", {"restaurants": payload["recommended_restaurants"]})
        if payload["recommended_dishes"]:
            yield _sse_event("dishes", {"dishes": payload["recommended_dishes"]})
        if payload["preview"]:
            yield _sse_event("preview", {"preview": payload["preview"]})
        if payload["order"]:
            yield _sse_event("order", {"order": payload["order"]})
        if payload["cart"]:
            yield _sse_event("cart", {"cart": payload["cart"]})

        yield _sse_event("done", {
            "conversation_id": payload["conversation_id"],
            "message_id": payload["message_id"],
            "provider": payload["provider"],
            "estimated_cost_usd": payload["estimated_cost_usd"],
        })
    except Exception as exc:
        yield _sse_event("error", {"message": str(exc)})
