# LangGraph Agent Backend

基于 `prd.md`、`api.md` 和 `database.md` 搭建的后端接口服务首版，目标是先把协议层、会话层和执行链路跑通，方便前端联调与后续接入真实 LangGraph。

## 当前能力

- 提供 OpenAI 兼容子集接口：`GET /v1/models`、`POST /v1/responses`
- 提供平台业务接口：用户、会话、消息、执行详情、事件、节点、工具调用、subagent、停止生成
- 按 `database.md` 持久化 users / sessions / messages / executions / execution_nodes / tool_calls / subagent_records / thought_summaries / execution_events
- 默认连接本地 Docker MySQL，并使用 `mysql:9.6.0` 实测通过

## 项目结构与职责

```text
backend/
├── pyproject.toml                  # uv / Python 依赖与测试配置
├── README.md                      # 后端说明、结构职责、启动方式
├── .env.example                   # 本地 MySQL 开发环境示例配置
├── sql/
│   └── mysql_init.sql             # 对齐 database.md 的 MySQL 初始化脚本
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
│   │   ├── models.py              # 与 database.md 对齐的 ORM 表结构
│   │   └── session.py             # engine、AsyncSession、SQLite/MySQL 初始化逻辑
│   ├── schemas/
│   │   ├── common.py              # ORM 输出模型公共基类
│   │   ├── responses.py           # /v1/responses 协议模型
│   │   ├── users.py               # 用户请求与响应模型
│   │   ├── sessions.py            # 会话与消息请求响应模型
│   │   └── executions.py          # 执行链路请求响应模型
│   ├── services/
│   │   ├── response_service.py    # /v1/responses 编排入口，负责按新表结构落库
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
- MySQL 空库启动时会自动执行 `sql/mysql_init.sql`；SQLite 测试环境仍使用 ORM `create_all`

## 运行方式

```bash
cd backend
uv sync
uv run uvicorn agent_backend.main:app --reload
```

建议先准备环境变量：

```bash
cp .env.example .env
```

默认凭证和库：

- `X-API-Key: dev-api-key` 用于访问 `/v1/*`
- `X-User-Uid: <user_uid>` 用于访问 `/api/*`
- 默认数据库：`mysql+asyncmy://root:root@127.0.0.1:3306/agent_bot?charset=utf8mb4`

如果你的本地 Docker MySQL 账号、密码、端口不同，只需要调整：

```bash
export DATABASE_URL="mysql+asyncmy://user:password@127.0.0.1:3306/agent_bot?charset=utf8mb4"
```

如果要手动初始化数据库，也可以直接执行：

```bash
mysql -h 127.0.0.1 -P 3306 -u root -p agent_bot < sql/mysql_init.sql
```

## 已知约束

- 当前 `WorkflowSimulator` 负责返回可联调的执行结果，尚未接入真实 LangGraph 和大模型
- `POST /api/chat/stop` 已有接口和状态更新，真实中断需要后续接入异步执行任务和取消信号
- 当前已经对 `mysql:9.6.0` 做过容器级冒烟验证；SQLite 仍保留给自动化测试使用
- 生产环境仍建议补充 Alembic 迁移，而不是长期依赖启动时初始化
