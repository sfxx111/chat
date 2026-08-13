import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from app.core.exceptions import ConfigurationError, ModelNotAllowedError


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    def __init__(self) -> None:
        self.api_key = os.getenv("LLM_API_KEY")
        self.base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        self.default_model = os.getenv("LLM_MODEL")
        database_path = Path(os.getenv("DATABASE_PATH", "backend/data/ai_demo.db"))
        self.database_path = (
            database_path if database_path.is_absolute() else PROJECT_ROOT / database_path
        )

        configured_models = [
            model.strip()
            for model in os.getenv("LLM_MODELS", "").split(",")
            if model.strip()
        ]
        if self.default_model and self.default_model not in configured_models:
            configured_models.insert(0, self.default_model)

        self.allowed_models = configured_models

    def ensure_llm_ready(self) -> None:
        missing = []
        if not self.api_key:
            missing.append("LLM_API_KEY")
        if not self.base_url:
            missing.append("LLM_BASE_URL")
        if not self.default_model:
            missing.append("LLM_MODEL")

        if missing:
            raise ConfigurationError(
                f"缺少模型配置：{', '.join(missing)}"
            )

    def resolve_model(self, requested_model: Optional[str]) -> str:
        self.ensure_llm_ready()
        selected_model = requested_model or self.default_model

        if not selected_model:
            raise ConfigurationError("缺少默认模型配置")
        if selected_model not in self.allowed_models:
            raise ModelNotAllowedError("请求的模型不在允许列表中")

        return selected_model


settings = Settings()
