下面是一份 MySQL 8 最终建表 SQL，按你这套 PRD 直接可落地：
● 统一兼容 /v1/responses
● 包含 用户 / 会话 / 消息 / 执行 / 节点 / 工具 / subagent / thought summary / 事件流
● 使用 对外 UID + 内部自增主键
● 处理了 messages.execution_id 和 executions.message_id 的循环关联问题
● 默认采用 软删除优先，所以外键删除策略以 RESTRICT / SET NULL 为主，不做大面积级联删除

-- =========================================================
-- Project: LangGraph Agent Platform
-- DB: MySQL 8.x
-- Charset: utf8mb4
-- Desc: Final schema for /v1/responses-compatible agent platform
-- =========================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- =========================================================
-- Drop tables (child first)
-- =========================================================
DROP TABLE IF EXISTS `execution_events`;
DROP TABLE IF EXISTS `thought_summaries`;
DROP TABLE IF EXISTS `subagent_records`;
DROP TABLE IF EXISTS `tool_calls`;
DROP TABLE IF EXISTS `execution_nodes`;
DROP TABLE IF EXISTS `executions`;
DROP TABLE IF EXISTS `messages`;
DROP TABLE IF EXISTS `sessions`;
DROP TABLE IF EXISTS `users`;

SET FOREIGN_KEY_CHECKS = 1;

