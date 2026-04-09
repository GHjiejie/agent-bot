下面是可直接替换进 PRD 的 最终版，我把“接口设计”和“数据库设计”两章统一重写成以 /v1/responses 为唯一推理兼容入口 的版本。
OpenAI 官方文档将 Responses API描述为其用于生成模型响应的主要接口，支持文本/图像输入、文本或 JSON 输出、函数调用与内置工具；API 参考中也单列了 create / retrieve / delete / cancel response、conversations、items 和 streaming events。模型列表则通过 Models API 提供。基于这个能力边界，本项目统一兼容 /v1/responses，不再额外提供 /v1/chat/completions 兼容层。(OpenAI 平台)

12. 接口设计（最终版）
12.1 设计目标
平台接口采用“双层设计”：
第一层是 OpenAI 兼容推理层，只提供：
● GET /v1/models
● POST /v1/responses
第二层是 平台业务层，负责：
● 用户管理
● 会话管理
● 消息查询
● LangGraph 执行追踪
● 工具调用记录
● subagent 状态记录
● 执行事件回放
● 停止生成
这样设计的目标是：
● 对外兼容标准推理调用方式
● 对内保留平台级的会话、执行与审计能力
● 避免同时维护多套推理语义
● 让前端和后端围绕同一个响应对象建模

12.2 接口分层
12.2.1 OpenAI 兼容推理接口
GET /v1/models
用于返回当前可用模型或 Agent 运行模式列表。OpenAI 官方 Models API 也是以“列出当前可用模型”为职责。(OpenAI 平台)
POST /v1/responses
作为平台唯一推理入口，承载：
● 文本输入
● 多轮上下文输入
● 工具定义
● 流式输出
● 最终输出
● 使用量统计
● 与平台会话/执行链路的关联元信息

12.2.2 平台业务接口
用户接口
● POST /api/users
● GET /api/users/{user_uid}
● GET /api/users
● PUT /api/users/{user_uid}
会话接口
● POST /api/sessions
● GET /api/sessions
● GET /api/sessions/{session_uid}
● PUT /api/sessions/{session_uid}
● DELETE /api/sessions/{session_uid}
消息接口
● GET /api/sessions/{session_uid}/messages
执行接口
● GET /api/executions/{execution_uid}
● GET /api/executions/{execution_uid}/events
● GET /api/executions/{execution_uid}/nodes
● GET /api/executions/{execution_uid}/tools
● GET /api/executions/{execution_uid}/subagents
● POST /api/chat/stop

12.3 OpenAI 兼容接口设计
12.3.1 获取模型列表
接口
GET /v1/models
返回示例
{
  "object": "list",
  "data": [
    {
      "id": "gpt-4o-mini",
      "object": "model",
      "owned_by": "platform"
    },
    {
      "id": "agent-langgraph-v1",
      "object": "model",
      "owned_by": "platform"
    }
  ]
}
设计说明
这里的 model 可以分为两类：
● 真实底层模型，如 gpt-4o-mini
● 平台封装后的 Agent 运行模式，如 agent-langgraph-v1
PRD 中应明确：
前端选择的是“推理模式标识”，后端再决定是否映射到具体模型或 LangGraph 流程。

12.3.2 创建响应
接口
POST /v1/responses
请求示例
{
  "model": "agent-langgraph-v1",
  "input": [
    {
      "role": "system",
      "content": [
        {
          "type": "input_text",
          "text": "你是一个智能 Agent"
        }
      ]
    },
    {
      "role": "user",
      "content": [
        {
          "type": "input_text",
          "text": "帮我从产品、技术、测试三个角度分析这个需求"
        }
      ]
    }
  ],
  "tools": [
    {
      "type": "function",
      "name": "search_docs",
      "description": "搜索内部文档",
      "parameters": {
        "type": "object",
        "properties": {
          "query": { "type": "string" }
        },
        "required": ["query"]
      }
    }
  ],
  "stream": true,
  "user": "user_1001",
  "metadata": {
    "session_uid": "sess_1001",
    "client_type": "web",
    "enable_thought_summary": true,
    "enable_execution_details": true
  }
}
字段约束
标准兼容字段
平台兼容以下字段：
● model
● input
● tools
● stream
● user
● metadata
平台扩展字段
平台自定义字段全部放入 metadata，不新增顶层私有字段。建议支持：
● session_uid
● trace_id
● client_type
● attachments
● enable_thought_summary
● enable_execution_details
● biz_scene
设计原则
● 所有平台扩展能力不污染标准顶层字段
● 所有执行链路都通过 metadata 与业务系统关联
● 所有前端推理请求统一走 /v1/responses

12.3.3 非流式返回
返回示例
{
  "id": "resp_abc123",
  "object": "response",
  "created_at": 1770000000,
  "status": "completed",
  "model": "agent-langgraph-v1",
  "output": [
    {
      "id": "msg_001",
      "type": "message",
      "role": "assistant",
      "content": [
        {
          "type": "output_text",
          "text": "从产品、技术、测试三个视角分析如下……"
        }
      ]
    }
  ],
  "usage": {
    "input_tokens": 120,
    "output_tokens": 280,
    "total_tokens": 400
  },
  "metadata": {
    "session_uid": "sess_1001",
    "execution_uid": "exec_3001"
  }
}
说明
响应中的：
● id 映射为平台侧 response_id
● metadata.execution_uid 用于关联平台执行链路
● usage 用于落库统计

