"""classmind.sub_agents.coding_agent — 教学可视化 coding agent（spec §3.7）。

输入：自然语言指令（"画出 y = sin(x)" / "演示勾股定理 a² + b² = c²"）
输出：dict{ code, language, dependencies, description, sandbox_result }

- code: 可被前端组件渲染的可执行 Python 片段（matplotlib/numpy）
- sandbox_result: 在 RestrictedPython 沙箱中校验执行的结果（横切 5.1）
- 不真执行 LLM；离线规则化生成（教育场景够用）
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from classmind.runtime.sandbox import SandboxResult, execute_in_sandbox

from classmind.skills.prompt_loader import load_prompt


class _MockModule:
    """递归 mock 模块：任意属性访问 / 调用 / 运算均返回自身实例。

    用于沙箱中模拟 numpy / matplotlib，使生成的可视化代码能通过校验。
    """

    def __getattr__(self, name: str) -> "_MockModule":
        return _MockModule()

    def __call__(self, *args: Any, **kwargs: Any) -> "_MockModule":
        return _MockModule()

    def __iter__(self) -> Any:
        # 产出 2 个元素以支持元组解包（如 fig, ax = plt.subplots()）
        return iter((_MockModule(), _MockModule()))

    def __mul__(self, other: Any) -> "_MockModule":
        return _MockModule()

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

    def __getitem__(self, key: Any) -> "_MockModule":
        return _MockModule()

    def __len__(self) -> int:
        return 0


def _mock_import(name: str, *args: Any, **kwargs: Any) -> _MockModule:
    """沙箱内 mock __import__：numpy / matplotlib 等均返回 _MockModule。"""
    return _MockModule()


#: 注入沙箱的 mock 全局变量（mock numpy / matplotlib 模块）
_MOCK_GLOBALS: dict[str, Any] = {
    "__builtins__": {"__import__": _mock_import},
}


@dataclass
class CodingAgent:
    """教学可视化 coding agent。

    仅依赖纯字符串规则：识别指令中的关键字（plot / show / 几何 / 函数），
    生成可执行的 matplotlib / numpy 代码。
    """

    name = "coding_agent"

    # ------------------------------------------------------------------
    # 入口
    # ------------------------------------------------------------------
    async def run(self, ctx: Any) -> Any:
        # 与其它 Sub Agent 一致：从 ctx.user_input 拿指令
        instruction = getattr(ctx, "user_input", "") or ""
        out = self.generate(instruction)
        # 与其它 Sub Agent 对齐的输出形态
        if hasattr(ctx, "shared_state"):
            ctx.shared_state["coding_agent_output"] = out
        from classmind.core_loop.modules import ModuleResult

        return ModuleResult(success=True, data={"coding_agent": out})

    def generate(self, instruction: str) -> dict[str, Any]:
        """根据 instruction 推断可视化代码。

        规则：
        - 提到 y = f(x) / sin / cos / 一元一次 / 一元二次 → 折线 / 抛物线
        - 提到 圆 / 椭圆 / 圆周 → 圆 / 椭圆
        - 提到 直角三角形 / 勾股 / a² + b² = c² → 几何标注
        - 默认：泛用折线图
        """
        text = (instruction or "").strip()
        if not text:
            out = self._empty()
        elif self._has_circle(text):
            out = self._snippet_circle()
        elif self._has_pythagoras(text):
            out = self._snippet_pythagoras()
        elif self._has_ellipse(text):
            out = self._snippet_ellipse()
        elif self._has_function(text):
            expr = self._extract_expression(text) or "x"
            out = self._snippet_function(expr)
        else:
            out = self._snippet_default_function()
        # 沙箱校验生成的代码（横切 5.1）
        out["sandbox_result"] = execute_in_sandbox(
            out["code"], extra_globals=_MOCK_GLOBALS
        )
        return out

    # ------------------------------------------------------------------
    # 匹配规则
    # ------------------------------------------------------------------
    _CIRCLE_KW = ("圆", "单位圆", "circle")
    _ELLIPSE_KW = ("椭圆", "ellipse")
    _PYTH_KW = ("勾股", "勾股定理", "a²", "a^2", "直角三角形")
    _FUNC_KW = ("y =", "y=", "函数", "f(x)", "sin", "cos", "tan", "log", "exp", "抛物线", "一元一次", "一元二次")

    def _has_circle(self, t: str) -> bool:
        return any(k in t for k in self._CIRCLE_KW)

    def _has_ellipse(self, t: str) -> bool:
        return any(k in t for k in self._ELLIPSE_KW)

    def _has_pythagoras(self, t: str) -> bool:
        return any(k in t for k in self._PYTH_KW)

    def _has_function(self, t: str) -> bool:
        return any(k in t for k in self._FUNC_KW)

    _EXPR_RE = re.compile(r"y\s*=\s*([\w\s\.\^\+\-\*/\(\)\d]+)")

    def _extract_expression(self, t: str) -> str | None:
        m = self._EXPR_RE.search(t)
        if not m:
            return None
        expr = m.group(1).strip().rstrip(",，;；")
        # 把 ^2 转 **2
        expr = re.sub(r"\^(\d+)", r"**\1", expr)
        return expr

    # ------------------------------------------------------------------
    # 代码片段
    # ------------------------------------------------------------------
    def _empty(self) -> dict[str, Any]:
        return {
            "code": "# 请输入绘图指令，如 y = sin(x)",
            "language": "python",
            "dependencies": ["matplotlib", "numpy"],
            "description": "empty",
        }

    def _snippet_function(self, expr: str) -> dict[str, Any]:
        code = load_prompt("coding_agent", expr=expr)
        return {
            "code": code,
            "language": "python",
            "dependencies": ["matplotlib", "numpy"],
            "description": f"function plot: y = {expr}",
        }

    def _snippet_default_function(self) -> dict[str, Any]:
        return self._snippet_function("x**2")

    def _snippet_circle(self) -> dict[str, Any]:
        code = (
            "import numpy as np\n"
            "import matplotlib.pyplot as plt\n"
            "theta = np.linspace(0, 2 * np.pi, 200)\n"
            "x, y = np.cos(theta), np.sin(theta)\n"
            "fig, ax = plt.subplots()\n"
            "ax.plot(x, y)\n"
            "ax.set_aspect('equal')\n"
            "ax.set_title('unit circle')\n"
            "ax.grid(True)\n"
            "plt.show()\n"
        )
        return {
            "code": code,
            "language": "python",
            "dependencies": ["matplotlib", "numpy"],
            "description": "unit circle",
        }

    def _snippet_ellipse(self) -> dict[str, Any]:
        code = (
            "import numpy as np\n"
            "import matplotlib.pyplot as plt\n"
            "theta = np.linspace(0, 2 * np.pi, 200)\n"
            "a, b = 2, 1\n"
            "x, y = a * np.cos(theta), b * np.sin(theta)\n"
            "fig, ax = plt.subplots()\n"
            "ax.plot(x, y)\n"
            "ax.set_aspect('equal')\n"
            "ax.set_title('ellipse a=2 b=1')\n"
            "ax.grid(True)\n"
            "plt.show()\n"
        )
        return {
            "code": code,
            "language": "python",
            "dependencies": ["matplotlib", "numpy"],
            "description": "ellipse a=2 b=1",
        }

    def _snippet_pythagoras(self) -> dict[str, Any]:
        code = (
            "import numpy as np\n"
            "import matplotlib.pyplot as plt\n"
            "import matplotlib.patches as patches\n"
            "fig, ax = plt.subplots()\n"
            "# 直角三角形 a=3, b=4, c=5\n"
            "triangle = patches.Polygon([(0, 0), (3, 0), (0, 4)], closed=True, fill=False)\n"
            "ax.add_patch(triangle)\n"
            "ax.text(1.5, -0.3, 'a=3')\n"
            "ax.text(-0.5, 2, 'b=4')\n"
            "ax.text(1.0, 2.2, 'c=5')\n"
            "ax.set_xlim(-1, 5)\n"
            "ax.set_ylim(-1, 5)\n"
            "ax.set_aspect('equal')\n"
            "ax.set_title('Pythagoras: a^2 + b^2 = c^2')\n"
            "ax.grid(True)\n"
            "plt.show()\n"
        )
        return {
            "code": code,
            "language": "python",
            "dependencies": ["matplotlib", "numpy"],
            "description": "pythagoras right triangle a=3, b=4, c=5",
        }
