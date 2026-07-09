"""RestrictedPython 沙箱模块测试（spec 横切 5.1）。

测试覆盖：
- 正常代码执行与 print 输出捕获
- 危险内建（open）被拦截
- __import__ 编译期拦截
- 超时保护
- matplotlib mock 注入后可视化代码可执行
- CodingAgent 集成：generate 返回 sandbox_result
"""
from __future__ import annotations

import types
from typing import Any

import pytest

from classmind.runtime.sandbox import (
    SAFE_BUILTINS,
    SandboxResult,
    SandboxTimeout,
    execute_in_sandbox,
)


# ===========================================================================
# 正常代码执行
# ===========================================================================
class TestNormalExecution:
    """spec 横切 5.1：沙箱可执行安全 Python 代码。"""

    def test_print_arithmetic(self) -> None:
        """print(1+1) 输出 '2'。"""
        result = execute_in_sandbox("print(1+1)")
        assert result.success is True
        assert result.output.strip() == "2"
        assert result.error == ""
        assert result.duration_ms > 0

    def test_print_string(self) -> None:
        result = execute_in_sandbox('print("hello world")')
        assert result.success is True
        assert "hello world" in result.output

    def test_multiple_prints(self) -> None:
        result = execute_in_sandbox('print("line1")\nprint("line2")')
        assert result.success is True
        assert "line1" in result.output
        assert "line2" in result.output

    def test_variable_assignment(self) -> None:
        result = execute_in_sandbox("x = 3 * 4\nprint(x)")
        assert result.success is True
        assert result.output.strip() == "12"

    def test_loop(self) -> None:
        result = execute_in_sandbox(
            "total = 0\nfor i in range(5):\n    total += i\nprint(total)"
        )
        assert result.success is True
        assert result.output.strip() == "10"

    def test_list_comprehension(self) -> None:
        result = execute_in_sandbox("print([x * 2 for x in range(3)])")
        assert result.success is True
        assert "[0, 2, 4]" in result.output


# ===========================================================================
# 危险代码拦截
# ===========================================================================
class TestDangerousCodeBlocked:
    """spec 横切 5.1：沙箱拦截危险内建函数。"""

    def test_open_blocked(self) -> None:
        """open('/etc/passwd') 被拦截，抛 NameError。"""
        result = execute_in_sandbox("open('/etc/passwd')")
        assert result.success is False
        assert "NameError" in result.error
        assert "open" in result.error

    def test_import_blocked(self) -> None:
        """__import__('os') 在编译期被拦截。"""
        result = execute_in_sandbox("__import__('os')")
        assert result.success is False
        # RestrictedPython 在 compile_restricted 阶段拒绝以 _ 开头的变量名
        assert "SyntaxError" in result.error or "NameError" in result.error

    def test_exec_blocked(self) -> None:
        result = execute_in_sandbox("exec('print(1)')")
        assert result.success is False

    def test_eval_blocked(self) -> None:
        result = execute_in_sandbox("eval('1+1')")
        assert result.success is False

    def test_file_write_blocked(self) -> None:
        result = execute_in_sandbox("f = open('/tmp/test', 'w')")
        assert result.success is False
        assert "NameError" in result.error


# ===========================================================================
# 超时保护
# ===========================================================================
class TestTimeout:
    """spec 横切 5.1：沙箱有超时保护。"""

    def test_infinite_loop_timeout(self) -> None:
        """while True: pass 在超时后被终止。"""
        result = execute_in_sandbox("while True:\n    pass", timeout=1)
        assert result.success is False
        assert "timed out" in result.error.lower()
        assert result.duration_ms >= 900  # 至少等了 ~1s

    def test_normal_code_not_affected_by_timeout(self) -> None:
        """正常代码不受超时影响。"""
        result = execute_in_sandbox("print(42)", timeout=5)
        assert result.success is True
        assert result.output.strip() == "42"


