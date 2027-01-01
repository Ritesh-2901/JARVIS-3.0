"""Shared data models and Pydantic schemas for JARVIS 3.0."""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class AssistantState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    CONFIRMING = "confirming"
    ERROR = "error"
    STOPPED = "stopped"


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=16000)
    source: str = Field(default="text")  # text | voice | quick_action
    speak: Optional[bool] = None
    session_id: Optional[str] = None


class ToolCallSummary(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    summary: str = ""


class ChatResponse(BaseModel):
    session_id: str
    user_message: str
    assistant_message: str
    tool_calls: list[ToolCallSummary] = Field(default_factory=list)
    engine: str = "openai"  # openai | local_fallback | system
    elapsed_ms: int = 0
    aborted: bool = False


class ConfirmationDecision(BaseModel):
    request_id: str
    approved: bool


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, Any] = Field(default_factory=dict)
    openai_api_key: Optional[str] = None


class VoiceToggleRequest(BaseModel):
    enabled: Optional[bool] = None
    tts_enabled: Optional[bool] = None
    continuous_mode: Optional[bool] = None


class QuickCommandRequest(BaseModel):
    command: str
    args: dict[str, Any] = Field(default_factory=dict)
