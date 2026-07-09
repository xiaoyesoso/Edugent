"""agent_factory 单元测试。

验证：
- create_model() 在有 API Key 时返回 OpenAIChatModel 实例
- create_model() 在无 API Key 时返回 None（fake 模式不崩溃）
- create_agent() 在有 API Key 时返回 Agent 实例
- create_agent() 在无 API Key 时返回 None（fake 模式不崩溃）
"""
from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from agentscope.agent import Agent
from agentscope.model import OpenAIChatModel

from classmind.runtime.agent_factory import (
    create_agent,
    create_model,
    get_api_key,
    has_api_key,
)


class TestCreateModel:
    def test_create_model_with_api_key(self) -> None:
        """有 API Key 时返回 OpenAIChatModel 实例。"""
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": "sk-test-fake"}):
            model = create_model()
            assert model is not None
            assert isinstance(model, OpenAIChatModel)

    def test_create_model_without_api_key(self) -> None:
        """无 API Key 时返回 None，不崩溃。"""
        with patch.dict(os.environ, {}, clear=True):
            # 确保 SILICONFLOW_API_KEY 不存在
            os.environ.pop("SILICONFLOW_API_KEY", None)
            model = create_model()
            assert model is None

    def test_create_model_with_empty_api_key(self) -> None:
        """空 API Key 时返回 None。"""
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": ""}):
            model = create_model()
            assert model is None


class TestCreateAgent:
    def test_create_agent_with_api_key(self) -> None:
        """有 API Key 时返回 Agent 实例。"""
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": "sk-test-fake"}):
            agent = create_agent()
            assert agent is not None
            assert isinstance(agent, Agent)

    def test_create_agent_without_api_key(self) -> None:
        """无 API Key 时返回 None，不崩溃。"""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SILICONFLOW_API_KEY", None)
            agent = create_agent()
            assert agent is None

    def test_create_agent_with_empty_api_key(self) -> None:
        """空 API Key 时返回 None。"""
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": ""}):
            agent = create_agent()
            assert agent is None

    def test_create_agent_custom_params(self) -> None:
        """自定义参数能正确传入。"""
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": "sk-test-fake"}):
            agent = create_agent(
                name="TestAgent",
                system_prompt="你是一个测试 Agent",
                max_iters=5,
            )
            assert agent is not None
            assert isinstance(agent, Agent)


class TestApiKeyHelpers:
    def test_get_api_key_returns_value(self) -> None:
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": "sk-test-123"}):
            assert get_api_key() == "sk-test-123"

    def test_get_api_key_returns_empty_when_missing(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SILICONFLOW_API_KEY", None)
            assert get_api_key() == ""

    def test_has_api_key_true(self) -> None:
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": "sk-test"}):
            assert has_api_key() is True

    def test_has_api_key_false_when_missing(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SILICONFLOW_API_KEY", None)
            assert has_api_key() is False

    def test_has_api_key_false_when_empty(self) -> None:
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": ""}):
            assert has_api_key() is False

    def test_has_api_key_false_when_whitespace(self) -> None:
        with patch.dict(os.environ, {"SILICONFLOW_API_KEY": "   "}):
            assert has_api_key() is False