12.3.4 流式返回策略
OpenAI 官方 Responses API 有独立的 streaming events 体系，因此本项目流式输出也以 Responses 事件语义为标准，不再使用 chat completion chunk 风格。(OpenAI 平台)
平台策略
● 标准文本输出：通过 /v1/responses 流式返回
● 执行过程详情：通过 /api/executions/{execution_uid}/events 获取
● 前端页面同时消费两类流或“主流 + 回查接口”
原因
这样可以保证：
● 推理兼容层保持标准化
● LangGraph 执行明细不强塞到标准响应对象中
● 平台仍然能完整展示 thought summary、tool logs、subagent logs 和节点时间线

12.4 平台业务接口设计
12.4.1 用户接口
创建用户
POST /api/users
请求示例：
{
  "user_uid": "user_1001",
  "username": "jiejie",
  "nickname": "Jie",
  "email": "jie@example.com"
}
获取用户详情
GET /api/users/{user_uid}
用户对象定义
{
  "id": 1,
  "user_uid": "user_1001",
  "username": "jiejie",
  "nickname": "Jie",
  "email": "jie@example.com",
  "status": 1
}
设计要求
● user_uid 为平台对外唯一用户标识
● /v1/responses 中的 user 字段映射到 users.user_uid
● 业务内部使用 users.id 进行关联

12.4.2 会话接口
创建会话
POST /api/sessions
请求示例：
{
  "user_uid": "user_1001",
  "title": "新会话"
}
返回示例：
{
  "code": 0,
  "message": "success",
  "data": {
    "session_uid": "sess_1001",
    "title": "新会话",
    "status": "idle"
  }
}
获取会话列表
GET /api/sessions?user_uid=user_1001&page=1&page_size=20
获取会话详情
GET /api/sessions/{session_uid}
更新会话
PUT /api/sessions/{session_uid}
删除会话
DELETE /api/sessions/{session_uid}
设计要求
● 对外仅暴露 session_uid
● 内部使用数值型主键 id
● 历史会话以 updated_at 倒序展示

12.4.3 消息接口
获取消息列表
GET /api/sessions/{session_uid}/messages?page=1&page_size=50
返回对象建议
{
  "code": 0,
  "message": "success",
  "data": {
    "total": 2,
    "list": [
      {
        "message_uid": "msg_1001",
        "role": "user",
        "content": "帮我分析这个需求",
        "message_type": "normal",
        "created_at": "2026-04-09 10:00:00"
      },
      {
        "message_uid": "msg_1002",
        "role": "assistant",
        "content": "从产品、技术、测试三个视角分析如下……",
        "message_type": "final",
        "created_at": "2026-04-09 10:00:08"
      }
    ]
  }
}
设计要求
● 消息为会话历史展示源
● assistant 最终答复单独保存
● thought summary 不直接混入普通消息流，而由独立执行记录提供

12.4.4 执行接口
获取执行详情
GET /api/executions/{execution_uid}
返回示例：
{
  "code": 0,
  "message": "success",
  "data": {
    "execution_uid": "exec_3001",
    "response_id": "resp_abc123",
    "session_uid": "sess_1001",
    "user_uid": "user_1001",
    "model": "agent-langgraph-v1",
    "execution_status": "success",
    "started_at": "2026-04-09 10:15:00",
    "ended_at": "2026-04-09 10:15:15"
  }
}
获取执行事件
GET /api/executions/{execution_uid}/events
用途：
● 页面刷新后恢复执行过程
● 前端回放执行时间线
● 调试 LangGraph 执行轨迹
获取节点详情
GET /api/executions/{execution_uid}/nodes
获取工具调用详情
GET /api/executions/{execution_uid}/tools
获取 subagent 详情
GET /api/executions/{execution_uid}/subagents
停止执行
POST /api/chat/stop
请求示例：
{
  "execution_uid": "exec_3001"
}
设计要求
● 执行对象是 LangGraph 一次完整运行实例
● execution_uid 对外唯一
● response_id 关联 /v1/responses 返回对象
● 所有过程型数据均挂在 execution 下

12.5 字段映射规则
12.5.1 /v1/responses 到平台内部字段
● user -> users.user_uid
● model -> executions.model
● metadata.session_uid -> sessions.session_uid
● stream -> executions.stream
● id -> executions.response_id
● usage.input_tokens -> executions.input_tokens
● usage.output_tokens -> executions.output_tokens
● usage.total_tokens -> executions.total_tokens
12.5.2 业务规则
● 若 metadata.session_uid 已存在，则进入已有会话
● 若不存在，则由业务层先创建会话
● 每次 /v1/responses 调用都会生成一条 executions
● 每次用户输入至少生成一条 messages(role=user)
● 每次最终回复至少生成一条 messages(role=assistant, message_type=final)

12.6 接口规范要求
通用返回格式
业务接口统一返回：
{
  "code": 0,
  "message": "success",
  "data": {}
}
错误码建议
● 4001：user not found
● 4002：session not found
● 4003：execution not found
● 4004：invalid request
● 5001：model execution failed
● 5002：tool execution failed
● 5003：stream interrupted
鉴权要求
● 所有 /api/* 接口必须登录鉴权
● /v1/responses 可走 API Key 或平台 Token
● 鉴权后服务端需拿到平台 user_id
