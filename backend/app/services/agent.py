from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph

from app.schemas.chat import ConversationProfile, UserPreferences
from app.services import llm


ResearchIntent = Literal[
    "project_planning",
    "progress_log",
    "technical_solution",
    "knowledge_qa",
    "milestone_review",
    "general",
]


class AgentState(TypedDict):
    message: str
    intent: ResearchIntent
    agent_instruction: str


INTENT_KEYWORDS: list[tuple[ResearchIntent, tuple[str, ...]]] = [
    ("project_planning", ("拆任务", "任务拆解", "开发任务", "研发目标", "项目目标", "实现顺序", "下一阶段计划")),
    ("progress_log", ("进度复盘", "研发进展", "开发日志", "今天的开发进度", "记录进度", "阻塞", "下一步")),
    ("technical_solution", ("技术方案", "方案对比", "技术选型", "架构设计", "接口设计", "模块设计")),
    ("knowledge_qa", ("文档问答", "文档沉淀", "知识库", "知识背景", "依据", "待确认点")),
    ("milestone_review", ("项目节点", "推进清单", "交付物", "同步", "里程碑", "节点目标")),
]


INTENT_INSTRUCTIONS: dict[ResearchIntent, str] = {
    "project_planning": "你正在担任研发任务拆解 Agent。请输出目标拆解、任务清单、优先级、依赖关系、风险和最近三步行动。",
    "progress_log": "你正在担任研发进度复盘 Agent。请整理完成项、未完成项、阻塞点、风险、依赖、下一步，并保持适合团队同步的格式。",
    "technical_solution": "你正在担任技术方案整理 Agent。请输出方案对比、推荐选型、模块/接口设计、风险、验证方式和落地步骤。",
    "knowledge_qa": "你正在担任文档沉淀与智能问答 Agent。请基于已给资料回答，区分结论、依据、待确认点和可复用知识条目。",
    "milestone_review": "你正在担任项目节点推进 Agent。请输出节点目标、待办拆解、交付物、风险、依赖和下一次同步前检查项。",
    "general": "你正在担任研发团队的 AI 协作与知识管理 Agent。优先围绕任务拆解、进度复盘、技术问答、方案整理和文档沉淀给出可执行建议。",
}


def detect_research_intent(message: str) -> ResearchIntent:
    normalized = message.casefold()
    for intent, keywords in INTENT_KEYWORDS:
        if any(keyword in normalized for keyword in keywords):
            return intent
    return "general"


def detect_career_intent(message: str) -> ResearchIntent:
    return detect_research_intent(message)


def route_intent(state: AgentState) -> AgentState:
    intent = detect_research_intent(state["message"])
    return {
        **state,
        "intent": intent,
        "agent_instruction": INTENT_INSTRUCTIONS[intent],
    }


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("route_intent", route_intent)
    graph.set_entry_point("route_intent")
    graph.add_edge("route_intent", END)
    return graph.compile()


career_agent_graph = build_graph()


def prepare_message(message: str) -> AgentState:
    return career_agent_graph.invoke(
        {
            "message": message,
            "intent": "general",
            "agent_instruction": INTENT_INSTRUCTIONS["general"],
        }
    )


async def stream_response(
    message: str,
    model: str,
    preferences: UserPreferences | None = None,
    profile: ConversationProfile | None = None,
    context_messages: list[dict[str, str]] | None = None,
) -> AsyncIterator[str]:
    state = prepare_message(message)
    agent_message = (
        f"{state['agent_instruction']}\n\n"
        f"用户原始请求：\n{message}"
    )
    async for content in llm.stream_completion(
        agent_message,
        model,
        preferences,
        profile,
        context_messages,
    ):
        yield content
