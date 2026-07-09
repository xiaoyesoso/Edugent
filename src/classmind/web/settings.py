from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    jwt_secret: str = "dev"
    # 默认 false：只要配置了真实 API Key，就优先走真实 Agent。
    # 显式 CLASSMIND_FAKE_MODE=1 才会启用 fake 模式。
    fake_mode: bool = False

    class Config:
        env_prefix = "CLASSMIND_"


def get_settings() -> Settings:
    return Settings()
