import asyncio

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.core.exceptions import LLMServiceError
from app.services import agent
from app.services.chat_tasks import ChatTask, ChatTaskStore, chat_task_store


client = TestClient(app)


@pytest.fixture(autouse=True)
def login_demo_user():
    response = client.post(
        "/api/auth/login",
        json={"username": "demo", "password": "demo123"},
    )
    assert response.status_code == 200
    yield
    client.post("/api/auth/logout")


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_protected_api_requires_login() -> None:
    anonymous = TestClient(app)
    assert anonymous.get("/api/conversations").status_code == 401
    assert anonymous.get("/api/models").status_code == 401


def test_login_rejects_wrong_password() -> None:
    anonymous = TestClient(app)
    response = anonymous.post(
        "/api/auth/login",
        json={"username": "demo", "password": "wrong"},
    )
    assert response.status_code == 401


def test_login_cookie_restores_current_user() -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["username"] == "demo"


def test_response_language_is_saved_to_account() -> None:
    updated = client.patch(
        "/api/auth/preferences", json={"response_language": "en"}
    )
    assert updated.status_code == 200
    assert updated.json()["response_language"] == "en"

    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login", json={"username": "demo", "password": "demo123"}
    )
    assert client.get("/api/auth/me").json()["response_language"] == "en"
    client.patch("/api/auth/preferences", json={"response_language": "zh-CN"})


def test_models_do_not_expose_credentials() -> None:
    response = client.get("/api/models")
    assert response.status_code == 200
    assert "models" in response.json()
    assert "api_key" not in response.json()


def test_interview_schedule_crud() -> None:
    created = client.post(
        "/api/career/interviews",
        json={
            "company": "Example",
            "role": "后端实习生",
            "interview_at": "2026-08-20T10:00",
            "interview_type": "online",
            "notes": "重点准备 FastAPI 项目",
        },
    )
    assert created.status_code == 201
    item = created.json()
    assert item["company"] == "Example"
    assert item["status"] == "scheduled"

    listed = client.get("/api/career/interviews")
    assert listed.status_code == 200
    assert any(interview["id"] == item["id"] for interview in listed.json())

    updated = client.patch(
        f"/api/career/interviews/{item['id']}",
        json={"status": "completed", "notes": "一面已完成"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "completed"
    assert updated.json()["notes"] == "一面已完成"

    deleted = client.delete(f"/api/career/interviews/{item['id']}")
    assert deleted.status_code == 204


def test_stream_rejects_model_outside_allowlist() -> None:
    response = client.post(
        "/api/chat/tasks",
        json={"message": "test", "model": "not-allowed-model"},
    )
    assert response.status_code == 400


def configure_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.routes.chat.settings.api_key", "test-key")
    monkeypatch.setattr("app.api.routes.chat.settings.base_url", "https://example.test")
    monkeypatch.setattr("app.api.routes.chat.settings.default_model", "test-model")
    monkeypatch.setattr("app.api.routes.chat.settings.allowed_models", ["test-model"])


def test_task_stream_can_replay_after_event_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)

    async def fake_stream(message: str, model: str, preferences=None, profile=None, context_messages=None):
        for content in ["你", "好"]:
            yield content

    monkeypatch.setattr(agent.llm, "stream_completion", fake_stream)
    created = client.post(
        "/api/chat/tasks", json={"message": "test", "model": "test-model"}
    )
    assert created.status_code == 202
    task_id = created.json()["task_id"]

    first_stream = client.get(f"/api/chat/tasks/{task_id}/stream")
    assert "id: 1\nevent: message\ndata: {\"content\": \"你\"}" in first_stream.text
    assert "event: done" in first_stream.text

    replay = client.get(f"/api/chat/tasks/{task_id}/stream?after=1")
    assert 'data: {"content": "你"}' not in replay.text
    assert 'data: {"content": "好"}' in replay.text
    assert "event: done" in replay.text

    snapshot = client.get(f"/api/chat/tasks/{task_id}")
    assert snapshot.json()["status"] == "completed"
    assert snapshot.json()["content"] == "你好"

    chat_task_store._tasks.pop(task_id, None)
    restored = client.get(f"/api/chat/tasks/{task_id}")
    assert restored.json()["content"] == "你好"

    conversation_id = created.json()["conversation_id"]
    conversations = client.get("/api/conversations")
    assert conversations.status_code == 200
    detail = client.get(f"/api/conversations/{conversation_id}")
    assert [message["role"] for message in detail.json()["messages"]] == [
        "user",
        "assistant",
    ]
    assert detail.json()["messages"][-1]["content"] == "你好"

    deleted = client.delete(f"/api/conversations/{conversation_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/conversations/{conversation_id}").status_code == 404


def test_failed_task_is_available_as_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)

    async def failed_stream(message: str, model: str, preferences=None, profile=None, context_messages=None):
        if False:
            yield ""
        raise LLMServiceError("模型暂时不可用")

    monkeypatch.setattr(agent.llm, "stream_completion", failed_stream)
    created = client.post(
        "/api/chat/tasks", json={"message": "test", "model": "test-model"}
    )
    task_id = created.json()["task_id"]
    stream = client.get(f"/api/chat/tasks/{task_id}/stream")
    assert "event: error" in stream.text
    assert "模型暂时不可用" in stream.text

    snapshot = client.get(f"/api/chat/tasks/{task_id}").json()
    assert snapshot["status"] == "failed"
    assert snapshot["error"] == "模型暂时不可用"


