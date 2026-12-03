"""POST /v1/conversations, .../messages, .../pin (contracts/api.md, Conversations)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends

from ai.service import ChatEngine
from conversations import service
from conversations.schemas import ChatReply, MessageRequest, PinRequest, StartConversationRequest
from deps import get_chat

router = APIRouter(prefix="/v1/conversations", tags=["conversations"])
Engine = Annotated[ChatEngine, Depends(get_chat)]


@router.post("", status_code=201, response_model=ChatReply)
async def start_conversation(body: StartConversationRequest, engine: Engine) -> Any:
    return await service.start(engine, body.customer_id)


@router.post("/{conversation_id}/messages", response_model=ChatReply)
async def send_message(conversation_id: str, body: MessageRequest, engine: Engine) -> Any:
    return await service.send_message(engine, conversation_id, body.text)


@router.post("/{conversation_id}/pin", response_model=ChatReply)
async def submit_pin(conversation_id: str, body: PinRequest, engine: Engine) -> Any:
    return await service.submit_pin(engine, conversation_id, body.pin)