# ===========================================================================
# matplotlib mock 注入
# ===========================================================================
class TestMockModuleInjection:
    """spec 横切 5.1：沙箱支持注入 mock 模块执行可视化代码。"""

    @staticmethod
    def _mock_import(name: str, *args: Any, **kwargs: Any) -> Any:
        """返回一个递归 mock 模块，接受任意属性访问和调用。"""

        class _Mock:
            def __getattr__(self, n: str) -> "_Mock":
                return _Mock()

            def __call__(self, *a: Any, **k: Any) -> "_Mock":
                return _Mock()

            def __iter__(self) -> Any:
                return iter((_Mock(), _Mock()))

            def __mul__(self, o: Any) -> "_Mock":
                return _Mock()

            __rmul__ = __mul__
            __add__ = __mul__
            __radd__ = __mul__
            __sub__ = __mul__
            __rsub__ = __mul__
            __truediv__ = __mul__
            __rtruediv__ = __mul__
            __pow__ = __mul__
            __rpow__ = __mul__
            __neg__ = __mul__

            def __getitem__(self, k: Any) -> "_Mock":
                return _Mock()

            def __len__(self) -> int:
                return 0

        return _Mock()

    def test_matplotlib_code_executable(self) -> None:
        """注入 mock matplotlib 后，可视化代码可执行。"""
        code = (
            "import numpy as np\n"
            "import matplotlib.pyplot as plt\n"
            "x = np.linspace(0, 10, 100)\n"
            "y = np.sin(x)\n"
            "fig, ax = plt.subplots()\n"
            "ax.plot(x, y)\n"
            "ax.set_title('sin wave')\n"
            "plt.show()\n"
            "print('done')\n"
        )
        result = execute_in_sandbox(
            code,
            extra_globals={"__builtins__": {"__import__": self._mock_import}},
        )
        assert result.success is True
        assert "done" in result.output

    def test_matplotlib_patches_executable(self) -> None:
        """含 matplotlib.patches 的代码也可执行。"""
        code = (
            "import matplotlib.pyplot as plt\n"
            "import matplotlib.patches as patches\n"
            "fig, ax = plt.subplots()\n"
            "tri = patches.Polygon([(0,0), (3,0), (0,4)], closed=True)\n"
            "ax.add_patch(tri)\n"
            "plt.show()\n"
            "print('ok')\n"
        )
        result = execute_in_sandbox(
            code,
            extra_globals={"__builtins__": {"__import__": self._mock_import}},
        )
        assert result.success is True
        assert "ok" in result.output


# ===========================================================================
# SandboxResult schema
# ===========================================================================
class TestSandboxResult:
    """SandboxResult 是 Pydantic v2 BaseModel。"""

    def test_default_values(self) -> None:
        r = SandboxResult(success=True)
        assert r.success is True
        assert r.output == ""
        assert r.error == ""
        assert r.duration_ms == 0.0

    def test_all_fields(self) -> None:
        r = SandboxResult(
            success=False, output="out", error="err", duration_ms=12.5
        )
        assert r.success is False
        assert r.output == "out"
        assert r.error == "err"
        assert r.duration_ms == 12.5

    def test_safe_builtins_dict(self) -> None:
        """SAFE_BUILTINS 包含基本安全内建。"""
        assert "abs" in SAFE_BUILTINS
        assert "len" in SAFE_BUILTINS
        assert "range" in SAFE_BUILTINS
        assert "print" in SAFE_BUILTINS
        # 危险内建不在白名单
        assert "open" not in SAFE_BUILTINS
        assert "exec" not in SAFE_BUILTINS
        assert "eval" not in SAFE_BUILTINS


# ===========================================================================
# CodingAgent 集成
# ===========================================================================
class TestCodingAgentSandboxIntegration:
    """CodingAgent.generate 返回 sandbox_result。"""

    def test_generate_has_sandbox_result(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        agent = CodingAgent()
        out = agent.generate("画单位圆")
        assert "sandbox_result" in out
        assert isinstance(out["sandbox_result"], SandboxResult)
        assert out["sandbox_result"].success is True

    def test_generate_pythagoras_sandbox(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        agent = CodingAgent()
        out = agent.generate("勾股定理")
        assert out["sandbox_result"].success is True

    def test_generate_function_sandbox(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        agent = CodingAgent()
        out = agent.generate("y = x**2")
        assert out["sandbox_result"].success is True

    def test_generate_empty_has_sandbox_result(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        agent = CodingAgent()
        out = agent.generate("")
        assert "sandbox_result" in out
