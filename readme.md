# AI 智能研发助手

面向研发团队的 AI 协作与知识管理平台，支持多模型对话、项目任务拆解、进度复盘、技术方案整理、文档沉淀与智能问答，帮助开发者提升日常研发效率。目前包含真实 LLM 流式对话、LangGraph 意图编排、模型切换、停止生成、失败重试、断线重连和会话/任务持久化。

## 项目结构

```text
ai-demo/
├── backend/               # FastAPI 后端
│   ├── app/
│   │   ├── api/           # HTTP 路由
│   │   ├── core/          # 配置与通用异常
│   │   ├── schemas/       # Pydantic 请求/响应模型
│   │   ├── services/      # LLM 等业务服务
│   │   ├── utils/         # SSE 等协议工具
│   │   └── main.py        # FastAPI 应用入口
│   ├── tests/
│   └── requirements.txt
├── frontend/              # React + TypeScript + Vite 前端
│   └── src/
│       ├── api/           # 普通 HTTP API
│       ├── components/    # 页面组件
│       ├── hooks/         # 流式聊天状态
│       ├── lib/           # SSE 解析
│       └── types/         # TypeScript 类型
├── main.py                # 旧版单文件后端，暂时保留用于回退
└── static/                # 旧版原生前端，暂时保留用于回退
```

## 环境配置

项目根目录需要 `.env`：

```env
LLM_API_KEY=你的密钥
LLM_BASE_URL=模型服务的基础地址
LLM_MODEL=默认模型
LLM_MODELS=默认模型,其他模型
DATABASE_PATH=backend/data/ai_demo.db
```

不要提交 `.env`。可以参考 `.env.example`。

## 启动后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

接口文档：<http://127.0.0.1:8001/docs>

运行测试：

```bash
cd backend
source .venv/bin/activate
python -m pytest
```

## 启动前端

新开一个终端：

```bash
cd frontend
npm install
npm run dev
```

访问：<http://127.0.0.1:5173>

Vite 会把 `/api` 请求代理到 `http://127.0.0.1:8001`。

## 当前能力

- 本地演示账号登录与 HttpOnly Cookie 会话
- 按账号隔离会话、消息和生成任务
- 账号级回答偏好与跨会话多技能画像（来源、置信度和证据）
- 最近 20 条消息与字符预算控制的多轮模型上下文
- React + TypeScript + Vite 响应式对话界面
- 轻量用户意图识别与动态回答策略
- 回答语言、详细程度、技术水平和用户背景偏好
- SQLite 会话、消息、任务与 SSE 事件持久化
- 历史会话加载与删除
- FastAPI 模型白名单接口
- 真实 LLM 流式输出
- SSE 缓冲与事件解析
- 后台生成任务与任务状态查询
- 基于 `task_id + event_id` 的断线重连与遗漏事件补发
- 15 秒 SSE 心跳与指数退避重连
- 回答完成后的完整内容快照恢复
- 自适应速度的打字机展示队列
- 停止生成
- 失败提示与重新生成
- 基于 LangGraph 的研发 Agent 意图编排
- 任务拆解、进度复盘、技术方案整理、文档问答快捷入口
- 项目节点记录、状态更新与推进清单生成

## 演示账号

项目启动时会自动创建以下本地账号，密码以 PBKDF2 哈希保存：

| 用户名 | 密码 | 显示名称 |
| --- | --- | --- |
| `admin` | `admin123` | 管理员 |
| `demo` | `demo123` | 演示用户 |
| `java` | `java123` | Java 开发 |

这些账号仅用于本地开发演示。生产环境应删除固定账号，并增加注册、密码策略、HTTPS 和安全审计。

## 流式恢复协议

```text
POST   /api/chat/tasks                         创建后台生成任务
GET    /api/chat/tasks/{task_id}               查询状态和完整内容快照
GET    /api/chat/tasks/{task_id}/stream?after= 订阅并从事件序号后补发
DELETE /api/chat/tasks/{task_id}               停止生成任务
```

会话、消息、任务和增量事件默认保存在 `backend/data/ai_demo.db`。运行中的任务同时保留在 FastAPI 内存中，以便实时通知 SSE 订阅者。

SQLite 适合本地开发和单机部署。生产环境使用多个 worker 或多个容器时，应把实时任务协调迁移到 Redis/任务队列，并把长期数据迁移到 PostgreSQL。服务重启时，无法继续执行的运行中任务会被标记为失败，已完成任务和历史会话仍可读取。

## 研发 Agent 能力

当前 LangGraph 工作流会先识别用户的研发意图，再为 LLM 注入差异化回答策略：

1. `project_planning`：项目目标拆解、任务清单、优先级、依赖关系和最近行动。
2. `progress_log`：研发进度复盘、阻塞点、风险、依赖和团队同步格式。
3. `technical_solution`：技术选型、方案对比、模块/接口设计、风险和验证方式。
4. `knowledge_qa`：基于文档或知识背景的问答、依据、待确认点和可复用知识条目。
5. `milestone_review`：项目节点目标、交付物、风险和下一次同步前检查项。

## 后续规划

1. 接入文档解析、Embedding、向量数据库和带引用的 RAG。
2. 增加工具调用事件，在前端展示工具参数和执行结果。
3. 扩展 LangGraph 条件分支、重试、检查点和人工确认。
4. 增加评测、日志、安全边界、Docker 与部署。
