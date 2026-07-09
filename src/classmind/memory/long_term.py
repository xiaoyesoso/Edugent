"""长期记忆（spec working-context-memory §3.3 + §3.4 PII 脱敏）。

- 跨应用画像：同一份 profile 可被自学 App / 导学案等所有 App 读取。
- 共享协议：所有 App 看到的是同一份数据，不允许单 App 覆盖其他 App 的字段。
- PII 脱敏：`pii_safe=True` 时，电话 / 身份证 / 邮箱等敏感字段在写入前做掩码。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


_PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
_IDCARD_RE = re.compile(r"^\d{17}[\dXx]$")
_EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$")


def _mask_phone(s: str) -> str:
    if _PHONE_RE.match(s):
        return s[:3] + "****" + s[-4:]
    return s


def _mask_idcard(s: str) -> str:
    if _IDCARD_RE.match(s):
        return s[:4] + "*" * 10 + s[-4:]
    return s


def _mask_email(s: str) -> str:
    if _EMAIL_RE.match(s):
        name, _, domain = s.partition("@")
        if len(name) <= 2:
            masked_name = "*" * len(name)
        else:
            masked_name = name[:2] + "*" * (len(name) - 2)
        return f"{masked_name}@{domain}"
    return s


def _mask_pii_value(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    if _PHONE_RE.match(value):
        return _mask_phone(value)
    if _IDCARD_RE.match(value):
        return _mask_idcard(value)
    if _EMAIL_RE.match(value):
        return _mask_email(value)
    return value


# 命中即脱敏的字段名（不区分大小写）
_PII_FIELDS = {"phone", "mobile", "tel", "id_card", "idcard", "身份证", "身份证号", "email"}


@dataclass
class LongTermMemory:
    """跨应用用户画像。"""

    pii_safe: bool = True
    # user_id -> profile dict
    _store: dict[str, dict[str, Any]] = field(default_factory=dict)
    # user_id -> set of app names that have registered sharing
    _sharing: dict[str, set[str]] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # 写入
    # ------------------------------------------------------------------
    def update_profile(self, user_id: str, **fields: Any) -> None:
        """更新用户画像字段。

        多次写入会 merge（不覆盖未提供的字段）。如果 `pii_safe=True`，对 `_PII_FIELDS`
        中的字段值在写入前做掩码。
        """
        profile = self._store.setdefault(user_id, {})
        cleaned: dict[str, Any] = {}
        for k, v in fields.items():
            if self.pii_safe and k.lower() in _PII_FIELDS:
                cleaned[k] = _mask_pii_value(v)
            else:
                cleaned[k] = v
        profile.update(cleaned)

    def register_app(self, user_id: str, app: str) -> None:
        """登记 App 同意共享此用户画像（跨应用共享协议）。"""
        self._sharing.setdefault(user_id, set()).add(app)

    # ------------------------------------------------------------------
    # 读取
    # ------------------------------------------------------------------
    def get_profile(self, user_id: str, app: str) -> dict[str, Any]:
        """读取该用户画像（任意 App 都返回同一份）。

        跨应用共享协议：所有 App 看到的是同一份字段，禁止单 App 写入差异化字段。
        """
        return dict(self._store.get(user_id, {}))

    def raw_get(self, user_id: str) -> dict[str, Any]:
        """底层读取（不脱敏也不打码），仅给 debug / 单元测试用。"""
        return dict(self._store.get(user_id, {}))
