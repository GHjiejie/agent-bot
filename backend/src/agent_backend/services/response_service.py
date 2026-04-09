from __future__ import annotations

import asyncio
import json
from datetime import datetime
from math import ceil
from typing import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_backend.core.config import get_settings
from agent_backend.core.errors import AppException
from agent_backend.db.models import (
    ChatSession,
    Execution,
    ExecutionEvent,
    ExecutionNode,
    Message,
    SubagentRecord,
    ToolCall,
    User,
)
from agent_backend.schemas.responses import (
    ModelCard,
    ModelList,
    OutputMessage,
    OutputText,
    ResponseCreateRequest,
    ResponseObject,
    UsageStats,
)
from agent_backend.services.simulation import WorkflowSimulationResult, WorkflowSimulator
from agent_backend.utils.datetime import utcnow
from agent_backend.utils.ids import generate_uid


class ResponseService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.simulator = WorkflowSimulator()

    def list_models(self) -> ModelList:
        return ModelList(data=[ModelCard(id=model_id) for model_id in self.settings.available_models])

    async def create_response(
        self,
        db: AsyncSession,
        payload: ResponseCreateRequest,
    ) -> tuple[ResponseObject, WorkflowSimulationResult]:
        if payload.model not in self.settings.available_models:
            raise AppException(status_code=400, code=4004, message="model not supported")

        user_uid = payload.user
        if not user_uid:
            raise AppException(status_code=400, code=4004, message="user is required")

        user = await self._get_user(db, user_uid)
        latest_user_text = self.extract_latest_user_text(payload.input)
        if not latest_user_text:
            raise AppException(status_code=400, code=4004, message="input is empty")

        chat_session = await self._resolve_session(
            db=db,
            user=user,
            session_uid=payload.metadata.get("session_uid"),
            prompt=latest_user_text,
        )
        chat_session.status = "running"

        response_id = generate_uid("resp")
        execution = Execution(
            execution_uid=generate_uid("exec"),
            response_id=response_id,
            session_id=chat_session.id,
            user_id=user.id,
            model=payload.model,
            stream=payload.stream,
            execution_status="running",
            request_metadata=payload.metadata,
        )
        db.add(execution)
        await db.flush()

        user_message = Message(
            message_uid=generate_uid("msg"),
            session_id=chat_session.id,
            execution_id=execution.id,
            role="user",
            content=latest_user_text,
            message_type="normal",
        )
        db.add(user_message)

        result = self.simulator.run(
            prompt=latest_user_text,
            model=payload.model,
            tools=payload.tools,
        )
        self._persist_execution_details(db, execution, result)

        assistant_message = Message(
            message_uid=generate_uid("msg"),
            session_id=chat_session.id,
            execution_id=execution.id,
            role="assistant",
            content=result.final_answer,
            message_type="final",
        )
        db.add(assistant_message)

        execution.execution_status = "success"
        execution.input_tokens = result.input_tokens
        execution.output_tokens = result.output_tokens
        execution.total_tokens = result.total_tokens
        execution.ended_at = utcnow()
        chat_session.status = "idle"
        await db.commit()
        await db.refresh(execution)

        response = ResponseObject(
            id=response_id,
            created_at=int(execution.started_at.timestamp()),
            status="completed",
            model=payload.model,
            output=[
                OutputMessage(
                    id=assistant_message.message_uid,
                    content=[OutputText(text=result.final_answer)],
                )
            ],
            usage=UsageStats(
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                total_tokens=result.total_tokens,
            ),
            metadata={
                "session_uid": chat_session.session_uid,
                "execution_uid": execution.execution_uid,
            },
        )
        return response, result

    @staticmethod
    def extract_latest_user_text(raw_input: str | list) -> str:
        if isinstance(raw_input, str):
            return raw_input.strip()

        for message in reversed(raw_input):
            if message.role != "user":
                continue
            texts = [item.text.strip() for item in message.content if item.text]
            if texts:
                return "\n".join(texts)
        return ""

    async def _get_user(self, db: AsyncSession, user_uid: str) -> User:
        result = await db.scalar(select(User).where(User.user_uid == user_uid))
        if not result:
            raise AppException(status_code=404, code=4001, message="user not found")
        return result

    async def _resolve_session(
        self,
        db: AsyncSession,
        user: User,
        session_uid: str | None,
        prompt: str,
    ) -> ChatSession:
        if session_uid:
            result = await db.scalar(
                select(ChatSession).where(ChatSession.session_uid == session_uid)
            )
            if not result:
                raise AppException(status_code=404, code=4002, message="session not found")
            if result.user_id != user.id:
                raise AppException(status_code=404, code=4002, message="session not found")
            return result

        title = prompt[:20] or "新会话"
        result = ChatSession(
            session_uid=generate_uid("sess"),
            user_id=user.id,
            title=title,
            status="idle",
        )
        db.add(result)
        await db.flush()
        return result

    def _persist_execution_details(
        self,
        db: AsyncSession,
        execution: Execution,
        result: WorkflowSimulationResult,
    ) -> None:
        sequence = 1
        db.add(
            ExecutionEvent(
                event_uid=generate_uid("evt"),
                execution_id=execution.id,
                sequence=sequence,
                event_type="message_start",
                event_status="running",
                summary="execution started",
                payload={"execution_uid": execution.execution_uid},
            )
        )
        sequence += 1

        for summary in result.thought_summaries:
            db.add(
                ExecutionEvent(
                    event_uid=generate_uid("evt"),
                    execution_id=execution.id,
                    sequence=sequence,
                    event_type="thought_summary",
                    event_status="success",
                    summary=summary,
                    payload={"summary": summary},
                )
            )
            sequence += 1

        for node in result.nodes:
            db.add(
                ExecutionNode(
                    node_uid=generate_uid("node"),
                    execution_id=execution.id,
                    node_name=node.node_name,
                    status=node.status,
                    summary=node.summary,
                    started_at=node.started_at,
                    ended_at=node.ended_at,
                )
            )
            db.add(
                ExecutionEvent(
                    event_uid=generate_uid("evt"),
                    execution_id=execution.id,
                    sequence=sequence,
                    event_type="node_status",
                    event_status=node.status,
                    summary=node.summary,
                    payload={"node_name": node.node_name, "status": node.status},
                )
            )
            sequence += 1

        for tool_call in result.tool_calls:
            db.add(
                ToolCall(
                    tool_call_uid=generate_uid("tool"),
                    execution_id=execution.id,
                    tool_name=tool_call.tool_name,
                    arguments=tool_call.arguments,
                    status=tool_call.status,
                    result_summary=tool_call.result_summary,
                    started_at=tool_call.started_at,
                    ended_at=tool_call.ended_at,
                )
            )
            db.add(
                ExecutionEvent(
                    event_uid=generate_uid("evt"),
                    execution_id=execution.id,
                    sequence=sequence,
                    event_type="tool_call",
                    event_status="running",
                    summary=f"调用工具 {tool_call.tool_name}",
                    payload={"tool_name": tool_call.tool_name, "arguments": tool_call.arguments},
                )
            )
            sequence += 1
            db.add(
                ExecutionEvent(
                    event_uid=generate_uid("evt"),
                    execution_id=execution.id,
                    sequence=sequence,
                    event_type="tool_result",
                    event_status=tool_call.status,
                    summary=tool_call.result_summary,
                    payload={"tool_name": tool_call.tool_name},
                )
            )
            sequence += 1

        for subagent in result.subagents:
            db.add(
                SubagentRecord(
                    subagent_uid=generate_uid("sub"),
                    execution_id=execution.id,
                    agent_name=subagent.agent_name,
                    responsibility=subagent.responsibility,
                    status=subagent.status,
                    result_summary=subagent.result_summary,
                    duration_ms=subagent.duration_ms,
                    started_at=subagent.started_at,
                    ended_at=subagent.ended_at,
                )
            )
            db.add(
                ExecutionEvent(
                    event_uid=generate_uid("evt"),
                    execution_id=execution.id,
                    sequence=sequence,
                    event_type="subagent_update",
                    event_status=subagent.status,
                    summary=subagent.result_summary,
                    payload={"agent_name": subagent.agent_name},
                )
            )
            sequence += 1

        for token in self._chunk_text(result.final_answer):
            db.add(
                ExecutionEvent(
                    event_uid=generate_uid("evt"),
                    execution_id=execution.id,
                    sequence=sequence,
                    event_type="token",
                    event_status="success",
                    payload={"delta": token},
                )
            )
            sequence += 1

        db.add(
            ExecutionEvent(
                event_uid=generate_uid("evt"),
                execution_id=execution.id,
                sequence=sequence,
                event_type="message_end",
                event_status="success",
                summary="execution finished",
                payload={"status": "completed"},
            )
        )

    def _chunk_text(self, text: str) -> list[str]:
        size = max(1, self.settings.stream_chunk_size)
        return [text[index : index + size] for index in range(0, len(text), size)]

    async def stream_response_events(
        self,
        response: ResponseObject,
        final_text: str,
    ) -> AsyncIterator[str]:
        created_payload = {
            "id": response.id,
            "object": response.object,
            "created_at": response.created_at,
            "status": "in_progress",
            "model": response.model,
            "metadata": response.metadata,
        }
        yield self._format_sse_event("response.created", created_payload)
        for chunk in self._chunk_text(final_text):
            if self.settings.stream_chunk_delay_ms:
                await asyncio.sleep(self.settings.stream_chunk_delay_ms / 1000)
            yield self._format_sse_event(
                "response.output_text.delta",
                {"id": response.id, "delta": chunk},
            )
        yield self._format_sse_event(
            "response.completed",
            response.model_dump(mode="json"),
        )

    @staticmethod
    def _format_sse_event(event: str, payload: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
