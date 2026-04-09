from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from agent_backend.schemas.responses import FunctionToolDefinition
from agent_backend.utils.datetime import utcnow


@dataclass(slots=True)
class SimulatedThoughtSummary:
    stage: str
    summary: str


@dataclass(slots=True)
class SimulatedNode:
    node_name: str
    node_type: str
    status: str
    summary: str
    input_payload: dict[str, Any] | None
    output_payload: dict[str, Any] | None
    started_at: datetime
    ended_at: datetime


@dataclass(slots=True)
class SimulatedToolCall:
    node_name: str
    tool_name: str
    tool_args: dict[str, Any]
    raw_result: dict[str, Any]
    status: str
    result_summary: str
    started_at: datetime
    ended_at: datetime


@dataclass(slots=True)
class SimulatedSubagent:
    node_name: str
    agent_name: str
    role_desc: str
    status: str
    input_payload: dict[str, Any] | None
    output_summary: str
    output_payload: dict[str, Any] | None
    started_at: datetime
    ended_at: datetime


@dataclass(slots=True)
class WorkflowSimulationResult:
    thought_summaries: list[SimulatedThoughtSummary]
    nodes: list[SimulatedNode]
    tool_calls: list[SimulatedToolCall]
    subagents: list[SimulatedSubagent]
    final_answer: str
    input_tokens: int
    output_tokens: int
    total_tokens: int


