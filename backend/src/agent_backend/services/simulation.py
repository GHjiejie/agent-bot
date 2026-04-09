from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from agent_backend.schemas.responses import FunctionToolDefinition
from agent_backend.utils.datetime import utcnow


@dataclass(slots=True)
class SimulatedNode:
    node_name: str
    status: str
    summary: str
    started_at: datetime
    ended_at: datetime


@dataclass(slots=True)
class SimulatedToolCall:
    tool_name: str
    arguments: dict[str, str]
    status: str
    result_summary: str
    started_at: datetime
    ended_at: datetime


@dataclass(slots=True)
class SimulatedSubagent:
    agent_name: str
    responsibility: str
    status: str
    result_summary: str
    duration_ms: int
    started_at: datetime
    ended_at: datetime


@dataclass(slots=True)
class WorkflowSimulationResult:
    thought_summaries: list[str]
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
            "我先确认任务目标、上下文和预期输出结构。",
            "当前正在判断是否需要调用工具，以及是否拆分给多个子角色协作。",
        ]
        if uses_tool:
            thought_summaries.append("任务需要补充外部信息或工具结果，我会先完成工具调用再汇总。")
        if uses_subagents:
            thought_summaries.append("任务适合拆给产品、技术、测试三个角色并行分析，然后再合并结果。")
        thought_summaries.append("关键信息已经收齐，正在组织最终答复。")

        nodes: list[SimulatedNode] = []
        tool_calls: list[SimulatedToolCall] = []
        subagents: list[SimulatedSubagent] = []

        nodes.append(
            self._node(
                "planner",
                "success",
                "完成需求理解与目标拆解。",
                base_time,
                0,
                1,
            )
        )
        nodes.append(
            self._node(
                "router",
                "success",
                "完成执行路径判断。",
                base_time,
                1,
                2,
            )
        )

        if uses_tool:
            tool_name = tools[0].name if tools else "weather_lookup"
            tool_arguments = {"query": prompt[:120]}
            tool_started_at = base_time + timedelta(seconds=2)
            tool_ended_at = tool_started_at + timedelta(seconds=1)
            tool_calls.append(
                SimulatedToolCall(
                    tool_name=tool_name,
                    arguments=tool_arguments,
                    status="success",
                    result_summary="已完成模拟工具调用，并返回可用于后续回答的结构化结果。",
                    started_at=tool_started_at,
                    ended_at=tool_ended_at,
                )
            )
            nodes.append(
                self._node(
                    "tool_executor",
                    "success",
                    f"完成工具 {tool_name} 调用。",
                    base_time,
                    2,
                    3,
                )
            )

        if uses_subagents:
            subagents.extend(self._build_subagents(base_time))
            nodes.extend(
                [
                    self._node(
                        "subagent_product",
                        "success",
                        "产品视角分析完成。",
                        base_time,
                        3,
                        4,
                    ),
                    self._node(
                        "subagent_tech",
                        "success",
                        "技术视角分析完成。",
                        base_time,
                        4,
                        5,
                    ),
                    self._node(
                        "subagent_qa",
                        "success",
                        "测试视角分析完成。",
                        base_time,
                        5,
                        6,
                    ),
                    self._node(
                        "merge",
                        "success",
                        "多角色结果已完成聚合。",
                        base_time,
                        6,
                        7,
                    ),
                ]
            )

        nodes.append(
            self._node(
                "respond",
                "success",
                "最终回答已生成。",
                base_time,
                7,
                8,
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
        node_name: str,
        status: str,
        summary: str,
        base_time: datetime,
        start_offset: int,
        end_offset: int,
    ) -> SimulatedNode:
        return SimulatedNode(
            node_name=node_name,
            status=status,
            summary=summary,
            started_at=base_time + timedelta(seconds=start_offset),
            ended_at=base_time + timedelta(seconds=end_offset),
        )

    @staticmethod
    def _uses_tool(prompt: str, tools: list[FunctionToolDefinition]) -> bool:
        keywords = ("天气", "查询", "search", "文档", "docs", "tool")
        return bool(tools) or any(word in prompt.lower() for word in keywords)

    @staticmethod
    def _uses_subagents(prompt: str) -> bool:
        keywords = ("产品", "技术", "测试")
        return all(word in prompt for word in keywords)

    @staticmethod
    def _build_subagents(base_time: datetime) -> list[SimulatedSubagent]:
        definitions = [
            ("Product Agent", "负责梳理需求目标、交互路径和业务价值。", "聚焦信息层级、用户价值和 MVP 边界。"),
            ("Tech Agent", "负责评估系统分层、接口设计和实现复杂度。", "聚焦模块划分、扩展性和工程实现路径。"),
            ("QA Agent", "负责识别边界条件、失败路径和回归风险。", "聚焦验证策略、异常处理和测试覆盖点。"),
        ]
        subagents: list[SimulatedSubagent] = []
        for index, (name, responsibility, summary) in enumerate(definitions):
            started_at = base_time + timedelta(seconds=3 + index)
            ended_at = started_at + timedelta(milliseconds=800)
            subagents.append(
                SimulatedSubagent(
                    agent_name=name,
                    responsibility=responsibility,
                    status="success",
                    result_summary=summary,
                    duration_ms=800,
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
                "- 下一步最值得优先补齐的是真实 LangGraph 执行器、SSE 联调和 MySQL 迁移脚本。",
            ]
        )
        return "\n".join(lines)
