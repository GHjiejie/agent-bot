# LangGraph Agent Backend

基于 `prd.md` 和 `api.md` 搭建的后端接口服务首版，目标是先把协议层、会话层和执行链路跑通，方便前端联调与后续接入真实 LangGraph。

## 当前能力

- 提供 OpenAI 兼容子集接口：`GET /v1/models`、`POST /v1/responses`
- 提供平台业务接口：用户、会话、消息、执行详情、事件、节点、工具调用、subagent、停止生成
- 按 `execution_uid` 持久化 thought summary、节点状态、工具调用、subagent 结果和 token 事件
- 默认使用 SQLite 快速启动，本地联调零额外依赖；设置 `DATABASE_URL` 后可切换到 MySQL

## 项目结构与职责

```text
backend/
├── pyproject.toml                  # uv / Python 依赖与测试配置
├── README.md                      # 后端说明、结构职责、启动方式
├── src/agent_backend/
│   ├── main.py                    # FastAPI 应用入口、生命周期、异常处理
│   ├── api/
│   │   ├── deps.py                # Header 鉴权依赖、平台用户上下文解析
│   │   ├── router.py              # 聚合所有路由并统一挂载前缀
│   │   └── routes/
│   │       ├── health.py          # 健康检查
│   │       ├── models.py          # /v1/models
│   │       ├── responses.py       # /v1/responses
│   │       ├── users.py           # /api/users*
│   │       ├── sessions.py        # /api/sessions*、消息列表
│   │       └── executions.py      # /api/executions*、/api/chat/stop
│   ├── core/
│   │   ├── config.py              # 配置中心，读取 DATABASE_URL / API_KEY 等环境变量
│   │   ├── errors.py              # 业务异常定义
│   │   ├── responses.py           # 统一业务接口返回格式
│   │   └── security.py            # OpenAI 兼容层鉴权
│   ├── db/
│   │   ├── base.py                # SQLAlchemy Base 与时间戳基类
│   │   ├── models.py              # users / sessions / messages / executions 等表模型
│   │   └── session.py             # engine、AsyncSession、建表初始化
│   ├── schemas/
│   │   ├── common.py              # ORM 输出模型公共基类
│   │   ├── responses.py           # /v1/responses 协议模型
│   │   ├── users.py               # 用户请求与响应模型
│   │   ├── sessions.py            # 会话与消息请求响应模型
│   │   └── executions.py          # 执行链路请求响应模型
│   ├── services/
│   │   ├── response_service.py    # /v1/responses 编排入口，负责落库与响应组装
│   │   └── simulation.py          # 可替换的 LangGraph 模拟执行器
│   └── utils/
│       └── ids.py                 # 平台 UID 生成
└── tests/
    └── test_api.py                # 核心接口联调测试
```

### 分层原则

- `api` 层只负责协议转换、参数校验、调用服务和返回结果
- `services` 层承接业务编排，未来真实 LangGraph 接入时主要替换这里
- `db` 层负责持久化模型与数据库连接管理
- `schemas` 层负责接口边界，避免数据库对象直接暴露给前端
- `core` 层沉淀配置、错误处理和鉴权等横切能力

## 运行方式

```bash
cd backend
uv sync
uv run uvicorn agent_backend.main:app --reload
```

默认凭证和库：

- `X-API-Key: dev-api-key` 用于访问 `/v1/*`
- `X-User-Uid: <user_uid>` 用于访问 `/api/*`
- 默认数据库：`sqlite+aiosqlite:///./data/dev.db`

如果切换到 MySQL，只需要设置：

```bash
export DATABASE_URL="mysql+aiomysql://user:password@127.0.0.1:3306/agent_bot"
```

## 已知约束

- 当前 `WorkflowSimulator` 负责返回可联调的执行结果，尚未接入真实 LangGraph 和大模型
- `POST /api/chat/stop` 已有接口和状态更新，真实中断需要后续接入异步执行任务和取消信号
- 建表当前由应用启动自动执行，生产环境建议补充 Alembic 迁移
