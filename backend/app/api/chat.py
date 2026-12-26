from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agent import genie_agent
from app.api.deps import extract_bearer_token, get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.schemas.schemas import ChatRequest

router = APIRouter(prefix="/api", tags=["Genie Chat"])


@router.get("/conversations")
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"conversations": genie_agent.list_conversations(db, user)}


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return genie_agent.get_conversation_detail(db, user, conversation_id)


@router.post("/chat")
async def chat_sync(
    payload: ChatRequest,
    authorization: str = Header(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = extract_bearer_token(authorization)
    return await genie_agent.run_genie_turn(
        db,
        user,
        token,
        payload.message,
        conversation_id=payload.conversation_id,
    )


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    authorization: str = Header(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = extract_bearer_token(authorization)
    generator = genie_agent.stream_genie_turn(
        db,
        user,
        token,
        payload.message,
        conversation_id=payload.conversation_id,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
