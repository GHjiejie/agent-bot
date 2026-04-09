SET NAMES utf8mb4;
CREATE TABLE `users` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_uid` VARCHAR(64) NOT NULL,
  `username` VARCHAR(100) DEFAULT NULL,
  `nickname` VARCHAR(100) DEFAULT NULL,
  `email` VARCHAR(255) DEFAULT NULL,
  `phone` VARCHAR(32) DEFAULT NULL,
  `avatar_url` VARCHAR(500) DEFAULT NULL,
  `status` TINYINT NOT NULL DEFAULT 1,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_uid` (`user_uid`),
  UNIQUE KEY `uk_email` (`email`),
  KEY `idx_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `sessions` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_uid` VARCHAR(64) NOT NULL,
  `user_id` BIGINT UNSIGNED NOT NULL,
  `title` VARCHAR(255) NOT NULL DEFAULT '新会话',
  `status` VARCHAR(32) NOT NULL DEFAULT 'idle',
  `last_message_preview` VARCHAR(500) DEFAULT NULL,
  `is_deleted` TINYINT NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_session_uid` (`session_uid`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_user_updated` (`user_id`, `updated_at`),
  CONSTRAINT `fk_sessions_user_id`
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `messages` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `message_uid` VARCHAR(64) NOT NULL,
  `session_id` BIGINT UNSIGNED NOT NULL,
  `user_id` BIGINT UNSIGNED NOT NULL,
  `execution_id` BIGINT UNSIGNED DEFAULT NULL,
  `role` VARCHAR(32) NOT NULL,
  `message_type` VARCHAR(32) NOT NULL DEFAULT 'normal',
  `name` VARCHAR(128) DEFAULT NULL,
  `content` LONGTEXT DEFAULT NULL,
  `tool_calls` JSON DEFAULT NULL,
  `tool_call_id` VARCHAR(64) DEFAULT NULL,
  `content_format` VARCHAR(32) NOT NULL DEFAULT 'markdown',
  `token_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `seq_no` INT UNSIGNED NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `executions` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `execution_uid` VARCHAR(64) NOT NULL,
  `response_id` VARCHAR(128) DEFAULT NULL,
  `session_id` BIGINT UNSIGNED NOT NULL,
  `user_id` BIGINT UNSIGNED NOT NULL,
  `message_id` BIGINT UNSIGNED NOT NULL,
  `trace_id` VARCHAR(128) NOT NULL,
  `model` VARCHAR(128) NOT NULL,
  `stream` TINYINT NOT NULL DEFAULT 1,
  `execution_status` VARCHAR(32) NOT NULL DEFAULT 'running',
  `finish_reason` VARCHAR(32) DEFAULT NULL,
  `input_tokens` INT UNSIGNED NOT NULL DEFAULT 0,
  `output_tokens` INT UNSIGNED NOT NULL DEFAULT 0,
  `total_tokens` INT UNSIGNED NOT NULL DEFAULT 0,
  `error_code` VARCHAR(64) DEFAULT NULL,
  `error_message` VARCHAR(1000) DEFAULT NULL,
  `started_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `ended_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE `messages`
  ADD CONSTRAINT `fk_messages_execution_id`
  FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
  ON DELETE SET NULL ON UPDATE CASCADE;

CREATE TABLE `execution_nodes` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `execution_id` BIGINT UNSIGNED NOT NULL,
  `node_name` VARCHAR(128) NOT NULL,
  `node_type` VARCHAR(64) NOT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'pending',
  `summary` VARCHAR(1000) DEFAULT NULL,
  `input_payload` JSON DEFAULT NULL,
  `output_payload` JSON DEFAULT NULL,
  `started_at` DATETIME DEFAULT NULL,
  `ended_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_execution_node` (`execution_id`, `node_name`),
  KEY `idx_execution_status` (`execution_id`, `status`),
  CONSTRAINT `fk_execution_nodes_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `tool_calls` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `execution_id` BIGINT UNSIGNED NOT NULL,
  `node_id` BIGINT UNSIGNED DEFAULT NULL,
  `tool_name` VARCHAR(128) NOT NULL,
  `tool_args` JSON DEFAULT NULL,
  `raw_result` JSON DEFAULT NULL,
  `result_summary` VARCHAR(2000) DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'running',
  `error_message` VARCHAR(1000) DEFAULT NULL,
  `started_at` DATETIME DEFAULT NULL,
  `ended_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `subagent_records` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `execution_id` BIGINT UNSIGNED NOT NULL,
  `node_id` BIGINT UNSIGNED DEFAULT NULL,
  `agent_name` VARCHAR(128) NOT NULL,
  `role_desc` VARCHAR(255) DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'running',
  `input_payload` JSON DEFAULT NULL,
  `output_summary` VARCHAR(2000) DEFAULT NULL,
  `output_payload` JSON DEFAULT NULL,
  `started_at` DATETIME DEFAULT NULL,
  `ended_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `thought_summaries` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `execution_id` BIGINT UNSIGNED NOT NULL,
  `stage` VARCHAR(64) NOT NULL,
  `summary` VARCHAR(2000) NOT NULL,
  `seq_no` INT UNSIGNED NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_execution_seq` (`execution_id`, `seq_no`),
  CONSTRAINT `fk_thought_summaries_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `execution_events` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `execution_id` BIGINT UNSIGNED NOT NULL,
  `event_type` VARCHAR(64) NOT NULL,
  `event_payload` JSON NOT NULL,
  `seq_no` INT UNSIGNED NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_execution_id` (`execution_id`),
  KEY `idx_execution_seq` (`execution_id`, `seq_no`),
  KEY `idx_event_type` (`event_type`),
  CONSTRAINT `fk_execution_events_execution_id`
    FOREIGN KEY (`execution_id`) REFERENCES `executions`(`id`)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
