"""AI Assistant chat route powered by the official xAI Grok API."""

from fastapi import APIRouter, Depends, HTTPException

from utils.grok_client import GrokAPIError, ask_grok

from .deps import current_user
from .schemas import ChatIn

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
def chat(body: ChatIn, user=Depends(current_user)):
    """Forward an authenticated chat turn to xAI Grok without exposing credentials."""
    try:
        return ask_grok(
            message=body.message,
            history=[m.model_dump() for m in body.history],
            language=body.language,
        )
    except GrokAPIError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err