def test_subscription_sends_heartbeat_while_task_is_idle() -> None:
    async def receive_heartbeat() -> None:
        store = ChatTaskStore()
        task = ChatTask(
            id="idle-task",
            user_id="test-user",
            conversation_id="conversation",
            assistant_message_id="assistant",
            message="test",
            model="test-model",
        )
        task.status = "running"
        subscription = store.subscribe(task, 0, heartbeat_seconds=0.01)
        event = await subscription.__anext__()
        assert event is None

    asyncio.run(receive_heartbeat())


def test_conversation_profile_is_reused_on_later_task(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)
    received_languages: list = []

    async def capture_profile(message: str, model: str, preferences=None, profile=None, context_messages=None):
        received_languages.append(profile.programming_language if profile else None)
        yield "ok"

    monkeypatch.setattr(agent.llm, "stream_completion", capture_profile)
    first = client.post(
        "/api/chat/tasks",
        json={"message": "我是 Java 开发", "model": "test-model"},
    )
    first_task_id = first.json()["task_id"]
    conversation_id = first.json()["conversation_id"]
    client.get(f"/api/chat/tasks/{first_task_id}/stream")

    second = client.post(
        "/api/chat/tasks",
        json={
            "message": "给我一段冒泡排序代码",
            "model": "test-model",
            "conversation_id": conversation_id,
        },
    )
    client.get(f"/api/chat/tasks/{second.json()['task_id']}/stream")

    assert received_languages == ["java", "java"]
    client.delete(f"/api/conversations/{conversation_id}")


def test_conversations_are_isolated_between_users(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)

    async def fake_stream(message: str, model: str, preferences=None, profile=None, context_messages=None):
        yield "ok"

    monkeypatch.setattr(agent.llm, "stream_completion", fake_stream)
    created = client.post(
        "/api/chat/tasks", json={"message": "demo secret", "model": "test-model"}
    ).json()
    client.get(f"/api/chat/tasks/{created['task_id']}/stream")

    admin = TestClient(app)
    assert admin.post(
        "/api/auth/login",
        json={"username": "admin", "password": "admin123"},
    ).status_code == 200
    assert admin.get(f"/api/conversations/{created['conversation_id']}").status_code == 404
    assert admin.get(f"/api/chat/tasks/{created['task_id']}").status_code == 404
    assert admin.delete(f"/api/conversations/{created['conversation_id']}").status_code == 404

    client.delete(f"/api/conversations/{created['conversation_id']}")


def test_programming_profile_is_reused_across_conversations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)
    java_client = TestClient(app)
    java_client.post(
        "/api/auth/login", json={"username": "java", "password": "java123"}
    )
    received_languages: list = []

    async def capture_profile(message: str, model: str, preferences=None, profile=None, context_messages=None):
        received_languages.append(profile.programming_language if profile else None)
        yield "ok"

    monkeypatch.setattr(agent.llm, "stream_completion", capture_profile)
    first = java_client.post(
        "/api/chat/tasks",
        json={"message": "我是 Python 开发", "model": "test-model"},
    ).json()
    java_client.get(f"/api/chat/tasks/{first['task_id']}/stream")

    second = java_client.post(
        "/api/chat/tasks",
        json={"message": "给我一段冒泡排序代码", "model": "test-model"},
    ).json()
    java_client.get(f"/api/chat/tasks/{second['task_id']}/stream")

    assert first["conversation_id"] != second["conversation_id"]
    assert received_languages == ["python", "python"]
    java_client.delete(f"/api/conversations/{first['conversation_id']}")
    java_client.delete(f"/api/conversations/{second['conversation_id']}")


def test_explicit_skills_are_visible_with_source_and_confidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)
    admin = TestClient(app)
    admin.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )

    async def fake_stream(message: str, model: str, preferences=None, profile=None, context_messages=None):
        yield "ok"

    monkeypatch.setattr(agent.llm, "stream_completion", fake_stream)
    created = admin.post(
        "/api/chat/tasks",
        json={
            "message": "我是 Java 开发，也会一点 Python",
            "model": "test-model",
        },
    ).json()
    admin.get(f"/api/chat/tasks/{created['task_id']}/stream")

    skills = admin.get("/api/auth/skills").json()
    by_name = {item["skill"]: item for item in skills}
    assert by_name["java"]["is_primary"] is True
    assert by_name["java"]["proficiency"] == "advanced"
    assert by_name["python"]["proficiency"] == "beginner"
    assert by_name["python"]["source"] == "explicit"
    assert by_name["python"]["confidence"] == 1.0
    assert by_name["python"]["evidence"] == "我是 Java 开发，也会一点 Python"
    admin.delete(f"/api/conversations/{created['conversation_id']}")


def test_later_turn_receives_previous_conversation_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure_model(monkeypatch)
    received_contexts: list = []

    async def capture_context(message: str, model: str, preferences=None, profile=None, context_messages=None):
        received_contexts.append(context_messages)
        yield "第一个回答" if len(received_contexts) == 1 else "第二个回答"

    monkeypatch.setattr(agent.llm, "stream_completion", capture_context)
    first = client.post(
        "/api/chat/tasks",
        json={"message": "接口为什么报错？", "model": "test-model"},
    ).json()
    client.get(f"/api/chat/tasks/{first['task_id']}/stream")

    second = client.post(
        "/api/chat/tasks",
        json={
            "message": "那应该怎么改？",
            "model": "test-model",
            "conversation_id": first["conversation_id"],
        },
    ).json()
    client.get(f"/api/chat/tasks/{second['task_id']}/stream")

    assert received_contexts[0] == [
        {"role": "user", "content": "接口为什么报错？"}
    ]
    assert received_contexts[1] == [
        {"role": "user", "content": "接口为什么报错？"},
        {"role": "assistant", "content": "第一个回答"},
        {"role": "user", "content": "那应该怎么改？"},
    ]
    client.delete(f"/api/conversations/{first['conversation_id']}")
