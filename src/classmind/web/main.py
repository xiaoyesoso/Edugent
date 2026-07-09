from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from classmind.db import init_db, seed_data
from classmind.web.api.agent import router as agent_router
from classmind.web.api.auth import router as auth_router
from classmind.web.api.quest import router as quest_router
from classmind.web.trace import TraceIdMiddleware

# 确保 SQLite 库表与示例数据已就绪
init_db()
seed_data()

app = FastAPI(title="DeepAgents API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(TraceIdMiddleware)
app.include_router(agent_router, prefix="/api/v1/agent", tags=["agent"])
app.include_router(quest_router, prefix="/api/v1/agent", tags=["quest"])
app.include_router(auth_router, prefix="/api/v1", tags=["auth"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "DeepAgents", "version": "0.1.0"}
