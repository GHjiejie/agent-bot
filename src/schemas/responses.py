from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResponseInputContent(BaseModel):
    type: str
    text: str | None = None

    model_config = ConfigDict(extra="allow")


class ResponseInputMessage(BaseModel):
    role: str
    content: list[ResponseInputContent]

    model_config = ConfigDict(extra="allow")


class FunctionToolDefinition(BaseModel):
    type: str = "function"
    name: str
    description: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class ResponseCreateRequest(BaseModel):
    model: str
    input: str | list[ResponseInputMessage]
    tools: list[FunctionToolDefinition] = Field(default_factory=list)
    stream: bool = False
    user: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelCard(BaseModel):
    id: str
    object: str = "model"
    owned_by: str = "platform"


class ModelList(BaseModel):
    object: str = "list"
    data: list[ModelCard]


class OutputText(BaseModel):
    type: str = "output_text"
    text: str


class OutputMessage(BaseModel):
    id: str
    type: str = "message"
    role: str = "assistant"
    content: list[OutputText]


class UsageStats(BaseModel):
    input_tokens: int
    output_tokens: int
    total_tokens: int


class ResponseObject(BaseModel):
    id: str
    object: str = "response"
    created_at: int
    status: str
    model: str
    output: list[OutputMessage]
    usage: UsageStats
    metadata: dict[str, Any] = Field(default_factory=dict)
