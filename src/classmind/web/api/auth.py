"""用户认证 API：注册、登录、JWT 校验。"""
from __future__ import annotations

import hashlib
import os
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel

from classmind.db.connection import get_db

router = APIRouter()

# 从环境变量读取 JWT 密钥，未配置时使用 dev 默认值
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret-do-not-use-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_SECONDS = 60 * 60 * 24 * 7  # 7 天

_DEMO_SALT = "deepagents-demo-salt"
security = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    username: str
    password: str
    role: str


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str


def _hash_password(password: str) -> str:
    """demo 阶段使用 SHA-256 + 盐，生产环境应替换为 bcrypt/argon2。"""
    return hashlib.sha256((password + _DEMO_SALT).encode()).hexdigest()


def _verify_password(plain: str, hashed: str) -> bool:
    return _hash_password(plain) == hashed


def _create_access_token(user_id: int, username: str, role: str) -> str:
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": time.time() + ACCESS_TOKEN_EXPIRE_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing token")
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub", "0"))
        username = payload.get("username")
        role = payload.get("role")
        if not user_id or not username or not role:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")
        return {"id": user_id, "username": username, "role": role}
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")


@router.post("/auth/register", response_model=UserOut)
async def register(body: RegisterRequest) -> dict[str, Any]:
    if body.role not in ("student", "teacher"):
        raise HTTPException(status_code=400, detail="role must be student or teacher")
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="password must be at least 6 characters")

    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?", (body.username,)
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="username already exists")

        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            (body.username, _hash_password(body.password), body.role, time.time()),
        )
        conn.commit()
        return {"id": cur.lastrowid, "username": body.username, "role": body.role}
    finally:
        conn.close()


@router.post("/auth/login", response_model=TokenOut)
async def login(body: LoginRequest) -> dict[str, Any]:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (body.username,),
        ).fetchone()
        if row is None or not _verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials")

        token = _create_access_token(row["id"], row["username"], row["role"])
        return {"access_token": token, "token_type": "bearer"}
    finally:
        conn.close()


@router.get("/auth/me", response_model=UserOut)
async def me(current_user: dict[str, Any] = Depends(_get_current_user)) -> dict[str, Any]:
    return current_user
