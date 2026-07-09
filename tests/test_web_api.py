"""Web API 薄封装层测试。

验证：
- GET /health 返回 200
- POST /api/v1/agent/invoke 返回 Planning + 结果
- POST /api/v1/agent/invoke/stream 返回 SSE 流（5 段）
- GET /api/v1/eval/metrics 返回 7 项指标
- 响应头包含 X-Trace-Id
"""
from __future__ import annotations

import json

import httpx
import pytest
from httpx import ASGITransport

from classmind.web.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


class TestHealth:
    async def test_health_returns_200(self, client: httpx.AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "DeepAgents"
        assert data["version"] == "0.1.0"

    async def test_health_has_trace_id(self, client: httpx.AsyncClient):
        response = await client.get("/health")
        assert "X-Trace-Id" in response.headers
        assert response.headers["X-Trace-Id"]  # 非空

    async def test_trace_id_echoed_from_header(self, client: httpx.AsyncClient):
        response = await client.get("/health", headers={"X-Trace-Id": "my-trace-123"})
        assert response.headers["X-Trace-Id"] == "my-trace-123"


class TestAgentInvoke:
    async def test_invoke_returns_planning_and_result(
        self, client: httpx.AsyncClient
    ):
        response = await client.post(
            "/api/v1/agent/invoke",
            json={"task": "解方程 2x + 5 = 13", "scenario": "self_study"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "planning" in data
        assert isinstance(data["planning"], list)
        assert len(data["planning"]) > 0
        assert "result" in data
        assert "trace_id" in data
        # result 内含 parsed_question / kg / tutor_output
        result = data["result"]
        assert "parsed_question" in result
        assert "kg" in result
        assert "tutor_output" in result

    async def test_invoke_has_trace_id(self, client: httpx.AsyncClient):
        response = await client.post(
            "/api/v1/agent/invoke",
            json={"task": "test", "scenario": "self_study"},
        )
        assert "X-Trace-Id" in response.headers

    async def test_invoke_default_scenario(self, client: httpx.AsyncClient):
        response = await client.post(
            "/api/v1/agent/invoke",
            json={"task": "解方程 2x + 5 = 13"},
        )
        assert response.status_code == 200
        assert response.json()["success"] is True


class TestAgentInvokeStream:
    async def test_stream_returns_5_segments(self, client: httpx.AsyncClient):
        async with client.stream(
            "POST",
            "/api/v1/agent/invoke/stream",
            json={"task": "解方程 2x + 5 = 13", "scenario": "self_study"},
        ) as response:
            assert response.status_code == 200
            events = []
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    events.append(json.loads(line[len("data: ") :]))
            assert len(events) == 5
            steps = [e["step"] for e in events]
            assert steps == ["restate", "thinking", "steps", "answer", "review"]
            # 每段都有 content
            for e in events:
                assert "content" in e
                assert e["content"]

    async def test_stream_has_trace_id(self, client: httpx.AsyncClient):
        async with client.stream(
            "POST",
            "/api/v1/agent/invoke/stream",
            json={"task": "test", "scenario": "self_study"},
        ) as response:
            assert "X-Trace-Id" in response.headers
            # 消费 body 避免警告
            async for _ in response.aiter_lines():
                pass

    async def test_stream_trace_id_echoed(self, client: httpx.AsyncClient):
        async with client.stream(
            "POST",
            "/api/v1/agent/invoke/stream",
            json={"task": "test", "scenario": "self_study"},
            headers={"X-Trace-Id": "stream-trace-456"},
        ) as response:
            assert response.headers["X-Trace-Id"] == "stream-trace-456"
            async for _ in response.aiter_lines():
                pass


class TestEvalMetrics:
    async def test_metrics_returns_7(self, client: httpx.AsyncClient):
        response = await client.get("/api/v1/eval/metrics")
        assert response.status_code == 200
        data = response.json()
        assert "metrics" in data
        assert len(data["metrics"]) == 7
        expected_metrics = {
            "end_to_end_success_rate",
            "planning_correctness_rate",
            "tool_call_accuracy",
            "schema_validation_rate",
            "safety_test_pass_rate",
            "p95_latency_ms",
            "code_coverage",
        }
        actual_metrics = {m["metric"] for m in data["metrics"]}
        assert actual_metrics == expected_metrics

    async def test_metrics_has_trace_id(self, client: httpx.AsyncClient):
        response = await client.get("/api/v1/eval/metrics")
        assert "X-Trace-Id" in response.headers

    async def test_metrics_each_has_threshold_and_actual(
        self, client: httpx.AsyncClient
    ):
        response = await client.get("/api/v1/eval/metrics")
        data = response.json()
        for m in data["metrics"]:
            assert "threshold" in m
            assert "actual" in m
            assert "passed" in m