-- =========================================================
-- 1. users
-- =========================================================
CREATE TABLE `users` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `user_uid` VARCHAR(64) NOT NULL COMMENT '对外用户唯一标识，对应 /v1/responses.user',
  `username` VARCHAR(100) DEFAULT NULL COMMENT '用户名',
  `nickname` VARCHAR(100) DEFAULT NULL COMMENT '昵称',
  `email` VARCHAR(255) DEFAULT NULL COMMENT '邮箱',
  `phone` VARCHAR(32) DEFAULT NULL COMMENT '手机号',
  `avatar_url` VARCHAR(500) DEFAULT NULL COMMENT '头像地址',
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '状态：1启用 0禁用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_uid` (`user_uid`),
  UNIQUE KEY `uk_email` (`email`),
  KEY `idx_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户表';

-- =========================================================
-- 2. sessions
-- =========================================================
CREATE TABLE `sessions` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `session_uid` VARCHAR(64) NOT NULL COMMENT '对外会话唯一标识',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `title` VARCHAR(255) NOT NULL DEFAULT '新会话' COMMENT '会话标题',
  `status` VARCHAR(32) NOT NULL DEFAULT 'idle' COMMENT '状态：idle/running/completed/failed/stopped',
  `last_message_preview` VARCHAR(500) DEFAULT NULL COMMENT '最后消息预览',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '是否软删除：0否 1是',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_session_uid` (`session_uid`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_user_updated` (`user_id`, `updated_at`),
  CONSTRAINT `fk_sessions_user_id`
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='会话表';

-- =========================================================
-- 3. messages
-- Note:
-- 先不加 execution_id 外键，避免与 executions.message_id 形成循环依赖；
-- 在 executions 创建完成后，通过 ALTER TABLE 再补。
-- =========================================================
CREATE TABLE `messages` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `message_uid` VARCHAR(64) NOT NULL COMMENT '对外消息唯一标识',
  `session_id` BIGINT UNSIGNED NOT NULL COMMENT '会话ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `execution_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '所属执行ID，可为空，后续补外键',
  `role` VARCHAR(32) NOT NULL COMMENT '角色：system/user/assistant/tool',
  `message_type` VARCHAR(32) NOT NULL DEFAULT 'normal' COMMENT '类型：normal/final/error',
  `name` VARCHAR(128) DEFAULT NULL COMMENT '消息名，兼容标准消息字段',
  `content` LONGTEXT DEFAULT NULL COMMENT '消息内容',
  `tool_calls` JSON DEFAULT NULL COMMENT '兼容工具调用结构',
  `tool_call_id` VARCHAR(64) DEFAULT NULL COMMENT '工具调用ID',
  `content_format` VARCHAR(32) NOT NULL DEFAULT 'markdown' COMMENT '内容格式：text/markdown/json',
  `token_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'token数',
  `seq_no` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '会话内顺序号',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_message_uid` (`message_uid`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_session_seq` (`session_id`, `seq_no`),
  CONSTRAINT `fk_messages_session_id`
    FOREIGN KEY (`session_id`) REFERENCES `sessions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_messages_user_id`
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='消息表';

-- =========================================================
-- 4. executions
-- 对应一次 /v1/responses 调用产生的一次平台执行
-- =========================================================
CREATE TABLE `executions` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `execution_uid` VARCHAR(64) NOT NULL COMMENT '对外执行唯一标识',
  `response_id` VARCHAR(128) DEFAULT NULL COMMENT '对应 /v1/responses 返回的 response.id',
  `session_id` BIGINT UNSIGNED NOT NULL COMMENT '会话ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `message_id` BIGINT UNSIGNED NOT NULL COMMENT '本次执行对应的用户消息ID',
  `trace_id` VARCHAR(128) NOT NULL COMMENT '链路追踪ID',
  `model` VARCHAR(128) NOT NULL COMMENT '模型或 Agent 模式名',
  `stream` TINYINT NOT NULL DEFAULT 1 COMMENT '是否流式：1是 0否',
  `execution_status` VARCHAR(32) NOT NULL DEFAULT 'running' COMMENT '状态：running/success/failed/stopped',
  `finish_reason` VARCHAR(32) DEFAULT NULL COMMENT '结束原因：stop/tool_calls/length/error',
  `input_tokens` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '输入token',
  `output_tokens` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '输出token',
  `total_tokens` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '总token',
  `error_code` VARCHAR(64) DEFAULT NULL COMMENT '错误码',
  `error_message` VARCHAR(1000) DEFAULT NULL COMMENT '错误信息',
  `started_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '开始时间',
  `ended_at` DATETIME DEFAULT NULL COMMENT '结束时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_execution_uid` (`execution_uid`),
  UNIQUE KEY `uk_response_id` (`response_id`),
  UNIQUE KEY `uk_trace_id` (`trace_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_message_id` (`message_id`),
  KEY `idx_status_started_at` (`execution_status`, `started_at`),
  CONSTRAINT `fk_executions_session_id`
    FOREIGN KEY (`session_id`) REFERENCES `sessions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_executions_user_id`
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_executions_message_id`
    FOREIGN KEY (`message_id`) REFERENCES `messages`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='执行记录表';

-- =========================================================
-- 回补 messages.execution_id 外键
-- 说明：
-- 这里使用 SET NULL，避免删除执行记录时消息表形成强循环删除约束
-- =========================================================
ALTER TABLE `messages`
  ADD CONSTRAINT `fk_messages_execution_id`
  FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
  ON DELETE SET NULL ON UPDATE CASCADE;

-- =========================================================
-- 5. execution_nodes
-- =========================================================
CREATE TABLE `execution_nodes` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `execution_id` BIGINT UNSIGNED NOT NULL COMMENT '执行ID',
  `node_name` VARCHAR(128) NOT NULL COMMENT '节点名称',
  `node_type` VARCHAR(64) NOT NULL COMMENT '节点类型：planner/router/tool_executor/subagent/merge/respond',
  `status` VARCHAR(32) NOT NULL DEFAULT 'pending' COMMENT '状态：pending/running/success/failed/skipped',
  `summary` VARCHAR(1000) DEFAULT NULL COMMENT '节点摘要',
  `input_payload` JSON DEFAULT NULL COMMENT '节点输入',
  `output_payload` JSON DEFAULT NULL COMMENT '节点输出',
  `started_at` DATETIME DEFAULT NULL COMMENT '开始时间',
  `ended_at` DATETIME DEFAULT NULL COMMENT '结束时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_execution_node` (`execution_id`, `node_name`),
  KEY `idx_execution_status` (`execution_id`, `status`),
  CONSTRAINT `fk_execution_nodes_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='节点执行记录表';

-- =========================================================
-- 6. tool_calls
-- =========================================================
CREATE TABLE `tool_calls` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `execution_id` BIGINT UNSIGNED NOT NULL COMMENT '执行ID',
  `node_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '节点ID',
  `tool_name` VARCHAR(128) NOT NULL COMMENT '工具名称',
  `tool_args` JSON DEFAULT NULL COMMENT '工具参数',
  `raw_result` JSON DEFAULT NULL COMMENT '工具原始结果',
  `result_summary` VARCHAR(2000) DEFAULT NULL COMMENT '工具结果摘要',
  `status` VARCHAR(32) NOT NULL DEFAULT 'running' COMMENT '状态：running/success/failed',
  `error_message` VARCHAR(1000) DEFAULT NULL COMMENT '错误信息',
  `started_at` DATETIME DEFAULT NULL COMMENT '开始时间',
  `ended_at` DATETIME DEFAULT NULL COMMENT '结束时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_node_id` (`node_id`),
  KEY `idx_tool_name` (`tool_name`),
  KEY `idx_execution_status` (`execution_id`, `status`),
  CONSTRAINT `fk_tool_calls_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_tool_calls_node_id`
    FOREIGN KEY (`node_id`) REFERENCES `execution_nodes`(`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='工具调用记录表';

-- =========================================================
-- 7. subagent_records
-- =========================================================
CREATE TABLE `subagent_records` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `execution_id` BIGINT UNSIGNED NOT NULL COMMENT '执行ID',
  `node_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '节点ID',
  `agent_name` VARCHAR(128) NOT NULL COMMENT '子Agent名称',
  `role_desc` VARCHAR(255) DEFAULT NULL COMMENT '职责说明',
  `status` VARCHAR(32) NOT NULL DEFAULT 'running' COMMENT '状态：running/success/failed',
  `input_payload` JSON DEFAULT NULL COMMENT '输入内容',
  `output_summary` VARCHAR(2000) DEFAULT NULL COMMENT '输出摘要',
  `output_payload` JSON DEFAULT NULL COMMENT '输出详情',
  `started_at` DATETIME DEFAULT NULL COMMENT '开始时间',
  `ended_at` DATETIME DEFAULT NULL COMMENT '结束时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_node_id` (`node_id`),
  KEY `idx_agent_name` (`agent_name`),
  KEY `idx_execution_status` (`execution_id`, `status`),
  CONSTRAINT `fk_subagent_records_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_subagent_records_node_id`
    FOREIGN KEY (`node_id`) REFERENCES `execution_nodes`(`id`)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='子Agent执行记录表';

-- =========================================================
-- 8. thought_summaries
-- 只保存对用户可见的摘要，不保存原始推理
-- =========================================================
CREATE TABLE `thought_summaries` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `execution_id` BIGINT UNSIGNED NOT NULL COMMENT '执行ID',
  `stage` VARCHAR(64) NOT NULL COMMENT '阶段：planning/routing/tooling/merging/responding',
  `summary` VARCHAR(2000) NOT NULL COMMENT '摘要内容',
  `seq_no` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '顺序号',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_execution_seq` (`execution_id`, `seq_no`),
  CONSTRAINT `fk_thought_summaries_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='思考摘要表';

-- =========================================================
-- 9. execution_events
-- 用于执行过程恢复 / 回放
-- =========================================================
CREATE TABLE `execution_events` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部主键',
  `execution_id` BIGINT UNSIGNED NOT NULL COMMENT '执行ID',
  `event_type` VARCHAR(64) NOT NULL COMMENT '事件类型',
  `event_payload` JSON NOT NULL COMMENT '事件内容',
  `seq_no` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '顺序号',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_execution_seq` (`execution_id`, `seq_no`),
  KEY `idx_event_type` (`event_type`),
  CONSTRAINT `fk_execution_events_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='执行事件表';

-- =========================================================
-- Recommended seed comments / examples (optional)
-- =========================================================
-- users.user_uid            -> 对应 /v1/responses.user
-- sessions.session_uid      -> 对应 metadata.session_uid
-- executions.response_id    -> 对应 /v1/responses 返回的 id
-- executions.model          -> 对应 /v1/responses.model
-- executions.input/output   -> 对应 usage
-- messages(role=assistant)  -> 存最终输出文本
-- thought_summaries         -> 存对用户可见的思考摘要
-- execution_events          -> 存事件流，支持刷新恢复与回放

这份 SQL 的几个关键点
1. 为什么保留 response_id
因为你现在统一兼容的是 /v1/responses，所以执行表里不应该再叫 openai_request_id，改成 response_id 更准确。
2. 为什么 thought_summaries 单独成表
因为它是“面向用户展示的结构化思考摘要”，不等于普通消息，也不等于节点日志。
3. 为什么 execution_events 建议保留
因为你这个产品前端要展示：
● 节点时间线
● 工具调用过程
● subagent 状态
● 页面刷新恢复
这张表非常有用。
4. 为什么删除策略不用大面积 CASCADE
因为这个系统更适合：
● 用户、会话、消息做软删除
● 执行记录做审计留痕
● 避免误删一条主记录导致整条链路全没了

建议你接下来补的两样
第一，补一版 初始化测试数据 SQL，方便前后端联调。
第二，补一版 SQLAlchemy ORM 模型最终稿，这样 Python 后端就能直接接着写。