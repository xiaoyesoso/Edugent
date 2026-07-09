"""RestrictedPython 沙箱执行模块（spec 横切 5.1）。

为 Coding agent 生成的 Python 可视化代码提供受限执行环境：
- 使用 RestrictedPython 的 ``compile_restricted`` 编译受限字节码
- 通过 ``safe_builtins`` 禁用 ``open`` / ``__import__`` / ``exec`` 等危险内建
- 通过 ``signal.SIGALRM`` 实现超时保护（macOS 可用）
- 捕获 ``print`` 输出，返回结构化 :class:`SandboxResult`
"""
from __future__ import annotations

import operator
import signal
from typing import Any

from pydantic import BaseModel, Field


class SandboxResult(BaseModel):
    """沙箱执行结果。"""

    success: bool
    output: str = ""
    error: str = ""
    duration_ms: float = 0.0


class SandboxTimeout(Exception):
    """代码执行超时。"""


def _timeout_handler(signum: int, frame: Any) -> None:
    raise SandboxTimeout("Code execution timed out")


# 额外允许的安全内建（RestrictedPython safe_builtins 的超集白名单，
# 供调用方参考；实际执行使用 RestrictedPython.Guards.safe_builtins）
SAFE_BUILTINS: dict[str, Any] = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "filter": filter,
    "float": float,
    "int": int,
    "len": len,
    "list": list,
    "map": map,
    "max": max,
    "min": min,
    "print": print,
    "range": range,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
    "isinstance": isinstance,
    "type": type,
    "hasattr": hasattr,
    "getattr": getattr,
    "reversed": reversed,
    "frozenset": frozenset,
    "complex": complex,
}


class _BufferedPrintCollector:
    """RestrictedPython 8.x 兼容的 print 收集器。

    RestrictedPython 将 ``print(x)`` 转换为::

        _print = _print_(_getattr_)
        _print._call_print(x)

    本类将所有 print 输出收集到共享 ``_buffer`` 列表中。
    """

    _buffer: list[str] = []

    def __init__(self, _getattr_: Any = None) -> None:
        self._getattr_ = _getattr_

    def write(self, text: str) -> None:
        self._buffer.append(text)

    def __call__(self) -> str:
        return "".join(self._buffer)

    def _call_print(self, *objects: Any, **kwargs: Any) -> None:
        if kwargs.get("file", None) is None:
            kwargs["file"] = self
        else:
            self._getattr_(kwargs["file"], "write")
        print(*objects, **kwargs)


# 增量赋值操作符 → operator 函数映射（RestrictedPython 将 += 转为 _inplacevar_('+=', x, y)）
_AUG_OPS: dict[str, Any] = {
    "+=": operator.add,
    "-=": operator.sub,
    "*=": operator.mul,
    "/=": operator.truediv,
    "//=": operator.floordiv,
    "%=": operator.mod,
    "**=": operator.pow,
    "<<=": operator.lshift,
    ">>=": operator.rshift,
    "&=": operator.and_,
    "|=": operator.or_,
    "^=": operator.xor,
}


def _inplacevar_(op_str: str, x: Any, y: Any) -> Any:
    """RestrictedPython 增量赋值守卫：``x += y`` → ``_inplacevar_('+='``, x, y)。"""
    return _AUG_OPS[op_str](x, y)


def execute_in_sandbox(
    code: str,
    timeout: int = 5,
    extra_globals: dict[str, Any] | None = None,
) -> SandboxResult:
    """在 RestrictedPython 沙箱中执行 Python 代码。

    Args:
        code: 要执行的 Python 源码
        timeout: 超时秒数，默认 5s
        extra_globals: 额外注入的全局变量（如 mock 的 matplotlib 模块）

    Returns:
        SandboxResult: 执行结果
    """
    import copy
    import time

    from RestrictedPython import compile_restricted
    from RestrictedPython.Guards import (
        guarded_unpack_sequence,
        safe_builtins,
        safer_getattr,
    )

    start = time.time()

    # 重置 print 缓冲
    _BufferedPrintCollector._buffer = []

    try:
        # 设置超时
        old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
        signal.setitimer(signal.ITIMER_REAL, timeout)

        # 编译受限代码（__import__ 等以 _ 开头的名字在此阶段被拦截 → SyntaxError）
        byte_code = compile_restricted(code, "<sandbox>", "exec")

        # 准备安全执行环境
        restricted_globals: dict[str, Any] = {
            "__builtins__": copy.copy(safe_builtins),
            "_print_": _BufferedPrintCollector,
            "_getattr_": safer_getattr,
            "_getiter_": iter,
            "_unpack_sequence_": guarded_unpack_sequence,
            "_inplacevar_": _inplacevar_,
            "__name__": "__sandbox__",
        }
        if extra_globals:
            # __builtins__ 合并进 safe_builtins（而非替换），允许调用方注入 mock __import__
            # 不修改 extra_globals 原字典，避免调用方复用时丢失条目
            extra_builtins = extra_globals.get("__builtins__")
            if extra_builtins:
                restricted_globals["__builtins__"].update(extra_builtins)
            for k, v in extra_globals.items():
                if k != "__builtins__":
                    restricted_globals[k] = v

        # 执行
        exec(byte_code, restricted_globals)

        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)

        return SandboxResult(
            success=True,
            output="".join(_BufferedPrintCollector._buffer),
            duration_ms=round((time.time() - start) * 1000, 2),
        )
    except SandboxTimeout:
        signal.alarm(0)
        return SandboxResult(
            success=False,
            error=f"Execution timed out after {timeout}s",
            duration_ms=round((time.time() - start) * 1000, 2),
        )
    except Exception as e:
        signal.alarm(0)
        return SandboxResult(
            success=False,
            error=f"{type(e).__name__}: {e}",
            duration_ms=round((time.time() - start) * 1000, 2),
        )
