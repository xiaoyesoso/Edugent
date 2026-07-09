# DeepAgents 教育场景垂类 Agent 能力平台

DeepAgents 是面向教育场景的垂类 Agent 能力平台，覆盖「AI 自主学习 Claw」与「备课场景 Agent」两条业务线。

## 核心能力

| 能力 | 说明 |
| --- | --- |
| Agent Core Loop | 教育场景 Orchestrator，负责任务规划与工具调用决策 |
| Working Context & Memory | 教育场景理解、用户画像、跨会话/跨应用记忆管理 |
| Sub Agents & Tools | 推题 Agent、讲题 Agent、Coding Agent、知识点/题库/画像查询工具 |
| Agent Running Time | 记忆存储、沙箱、安全风控、客观性、可观测性 |
| 游戏化学生端 | 学习地图、任务卡、对话舱、成就徽章 |
| 教师备课工作台 | 重难点提取、分层练习、班级画像、配图建议 |

## 技术栈

- **后端**：Python 3.12 + FastAPI + AgentScope 2.0 + SQLite
- **前端**：React 18 + TypeScript + Vite 5 + Tailwind CSS
- **模型**：SiliconFlow / OpenAI 兼容端点（默认 `moonshotai/Kimi-K2.7-Code`）
- **部署**：Docker Compose

## 快速开始

### 1. 克隆仓库

```bash
git clone https://github.com/xiaoyesoso/Edugent.git
cd Edugent
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，填入你的 SiliconFlow API Key：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
SILICONFLOW_API_KEY=sk-your-key-here
SILICONFLOW_MODEL=moonshotai/Kimi-K2.7-Code
SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
```

### 3. 启动服务

```bash
docker compose up --build -d
```

访问 http://localhost:5180

### 4. 演示账号

| 角色 | 用户名 | 密码 |
| --- | --- | --- |
| 学生 | `student_001` | `123456` |
| 教师 | `teacher_001` | `123456` |

## 项目结构

```
Edugent/
├── src/classmind/          # 后端 Python 代码
│   ├── db/                 # SQLite 数据资产与记忆
│   ├── runtime/            # Agent 工厂与运行时
│   ├── tools/              # Agent 工具
│   └── web/                # FastAPI Web 服务
├── web/                    # 前端 React SPA
│   ├── src/
│   │   ├── components/     # 游戏化 UI 组件
│   │   ├── pages/          # 页面
│   │   └── hooks/          # 状态管理
├── DeepAgents_Education_PRD.md  # 产品需求文档
├── docker-compose.yml
└── README.md
```

## 主要 API

| 接口 | 说明 |
| --- | --- |
| `POST /api/v1/auth/register` | 用户注册 |
| `POST /api/v1/auth/login` | 用户登录 |
| `GET /api/v1/auth/me` | 当前用户信息 |
| `POST /api/v1/agent/invoke/stream` | Agent SSE 流式调用 |
| `GET /api/v1/agent/quest/{knowledge_point}` | 任务卡元数据 |

## 前端路由

| 路由 | 说明 | 权限 |
| --- | --- | --- |
| `/login` | 登录/注册页 | 公开 |
| `/quest` | 学生学习地图 | 学生 |
| `/chat` | 学生对话页 | 学生 |
| `/teacher` | 教师备课工作台 | 教师 |

## 开发说明

- `.env` 已加入 `.gitignore`，不会上传到 GitHub。
- 密码当前使用 SHA-256 + 固定盐（demo 阶段），生产环境请替换为 bcrypt/argon2。
- 学生进度、能量、徽章当前存储在 `localStorage`，后续版本会迁移到后端按用户持久化。

## 文档

- [产品需求文档](./DeepAgents_Education_PRD.md)
- [OpenSpec 变更记录](./openspec/)

## License

MIT
