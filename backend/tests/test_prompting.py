from app.schemas.chat import ConversationProfile, UserPreferences
from app.services.llm import build_request_body
from app.services.prompting import (
    build_system_prompt,
    detect_intent,
    detect_programming_language,
    extract_explicit_skills,
    extract_profile,
)


def test_detect_intent_uses_specific_strategy() -> None:
    assert detect_intent("这个接口报错了，帮我排查") == "debugging"
    assert detect_intent("帮我设计一个 LangGraph 工作流") == "agent_design"
    assert detect_intent("解释一下 SSE 的原理") == "explanation"
    assert detect_intent("今天天气怎么样") == "general"


def test_preferences_are_added_to_system_prompt() -> None:
    preferences = UserPreferences(
        language="en",
        detail_level="concise",
        expertise="expert",
        user_context="Backend engineer",
        custom_instructions="Include type annotations",
    )

    prompt = build_system_prompt("Implement a function", preferences)

    assert "Write all natural-language content in English" in prompt
    assert "Backend engineer" in prompt
    assert "Include type annotations" in prompt
    assert "不得覆盖基础规则" in prompt
    assert prompt.endswith(
        "Only an explicit request for another response language in the current message may override this setting."
    )


def test_english_output_rule_covers_chinese_profile_and_code_comments() -> None:
    preferences = UserPreferences(
        language="en",
        user_context="我是 Java 开发",
        custom_instructions="代码包含注释",
    )

    prompt = build_system_prompt("给我一段背包问题代码", preferences)

    assert "Write all natural-language content in English" in prompt
    assert "code comments" in prompt
    assert "Do not answer in Chinese" in prompt
    assert prompt.rfind("OUTPUT LANGUAGE REQUIREMENT") > prompt.rfind("代码包含注释")


def test_programming_language_is_inferred_from_user_context() -> None:
    preferences = UserPreferences(user_context="我是 Java 开发工程师")

    language, source = detect_programming_language("给我一段冒泡排序代码", preferences)
    prompt = build_system_prompt("给我一段冒泡排序代码", preferences)

    assert (language, source) == ("java", "根据用户背景推断")
    assert "必须使用 Java" in prompt


def test_language_in_current_question_overrides_preference() -> None:
    preferences = UserPreferences(programming_language="java")

    language, source = detect_programming_language("请用 Python 写冒泡排序", preferences)

    assert (language, source) == ("python", "用户当前问题明确指定")


def test_profile_is_learned_and_used_on_later_request() -> None:
    profile = extract_profile("我是 Java 开发工程师")

    language, source = detect_programming_language(
        "给我一段冒泡排序代码", UserPreferences(), profile
    )

    assert profile == ConversationProfile(programming_language="java")
    assert (language, source) == ("java", "根据会话画像推断")


def test_incidental_language_mention_does_not_rewrite_profile() -> None:
    profile = ConversationProfile(programming_language="java")

    updated = extract_profile("Python 和 Java 有什么区别？", profile)

    assert updated == profile


def test_explicit_multiple_skills_include_evidence_and_primary() -> None:
    message = "我是 Java 开发，也会一点 Python"

    skills = extract_explicit_skills(message)

    assert [(item.skill, item.proficiency, item.is_primary) for item in skills] == [
        ("java", "advanced", True),
        ("python", "beginner", False),
    ]
    assert all(item.evidence == message for item in skills)


def test_javascript_does_not_also_match_java() -> None:
    skills = extract_explicit_skills("我主要用 JavaScript 开发")

    assert [item.skill for item in skills] == ["javascript"]


def test_request_body_keeps_user_message_separate_from_preferences() -> None:
    body = build_request_body(
        "用户原始问题",
        "test-model",
        stream=True,
        preferences=UserPreferences(user_context="Python developer"),
    )

    assert body["messages"][1] == {"role": "user", "content": "用户原始问题"}
    assert "Python developer" in body["messages"][0]["content"]
    assert body["stream"] is True


def test_request_body_includes_history_without_duplicating_current_message() -> None:
    body = build_request_body(
        "那应该怎么改？",
        "test-model",
        stream=True,
        context_messages=[
            {"role": "user", "content": "接口报错了"},
            {"role": "assistant", "content": "原因是参数类型不匹配"},
            {"role": "user", "content": "那应该怎么改？"},
        ],
    )

    assert body["messages"][1:] == [
        {"role": "user", "content": "接口报错了"},
        {"role": "assistant", "content": "原因是参数类型不匹配"},
        {"role": "user", "content": "那应该怎么改？"},
    ]


def test_chat_preferences_are_validated() -> None:
    from app.schemas.chat import ChatRequest
    from pydantic import ValidationError

    try:
        ChatRequest(message="test", preferences={"detail_level": "unlimited"})
    except ValidationError:
        pass
    else:
        raise AssertionError("invalid preference should be rejected")
