from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.config import settings
from app.core.security import hash_password, hash_session_token


DEMO_USERS = (
    ("00000000-0000-0000-0000-000000000001", "admin", "管理员", "admin123"),
    ("00000000-0000-0000-0000-000000000002", "demo", "演示用户", "demo123"),
    ("00000000-0000-0000-0000-000000000003", "java", "Java 开发", "java123"),
)
DEMO_USER_ID = DEMO_USERS[1][0]


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def initialize(self) -> None:
        with self._lock, self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    response_language TEXT NOT NULL DEFAULT 'zh-CN',
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CHECK (response_language IN ('zh-CN', 'en'))
                );

                CREATE TABLE IF NOT EXISTS user_skills (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    skill TEXT NOT NULL,
                    proficiency TEXT NOT NULL DEFAULT 'intermediate',
                    source TEXT NOT NULL DEFAULT 'explicit',
                    confidence REAL NOT NULL DEFAULT 1.0,
                    evidence TEXT NOT NULL,
                    is_primary INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, skill),
                    CHECK (proficiency IN ('beginner', 'intermediate', 'advanced')),
                    CHECK (source IN ('explicit', 'settings', 'inferred', 'imported')),
                    CHECK (confidence >= 0.0 AND confidence <= 1.0),
                    CHECK (is_primary IN (0, 1))
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'completed',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS chat_tasks (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    assistant_message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
                    message TEXT NOT NULL,
                    model TEXT NOT NULL,
                    status TEXT NOT NULL,
                    content TEXT NOT NULL DEFAULT '',
                    error TEXT,
                    last_event_id INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS task_events (
                    task_id TEXT NOT NULL REFERENCES chat_tasks(id) ON DELETE CASCADE,
                    event_id INTEGER NOT NULL,
                    event TEXT NOT NULL,
                    data TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (task_id, event_id)
                );

                CREATE TABLE IF NOT EXISTS interviews (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    company TEXT NOT NULL,
                    role TEXT NOT NULL,
                    interview_at TEXT NOT NULL,
                    interview_type TEXT NOT NULL DEFAULT 'online',
                    status TEXT NOT NULL DEFAULT 'scheduled',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CHECK (interview_type IN ('online', 'onsite', 'phone', 'other')),
                    CHECK (status IN ('scheduled', 'completed', 'cancelled'))
                );

                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_conversations_updated
                    ON conversations(updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_user_skills_user
                    ON user_skills(user_id, is_primary DESC, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_interviews_user_time
                    ON interviews(user_id, interview_at);
                """
            )

            for user_id, username, display_name, password in DEMO_USERS:
                existing_user = connection.execute(
                    "SELECT id FROM users WHERE username=?", (username,)
                ).fetchone()
                if not existing_user:
                    connection.execute(
                        "INSERT INTO users(id, username, display_name, password_hash) VALUES (?, ?, ?, ?)",
                        (user_id, username, display_name, hash_password(password)),
                    )
                connection.execute(
                    "INSERT OR IGNORE INTO user_preferences(user_id) VALUES (?)",
                    (user_id,),
                )

            conversation_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(conversations)")
            }
            if "profile" not in conversation_columns:
                connection.execute(
                    "ALTER TABLE conversations ADD COLUMN profile TEXT NOT NULL DEFAULT '{}'"
                )
            if "user_id" not in conversation_columns:
                connection.execute("ALTER TABLE conversations ADD COLUMN user_id TEXT")
                connection.execute(
                    "UPDATE conversations SET user_id=? WHERE user_id IS NULL",
                    (DEMO_USER_ID,),
                )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_conversations_user_updated "
                "ON conversations(user_id, updated_at DESC)"
            )

            legacy_profile_table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='user_profiles'"
            ).fetchone()
            if legacy_profile_table:
                legacy_profiles = connection.execute(
                    "SELECT user_id, programming_language, response_language FROM user_profiles"
                ).fetchall()
                for item in legacy_profiles:
                    connection.execute(
                        "UPDATE user_preferences SET response_language=? WHERE user_id=?",
                        (item["response_language"], item["user_id"]),
                    )
                    if item["programming_language"]:
                        connection.execute(
                            "INSERT OR IGNORE INTO user_skills("
                            "id, user_id, skill, proficiency, source, confidence, evidence, is_primary"
                            ") VALUES (?, ?, ?, 'intermediate', 'explicit', 1.0, ?, 1)",
                            (
                                str(uuid4()),
                                item["user_id"],
                                item["programming_language"],
                                "由旧版账号画像迁移",
                            ),
                        )
                connection.execute("DROP TABLE user_profiles")

            profiles_to_backfill = connection.execute(
                "SELECT c.user_id, c.profile FROM conversations c "
                "WHERE c.profile != '{}' AND NOT EXISTS ("
                "SELECT 1 FROM user_skills s WHERE s.user_id=c.user_id) "
                "ORDER BY c.updated_at DESC"
            ).fetchall()
            backfilled_users: set[str] = set()
            for item in profiles_to_backfill:
                if item["user_id"] in backfilled_users:
                    continue
                try:
                    language = json.loads(item["profile"]).get("programming_language")
                except (json.JSONDecodeError, TypeError):
                    language = None
                if language in {"java", "python", "javascript", "typescript", "go", "cpp"}:
                    connection.execute(
                        "INSERT INTO user_skills("
                        "id, user_id, skill, proficiency, source, confidence, evidence, is_primary"
                        ") VALUES (?, ?, ?, 'intermediate', 'explicit', 1.0, ?, 1)",
                        (
                            str(uuid4()),
                            item["user_id"],
                            language,
                            "由旧版会话画像迁移",
                        ),
                    )
                    backfilled_users.add(item["user_id"])

            interrupted = connection.execute(
                "SELECT id, last_event_id, assistant_message_id FROM chat_tasks "
                "WHERE status IN ('pending', 'running')"
            ).fetchall()
            for task in interrupted:
                event_id = task["last_event_id"] + 1
                error = "服务重启，生成任务已中断，请重新生成"
                connection.execute(
                    "INSERT INTO task_events(task_id, event_id, event, data) VALUES (?, ?, 'error', ?)",
                    (task["id"], event_id, json.dumps({"message": error}, ensure_ascii=False)),
                )
                connection.execute(
                    "UPDATE chat_tasks SET status='failed', error=?, last_event_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (error, event_id, task["id"]),
                )
                connection.execute(
                    "UPDATE messages SET status='failed' WHERE id=?",
                    (task["assistant_message_id"],),
                )

    def create_generation(
        self, user_id: str, message: str, model: str, conversation_id: str | None
    ) -> dict[str, str]:
        with self._lock, self.connect() as connection:
            if conversation_id:
                existing = connection.execute(
                    "SELECT id FROM conversations WHERE id=? AND user_id=?",
                    (conversation_id, user_id),
                ).fetchone()
                if not existing:
                    raise ValueError("会话不存在")
            else:
                conversation_id = str(uuid4())
                title = message.strip().replace("\n", " ")[:28] or "新对话"
                connection.execute(
                    "INSERT INTO conversations(id, user_id, title) VALUES (?, ?, ?)",
                    (conversation_id, user_id, title),
                )

            user_message_id = str(uuid4())
            assistant_message_id = str(uuid4())
            task_id = str(uuid4())
            connection.execute(
                "INSERT INTO messages(id, conversation_id, role, content) VALUES (?, ?, 'user', ?)",
                (user_message_id, conversation_id, message),
            )
            connection.execute(
                "INSERT INTO messages(id, conversation_id, role, content, status) VALUES (?, ?, 'assistant', '', 'generating')",
                (assistant_message_id, conversation_id),
            )
            connection.execute(
                "INSERT INTO chat_tasks(id, conversation_id, assistant_message_id, message, model, status) "
                "VALUES (?, ?, ?, ?, ?, 'pending')",
                (task_id, conversation_id, assistant_message_id, message, model),
            )
            connection.execute(
                "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (conversation_id,),
            )
            return {
                "task_id": task_id,
                "conversation_id": conversation_id,
                "user_message_id": user_message_id,
                "assistant_message_id": assistant_message_id,
            }

    def update_task_status(self, task_id: str, status: str, error: str | None = None) -> None:
        with self._lock, self.connect() as connection:
            connection.execute(
                "UPDATE chat_tasks SET status=?, error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (status, error, task_id),
            )

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._lock, self.connect() as connection:
            row = connection.execute(
                "SELECT u.id, u.username, u.display_name, u.password_hash, "
                "(SELECT skill FROM user_skills s WHERE s.user_id=u.id "
                " ORDER BY s.is_primary DESC, s.confidence DESC, s.updated_at DESC LIMIT 1) "
                "AS programming_language, p.response_language "
                "FROM users u JOIN user_preferences p ON p.user_id=u.id WHERE u.username=?",
                (username,),
            ).fetchone()
            return dict(row) if row else None

    def create_auth_session(self, user_id: str, token: str) -> None:
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        with self._lock, self.connect() as connection:
            connection.execute(
                "DELETE FROM auth_sessions WHERE expires_at <= ?",
                (datetime.now(timezone.utc).isoformat(),),
            )
            connection.execute(
                "INSERT INTO auth_sessions(token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (hash_session_token(token), user_id, expires_at.isoformat()),
            )

    def get_user_by_session(self, token: str) -> dict[str, Any] | None:
        with self._lock, self.connect() as connection:
            row = connection.execute(
                "SELECT u.id, u.username, u.display_name, "
                "(SELECT skill FROM user_skills sk WHERE sk.user_id=u.id "
                " ORDER BY sk.is_primary DESC, sk.confidence DESC, sk.updated_at DESC LIMIT 1) "
                "AS programming_language, p.response_language "
                "FROM auth_sessions s JOIN users u ON u.id=s.user_id "
                "JOIN user_preferences p ON p.user_id=u.id "
                "WHERE s.token_hash=? AND s.expires_at > ?",
                (hash_session_token(token), datetime.now(timezone.utc).isoformat()),
            ).fetchone()
            return dict(row) if row else None

    def get_user_profile(self, user_id: str) -> dict[str, Any]:
        with self._lock, self.connect() as connection:
            row = connection.execute(
                "SELECT (SELECT skill FROM user_skills s WHERE s.user_id=p.user_id "
                "ORDER BY s.is_primary DESC, s.confidence DESC, s.updated_at DESC LIMIT 1) "
                "AS programming_language, p.response_language "
                "FROM user_preferences p WHERE p.user_id=?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else {
                "programming_language": None,
                "response_language": "zh-CN",
            }

    def upsert_user_skill(
        self,
        user_id: str,
        skill: str,
        proficiency: str,
        evidence: str,
        is_primary: bool,
    ) -> None:
        with self._lock, self.connect() as connection:
            if is_primary:
                connection.execute(
                    "UPDATE user_skills SET is_primary=0 WHERE user_id=?",
                    (user_id,),
                )
            connection.execute(
                "INSERT INTO user_skills("
                "id, user_id, skill, proficiency, source, confidence, evidence, is_primary"
                ") VALUES (?, ?, ?, ?, 'explicit', 1.0, ?, ?) "
                "ON CONFLICT(user_id, skill) DO UPDATE SET "
                "proficiency=excluded.proficiency, source='explicit', confidence=1.0, "
                "evidence=excluded.evidence, is_primary=excluded.is_primary, "
                "updated_at=CURRENT_TIMESTAMP",
                (
                    str(uuid4()),
                    user_id,
                    skill,
                    proficiency,
                    evidence,
                    int(is_primary),
                ),
            )

    def list_user_skills(self, user_id: str) -> list[dict[str, Any]]:
        with self._lock, self.connect() as connection:
            rows = connection.execute(
                "SELECT skill, proficiency, source, confidence, evidence, is_primary, updated_at "
                "FROM user_skills WHERE user_id=? "
                "ORDER BY is_primary DESC, confidence DESC, updated_at DESC",
                (user_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def update_user_profile(
        self,
        user_id: str,
        response_language: str | None = None,
    ) -> None:
        assignments: list[str] = []
        values: list[Any] = []
        if response_language is not None:
            assignments.append("response_language=?")
            values.append(response_language)
        if not assignments:
            return
        assignments.append("updated_at=CURRENT_TIMESTAMP")
        values.append(user_id)
        with self._lock, self.connect() as connection:
            connection.execute(
                f"UPDATE user_preferences SET {', '.join(assignments)} WHERE user_id=?",
                values,
            )

    def delete_auth_session(self, token: str) -> None:
        with self._lock, self.connect() as connection:
            connection.execute(
                "DELETE FROM auth_sessions WHERE token_hash=?",
                (hash_session_token(token),),
            )

    def get_conversation_profile(
        self, conversation_id: str, user_id: str | None = None
    ) -> dict[str, Any]:
        with self._lock, self.connect() as connection:
            query = "SELECT profile FROM conversations WHERE id=?"
            parameters: tuple[Any, ...] = (conversation_id,)
            if user_id:
                query += " AND user_id=?"
                parameters += (user_id,)
            row = connection.execute(query, parameters).fetchone()
            if not row:
                return {}
            try:
                return json.loads(row["profile"] or "{}")
            except (json.JSONDecodeError, TypeError):
                return {}

    def update_conversation_profile(
        self, conversation_id: str, profile: dict[str, Any]
    ) -> None:
        with self._lock, self.connect() as connection:
            connection.execute(
                "UPDATE conversations SET profile=? WHERE id=?",
                (json.dumps(profile, ensure_ascii=False), conversation_id),
            )

    def append_event(
        self,
        task_id: str,
        assistant_message_id: str,
        event_id: int,
        event: str,
        data: dict[str, str],
        content: str,
        status: str,
        error: str | None,
    ) -> None:
        message_status = "generating"
        if status == "completed":
            message_status = "completed"
        elif status in {"failed", "cancelled"}:
            message_status = status

        with self._lock, self.connect() as connection:
            connection.execute(
                "INSERT INTO task_events(task_id, event_id, event, data) VALUES (?, ?, ?, ?)",
                (task_id, event_id, event, json.dumps(data, ensure_ascii=False)),
            )
            connection.execute(
                "UPDATE chat_tasks SET status=?, content=?, error=?, last_event_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (status, content, error, event_id, task_id),
            )
            connection.execute(
                "UPDATE messages SET content=?, status=? WHERE id=?",
                (content, message_status, assistant_message_id),
            )
            connection.execute(
                "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP "
                "WHERE id=(SELECT conversation_id FROM chat_tasks WHERE id=?)",
                (task_id,),
            )

    def get_task(
        self, task_id: str, user_id: str | None = None
    ) -> dict[str, Any] | None:
        with self._lock, self.connect() as connection:
            query = (
                "SELECT t.* FROM chat_tasks t "
                "JOIN conversations c ON c.id=t.conversation_id WHERE t.id=?"
            )
            parameters: tuple[Any, ...] = (task_id,)
            if user_id:
                query += " AND c.user_id=?"
                parameters += (user_id,)
            row = connection.execute(query, parameters).fetchone()
            if not row:
                return None
            result = dict(row)
            events = connection.execute(
                "SELECT event_id, event, data FROM task_events WHERE task_id=? ORDER BY event_id",
                (task_id,),
            ).fetchall()
            result["events"] = [
                {"id": item["event_id"], "event": item["event"], "data": json.loads(item["data"])}
                for item in events
            ]
            return result

    def list_conversations(self, user_id: str) -> list[dict[str, Any]]:
        with self._lock, self.connect() as connection:
            rows = connection.execute(
                "SELECT c.id, c.title, c.created_at, c.updated_at, "
                "(SELECT content FROM messages WHERE conversation_id=c.id ORDER BY created_at DESC, rowid DESC LIMIT 1) AS preview "
                "FROM conversations c WHERE c.user_id=? ORDER BY c.updated_at DESC",
                (user_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_conversation(
        self, conversation_id: str, user_id: str | None = None
    ) -> dict[str, Any] | None:
        with self._lock, self.connect() as connection:
            query = "SELECT * FROM conversations WHERE id=?"
            parameters: tuple[Any, ...] = (conversation_id,)
            if user_id:
                query += " AND user_id=?"
                parameters += (user_id,)
            conversation = connection.execute(query, parameters).fetchone()
            if not conversation:
                return None
            messages = connection.execute(
                "SELECT id, role, content, status, created_at FROM messages "
                "WHERE conversation_id=? ORDER BY created_at, rowid",
                (conversation_id,),
            ).fetchall()
            result = dict(conversation)
            result["messages"] = [dict(message) for message in messages]
            return result

    def get_context_messages(
        self,
        conversation_id: str,
        user_id: str,
        max_messages: int = 20,
        max_characters: int = 12_000,
    ) -> list[dict[str, str]]:
        with self._lock, self.connect() as connection:
            owned = connection.execute(
                "SELECT id FROM conversations WHERE id=? AND user_id=?",
                (conversation_id, user_id),
            ).fetchone()
            if not owned:
                return []
            rows = connection.execute(
                "SELECT role, content FROM messages "
                "WHERE conversation_id=? AND content != '' "
                "AND (role='user' OR status='completed') "
                "ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (conversation_id, max_messages),
            ).fetchall()

        selected: list[dict[str, str]] = []
        used_characters = 0
        for row in rows:
            content = row["content"]
            if selected and used_characters + len(content) > max_characters:
                break
            selected.append({"role": row["role"], "content": content})
            used_characters += len(content)
        selected.reverse()
        while selected and selected[0]["role"] == "assistant":
            selected.pop(0)
        return selected

    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        with self._lock, self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM conversations WHERE id=? AND user_id=?",
                (conversation_id, user_id),
            )
            return cursor.rowcount > 0

    def create_interview(
        self,
        user_id: str,
        company: str,
        role: str,
        interview_at: str,
        interview_type: str,
        notes: str,
    ) -> dict[str, Any]:
        interview_id = str(uuid4())
        with self._lock, self.connect() as connection:
            connection.execute(
                "INSERT INTO interviews(id, user_id, company, role, interview_at, interview_type, notes) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    interview_id,
                    user_id,
                    company,
                    role,
                    interview_at,
                    interview_type,
                    notes,
                ),
            )
            row = connection.execute(
                "SELECT * FROM interviews WHERE id=? AND user_id=?",
                (interview_id, user_id),
            ).fetchone()
            return dict(row)

    def list_interviews(self, user_id: str) -> list[dict[str, Any]]:
        with self._lock, self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM interviews WHERE user_id=? "
                "ORDER BY status='scheduled' DESC, interview_at ASC",
                (user_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def update_interview_status(
        self, user_id: str, interview_id: str, status: str, notes: str | None = None
    ) -> dict[str, Any] | None:
        assignments = ["status=?", "updated_at=CURRENT_TIMESTAMP"]
        values: list[Any] = [status]
        if notes is not None:
            assignments.insert(1, "notes=?")
            values.append(notes)
        values.extend([interview_id, user_id])
        with self._lock, self.connect() as connection:
            connection.execute(
                f"UPDATE interviews SET {', '.join(assignments)} WHERE id=? AND user_id=?",
                values,
            )
            row = connection.execute(
                "SELECT * FROM interviews WHERE id=? AND user_id=?",
                (interview_id, user_id),
            ).fetchone()
            return dict(row) if row else None

    def delete_interview(self, user_id: str, interview_id: str) -> bool:
        with self._lock, self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM interviews WHERE id=? AND user_id=?",
                (interview_id, user_id),
            )
            return cursor.rowcount > 0


database = Database(settings.database_path)
