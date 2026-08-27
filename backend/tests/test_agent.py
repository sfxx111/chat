from app.services.agent import detect_research_intent, prepare_message


def test_detect_research_intent() -> None:
    assert detect_research_intent("帮我把研发目标做任务拆解") == "project_planning"
    assert detect_research_intent("帮我做一次进度复盘") == "progress_log"
    assert detect_research_intent("帮我整理技术方案和方案对比") == "technical_solution"
    assert detect_research_intent("基于知识库做文档问答") == "knowledge_qa"
    assert detect_research_intent("为项目节点生成推进清单") == "milestone_review"


def test_langgraph_prepares_agent_instruction() -> None:
    state = prepare_message("帮我记录今天的研发进展")
    assert state["intent"] == "progress_log"
    assert "研发进度复盘 Agent" in state["agent_instruction"]
