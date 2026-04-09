from __future__ import annotations

import asyncio
import json
from typing import AsyncIterator

from sqlalchemy import func, select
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
    ThoughtSummary,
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
        user_message_seq = await self._next_message_seq(db, chat_session.id)

        user_message = Message(
            message_uid=generate_uid("msg"),
            session_id=chat_session.id,
            user_id=user.id,
            role="user",
            content=latest_user_text,
            message_type="normal",
            content_format="markdown",
            token_count=max(1, len(latest_user_text) // 4),
            seq_no=user_message_seq,
        )
        db.add(user_message)
        await db.flush()

        response_id = generate_uid("resp")
        trace_id = str(payload.metadata.get("trace_id") or generate_uid("trace"))
        execution = Execution(
            execution_uid=generate_uid("exec"),
            response_id=response_id,
            session_id=chat_session.id,
            user_id=user.id,
            message_id=user_message.id,
            trace_id=trace_id,
            model=payload.model,
            stream=payload.stream,
            execution_status="running",
        )
        db.add(execution)
        await db.flush()
        user_message.execution_id = execution.id

        result = self.simulator.run(
            prompt=latest_user_text,
            model=payload.model,
            tools=payload.tools,
        )
        await self._persist_execution_details(db, execution, result)

        assistant_message = Message(
            message_uid=generate_uid("msg"),
            session_id=chat_session.id,
            user_id=user.id,
            execution_id=execution.id,
            role="assistant",
            content=result.final_answer,
            message_type="final",
            content_format="markdown",
            token_count=result.output_tokens,
            seq_no=user_message_seq + 1,
        )
        db.add(assistant_message)

        execution.execution_status = "success"
        execution.finish_reason = "stop"
        execution.input_tokens = result.input_tokens
        execution.output_tokens = result.output_tokens
        execution.total_tokens = result.total_tokens
        execution.ended_at = utcnow()

        chat_session.status = "completed"
        chat_session.last_message_preview = self._preview_text(result.final_answer)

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
                "trace_id": trace_id,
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
                select(ChatSession).where(
                    ChatSession.session_uid == session_uid,
                    ChatSession.is_deleted == 0,
                )
            )
            if not result or result.user_id != user.id:
                raise AppException(status_code=404, code=4002, message="session not found")
            return result

        result = ChatSession(
            session_uid=generate_uid("sess"),
            user_id=user.id,
            title=prompt[:20] or "新会话",
            status="idle",
        )
        db.add(result)
        await db.flush()
        return result

    async def _next_message_seq(self, db: AsyncSession, session_id: int) -> int:
        current_max = await db.scalar(
            select(func.max(Message.seq_no)).where(Message.session_id == session_id)
        )
        return int(current_max or 0) + 1

    async def _persist_execution_details(
        self,
        db: AsyncSession,
        execution: Execution,
        result: WorkflowSimulationResult,
    ) -> None:
        event_seq = 1
        thought_seq = 1

        db.add(
            ExecutionEvent(
                execution_id=execution.id,
                event_type="message_start",
                event_payload={
                    "execution_uid": execution.execution_uid,
                    "status": "running",
                },
                seq_no=event_seq,
            )
        )
        event_seq += 1

        for thought_summary in result.thought_summaries:
            db.add(
                ThoughtSummary(
                    execution_id=execution.id,
                    stage=thought_summary.stage,
                    summary=thought_summary.summary,
                    seq_no=thought_seq,
                )
            )
            db.add(
                ExecutionEvent(
                    execution_id=execution.id,
                    event_type="thought_summary",
                    event_payload={
                        "stage": thought_summary.stage,
                        "summary": thought_summary.summary,
                    },
                    seq_no=event_seq,
                )
            )
            thought_seq += 1
            event_seq += 1

        node_records: list[ExecutionNode] = []
        for node in result.nodes:
            node_record = ExecutionNode(
                execution_id=execution.id,
                node_name=node.node_name,
                node_type=node.node_type,
                status=node.status,
                summary=node.summary,
                input_payload=node.input_payload,
                output_payload=node.output_payload,
                started_at=node.started_at,
                ended_at=node.ended_at,
            )
            db.add(node_record)
            node_records.append(node_record)

        await db.flush()
        node_id_map = {record.node_name: record.id for record in node_records}

        for node in result.nodes:
            db.add(
                ExecutionEvent(
                    execution_id=execution.id,
                    event_type="node_status",
                    event_payload={
                        "node_name": node.node_name,
                        "node_type": node.node_type,
                        "status": node.status,
                        "summary": node.summary,
                    },
                    seq_no=event_seq,
                )
            )
            event_seq += 1

        for tool_call in result.tool_calls:
            db.add(
                ToolCall(
                    execution_id=execution.id,
                    node_id=node_id_map.get(tool_call.node_name),
                    tool_name=tool_call.tool_name,
                    tool_args=tool_call.tool_args,
                    raw_result=tool_call.raw_result,
                    result_summary=tool_call.result_summary,
                    status=tool_call.status,
                    started_at=tool_call.started_at,
                    ended_at=tool_call.ended_at,
                )
            )
            db.add(
                ExecutionEvent(
                    execution_id=execution.id,
                    event_type="tool_call",
                    event_payload={
                        "node_name": tool_call.node_name,
                        "tool_name": tool_call.tool_name,
                        "tool_args": tool_call.tool_args,
                        "status": "running",
                    },
                    seq_no=event_seq,
                )
            )
            event_seq += 1
            db.add(
                ExecutionEvent(
                    execution_id=execution.id,
                    event_type="tool_result",
                    event_payload={
                        "node_name": tool_call.node_name,
                        "tool_name": tool_call.tool_name,
                        "status": tool_call.status,
                        "result_summary": tool_call.result_summary,
                    },
                    seq_no=event_seq,
                )
            )
            event_seq += 1

        for subagent in result.subagents:
            db.add(
                SubagentRecord(
                    execution_id=execution.id,
                    node_id=node_id_map.get(subagent.node_name),
                    agent_name=subagent.agent_name,
                    role_desc=subagent.role_desc,
                    status=subagent.status,
                    input_payload=subagent.input_payload,
                    output_summary=subagent.output_summary,
                    output_payload=subagent.output_payload,
                    started_at=subagent.started_at,
                    ended_at=subagent.ended_at,
                )
            )
            db.add(
                ExecutionEvent(
                    execution_id=execution.id,
                    event_type="subagent_update",
                    event_payload={
                        "node_name": subagent.node_name,
                        "agent_name": subagent.agent_name,
                        "role_desc": subagent.role_desc,
                        "status": subagent.status,
                        "output_summary": subagent.output_summary,
                    },
                    seq_no=event_seq,
                )
            )
            event_seq += 1

        for token in self._chunk_text(result.final_answer):
            db.add(
                ExecutionEvent(
                    execution_id=execution.id,
                    event_type="token",
                    event_payload={"delta": token},
                    seq_no=event_seq,
                )
            )
            event_seq += 1

        db.add(
            ExecutionEvent(
                execution_id=execution.id,
                event_type="message_end",
                event_payload={"status": "completed", "finish_reason": "stop"},
                seq_no=event_seq,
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

    @staticmethod
    def _preview_text(text: str) -> str:
        return text[:500]