class WorkflowSimulator:
    """A swappable placeholder for the future LangGraph runtime."""

    def run(
        self,
        prompt: str,
        model: str,
        tools: list[FunctionToolDefinition],
    ) -> WorkflowSimulationResult:
        base_time = utcnow()
        uses_tool = self._uses_tool(prompt, tools)
        uses_subagents = self._uses_subagents(prompt)

        thought_summaries = [
            SimulatedThoughtSummary("planning", "我先确认任务目标、上下文和预期输出结构。"),
            SimulatedThoughtSummary("routing", "当前正在判断是否需要调用工具，以及是否拆分给多个子角色协作。"),
        ]
        if uses_tool:
            thought_summaries.append(
                SimulatedThoughtSummary("tooling", "任务需要补充外部信息或工具结果，我会先完成工具调用再汇总。")
            )
        if uses_subagents:
            thought_summaries.append(
                SimulatedThoughtSummary("merging", "任务适合拆给产品、技术、测试三个角色并行分析，然后再合并结果。")
            )
        thought_summaries.append(
            SimulatedThoughtSummary("responding", "关键信息已经收齐，正在组织最终答复。")
        )

        nodes: list[SimulatedNode] = [
            self._node(
                node_name="planner",
                node_type="planner",
                status="success",
                summary="完成需求理解与目标拆解。",
                input_payload={"prompt": prompt},
                output_payload={"task_breakdown": ["understand_goal", "plan_execution"]},
                base_time=base_time,
                start_offset=0,
                end_offset=1,
            ),
            self._node(
                node_name="router",
                node_type="router",
                status="success",
                summary="完成执行路径判断。",
                input_payload={"uses_tool": uses_tool, "uses_subagents": uses_subagents},
                output_payload={
                    "route": "tool_and_subagents" if uses_tool and uses_subagents else "default"
                },
                base_time=base_time,
                start_offset=1,
                end_offset=2,
            ),
        ]
        tool_calls: list[SimulatedToolCall] = []
        subagents: list[SimulatedSubagent] = []

        if uses_tool:
            tool_name = tools[0].name if tools else "weather_lookup"
            tool_args = {"query": prompt[:120]}
            tool_result = {
                "tool_name": tool_name,
                "summary": "模拟工具返回结构化结果",
                "result": {"answer": "mocked data"},
            }
            tool_started_at = base_time + timedelta(seconds=2)
            tool_ended_at = tool_started_at + timedelta(seconds=1)
            tool_calls.append(
                SimulatedToolCall(
                    node_name="tool_executor",
                    tool_name=tool_name,
                    tool_args=tool_args,
                    raw_result=tool_result,
                    status="success",
                    result_summary="已完成模拟工具调用，并返回可用于后续回答的结构化结果。",
                    started_at=tool_started_at,
                    ended_at=tool_ended_at,
                )
            )
            nodes.append(
                self._node(
                    node_name="tool_executor",
                    node_type="tool_executor",
                    status="success",
                    summary=f"完成工具 {tool_name} 调用。",
                    input_payload=tool_args,
                    output_payload=tool_result,
                    base_time=base_time,
                    start_offset=2,
                    end_offset=3,
                )
            )

        if uses_subagents:
            subagents.extend(self._build_subagents(base_time, prompt))
            nodes.extend(
                [
                    self._node(
                        node_name="subagent_product",
                        node_type="subagent",
                        status="success",
                        summary="产品视角分析完成。",
                        input_payload={"prompt": prompt, "perspective": "product"},
                        output_payload={"summary": "聚焦信息层级、用户价值和 MVP 边界。"},
                        base_time=base_time,
                        start_offset=3,
                        end_offset=4,
                    ),
                    self._node(
                        node_name="subagent_tech",
                        node_type="subagent",
                        status="success",
                        summary="技术视角分析完成。",
                        input_payload={"prompt": prompt, "perspective": "tech"},
                        output_payload={"summary": "聚焦模块划分、扩展性和工程实现路径。"},
                        base_time=base_time,
                        start_offset=4,
                        end_offset=5,
                    ),
                    self._node(
                        node_name="subagent_qa",
                        node_type="subagent",
                        status="success",
                        summary="测试视角分析完成。",
                        input_payload={"prompt": prompt, "perspective": "qa"},
                        output_payload={"summary": "聚焦验证策略、异常处理和测试覆盖点。"},
                        base_time=base_time,
                        start_offset=5,
                        end_offset=6,
                    ),
                    self._node(
                        node_name="merge",
                        node_type="merge",
                        status="success",
                        summary="多角色结果已完成聚合。",
                        input_payload={"agents": ["product", "tech", "qa"]},
                        output_payload={"merged": True},
                        base_time=base_time,
                        start_offset=6,
                        end_offset=7,
                    ),
                ]
            )

        nodes.append(
            self._node(
                node_name="respond",
                node_type="respond",
                status="success",
                summary="最终回答已生成。",
                input_payload={"model": model},
                output_payload={"format": "markdown"},
                base_time=base_time,
                start_offset=7,
                end_offset=8,
            )
        )

        final_answer = self._build_final_answer(
            prompt=prompt,
            model=model,
            uses_tool=uses_tool,
            uses_subagents=uses_subagents,
            tool_calls=tool_calls,
        )
        input_tokens = max(1, len(prompt) // 4)
        output_tokens = max(32, len(final_answer) // 4)
        return WorkflowSimulationResult(
            thought_summaries=thought_summaries,
            nodes=nodes,
            tool_calls=tool_calls,
            subagents=subagents,
            final_answer=final_answer,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
        )

    @staticmethod
    def _node(
        *,
        node_name: str,
        node_type: str,
        status: str,
        summary: str,
        input_payload: dict[str, Any] | None,
        output_payload: dict[str, Any] | None,
        base_time: datetime,
        start_offset: int,
        end_offset: int,
    ) -> SimulatedNode:
        return SimulatedNode(
            node_name=node_name,
            node_type=node_type,
            status=status,
            summary=summary,
            input_payload=input_payload,
            output_payload=output_payload,
            started_at=base_time + timedelta(seconds=start_offset),
            ended_at=base_time + timedelta(seconds=end_offset),
        )

    @staticmethod
    def _uses_tool(prompt: str, tools: list[FunctionToolDefinition]) -> bool:
        keywords = ("天气", "查询", "search", "文档", "docs", "tool")
        prompt_lower = prompt.lower()
        return bool(tools) or any(word in prompt_lower for word in keywords)

    @staticmethod
    def _uses_subagents(prompt: str) -> bool:
        keywords = ("产品", "技术", "测试")
        return all(word in prompt for word in keywords)

    @staticmethod
    def _build_subagents(base_time: datetime, prompt: str) -> list[SimulatedSubagent]:
        definitions = [
            (
                "subagent_product",
                "Product Agent",
                "负责梳理需求目标、交互路径和业务价值。",
                "聚焦信息层级、用户价值和 MVP 边界。",
                {"perspective": "product", "prompt": prompt},
                {"summary": "明确目标用户与展示层级。"},
            ),
            (
                "subagent_tech",
                "Tech Agent",
                "负责评估系统分层、接口设计和实现复杂度。",
                "聚焦模块划分、扩展性和工程实现路径。",
                {"perspective": "tech", "prompt": prompt},
                {"summary": "明确服务边界与持久化策略。"},
            ),
            (
                "subagent_qa",
                "QA Agent",
                "负责识别边界条件、失败路径和回归风险。",
                "聚焦验证策略、异常处理和测试覆盖点。",
                {"perspective": "qa", "prompt": prompt},
                {"summary": "明确异常链路和回归测试重点。"},
            ),
        ]
        subagents: list[SimulatedSubagent] = []
        for index, (node_name, name, role_desc, summary, input_payload, output_payload) in enumerate(definitions):
            started_at = base_time + timedelta(seconds=3 + index)
            ended_at = started_at + timedelta(milliseconds=800)
            subagents.append(
                SimulatedSubagent(
                    node_name=node_name,
                    agent_name=name,
                    role_desc=role_desc,
                    status="success",
                    input_payload=input_payload,
                    output_summary=summary,
                    output_payload=output_payload,
                    started_at=started_at,
                    ended_at=ended_at,
                )
            )
        return subagents

    @staticmethod
    def _build_final_answer(
        prompt: str,
        model: str,
        uses_tool: bool,
        uses_subagents: bool,
        tool_calls: list[SimulatedToolCall],
    ) -> str:
        lines = [
            f"以下是基于 `{model}` 执行链路整理出的回答草案。",
            "",
            f"原始问题：{prompt}",
            "",
        ]

        if uses_tool:
            tool_name = tool_calls[0].tool_name if tool_calls else "tool_executor"
            lines.extend(
                [
                    "## 工具信息",
                    f"- 已调用 `{tool_name}` 并拿到结构化结果。",
                    "- 当前版本为后端模拟执行器返回的占位结果，后续可直接替换成真实 LangGraph 工具节点。",
                    "",
                ]
            )

        if uses_subagents:
            lines.extend(
                [
                    "## 产品视角",
                    "- 先明确用户目标、输入输出边界和界面反馈路径，保证执行过程可解释。",
                    "- 前端需要把最终回答、思考摘要和执行过程分层展示，避免信息混杂。",
                    "",
                    "## 技术视角",
                    "- 后端建议把协议兼容层与 LangGraph 执行层解耦，便于后续替换模型或工作流。",
                    "- 执行事件、工具调用和 subagent 结果都应以 execution 为主线持久化。",
                    "",
                    "## 测试视角",
                    "- 重点验证会话恢复、消息落库、执行事件顺序和流式输出完整性。",
                    "- 需要覆盖用户不存在、会话不存在、执行中断和工具失败等异常路径。",
                    "",
                    "## 综合建议",
                    "- 先打通接口、存储和事件流，再逐步引入真实模型推理与外部工具。",
                ]
            )
            return "\n".join(lines)

        lines.extend(
            [
                "## 分析结论",
                "- 当前后端已经具备会话、消息、执行链路和响应兼容层的建模基础。",
                "- 下一步最值得优先补齐的是真实 LangGraph 执行器、SSE 联调和 MySQL 落地验证。",
            ]
        )
        return "\n".join(lines)
