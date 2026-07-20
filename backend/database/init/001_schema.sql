-- Enterprise AI Customer Service System - MySQL schema
-- Target: MySQL 8.0+, InnoDB, utf8mb4

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

CREATE TABLE IF NOT EXISTS `users` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `email` VARCHAR(255) NOT NULL,
    `password_hash` VARCHAR(255) NOT NULL,
    `full_name` VARCHAR(128) NULL,
    `role` ENUM('customer', 'agent', 'admin') NOT NULL DEFAULT 'customer',
    `status` ENUM('active', 'locked', 'disabled', 'deleted') NOT NULL DEFAULT 'active',
    `last_login_at` DATETIME(6) NULL,
    `password_updated_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `deleted_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_users_uuid` (`uuid`),
    UNIQUE KEY `uq_users_email` (`email`),
    KEY `idx_users_role_status` (`role`, `status`),
    KEY `idx_users_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `sessions` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `user_id` BIGINT UNSIGNED NOT NULL,
    `title` VARCHAR(255) NULL,
    `channel` ENUM('web', 'api', 'admin', 'integration') NOT NULL DEFAULT 'web',
    `status` ENUM('active', 'closed', 'archived') NOT NULL DEFAULT 'active',
    `last_message_at` DATETIME(6) NULL,
    `metadata` JSON NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `closed_at` DATETIME(6) NULL,
    `deleted_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_sessions_uuid` (`uuid`),
    KEY `idx_sessions_user_status_last_message` (`user_id`, `status`, `last_message_at`),
    KEY `idx_sessions_status_created_at` (`status`, `created_at`),
    CONSTRAINT `fk_sessions_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `messages` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `session_id` BIGINT UNSIGNED NOT NULL,
    `user_id` BIGINT UNSIGNED NULL,
    `parent_message_id` BIGINT UNSIGNED NULL,
    `role` ENUM('user', 'assistant', 'system', 'tool') NOT NULL,
    `content` LONGTEXT NOT NULL,
    `content_hash` CHAR(64) NULL,
    `model_name` VARCHAR(128) NULL,
    `prompt_tokens` INT UNSIGNED NOT NULL DEFAULT 0,
    `completion_tokens` INT UNSIGNED NOT NULL DEFAULT 0,
    `latency_ms` INT UNSIGNED NULL,
    `finish_reason` VARCHAR(64) NULL,
    `citations` JSON NULL,
    `retrieval_snapshot` JSON NULL,
    `metadata` JSON NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_messages_uuid` (`uuid`),
    KEY `idx_messages_session_created` (`session_id`, `created_at`, `id`),
    KEY `idx_messages_user_created` (`user_id`, `created_at`),
    KEY `idx_messages_parent` (`parent_message_id`),
    KEY `idx_messages_role_created` (`role`, `created_at`),
    CONSTRAINT `fk_messages_session_id`
        FOREIGN KEY (`session_id`) REFERENCES `sessions` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT `fk_messages_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT `fk_messages_parent_message_id`
        FOREIGN KEY (`parent_message_id`) REFERENCES `messages` (`id`)
        ON UPDATE CASCADE
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `knowledge_bases` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `user_id` BIGINT UNSIGNED NOT NULL,
    `name` VARCHAR(255) NOT NULL,
    `description` TEXT NULL,
    `collection_name` VARCHAR(255) NOT NULL,
    `document_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `deleted_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_kb_uuid` (`uuid`),
    UNIQUE KEY `uq_kb_user_collection` (`user_id`, `collection_name`),
    KEY `idx_kb_user` (`user_id`),
    KEY `idx_kb_created` (`created_at`),
    CONSTRAINT `fk_kb_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `knowledge_documents` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `knowledge_base_id` BIGINT UNSIGNED NOT NULL,
    `uploaded_by` BIGINT UNSIGNED NOT NULL,
    `original_filename` VARCHAR(255) NOT NULL,
    `stored_filename` VARCHAR(255) NOT NULL,
    `file_type` ENUM('txt', 'md', 'pdf') NOT NULL,
    `mime_type` VARCHAR(128) NOT NULL,
    `storage_path` VARCHAR(512) NOT NULL,
    `file_size_bytes` BIGINT UNSIGNED NOT NULL,
    `content_hash` CHAR(64) NOT NULL,
    `status` ENUM('uploaded', 'parsing', 'parsed', 'embedding', 'ready', 'failed', 'deleted') NOT NULL DEFAULT 'uploaded',
    `chunk_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `parser_version` VARCHAR(64) NULL,
    `error_message` VARCHAR(1024) NULL,
    `metadata` JSON NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `processed_at` DATETIME(6) NULL,
    `deleted_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_knowledge_documents_uuid` (`uuid`),
    KEY `idx_knowledge_documents_hash` (`content_hash`),
    KEY `idx_knowledge_documents_status_created` (`status`, `created_at`),
    KEY `idx_knowledge_documents_uploaded_by_created` (`uploaded_by`, `created_at`),
    KEY `idx_knowledge_documents_file_type` (`file_type`),
    KEY `idx_knowledge_documents_kb` (`knowledge_base_id`),
    CONSTRAINT `fk_knowledge_documents_kb`
        FOREIGN KEY (`knowledge_base_id`) REFERENCES `knowledge_bases` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT `fk_knowledge_documents_uploaded_by`
        FOREIGN KEY (`uploaded_by`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `knowledge_chunks` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `document_id` BIGINT UNSIGNED NOT NULL,
    `chunk_index` INT UNSIGNED NOT NULL,
    `content` TEXT NOT NULL,
    `content_hash` CHAR(64) NOT NULL,
    `token_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `embedding_model` VARCHAR(128) NOT NULL,
    `vector_collection` VARCHAR(128) NOT NULL,
    `vector_id` VARCHAR(191) NOT NULL,
    `page_number` INT UNSIGNED NULL,
    `section_title` VARCHAR(255) NULL,
    `metadata` JSON NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    `deleted_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_knowledge_chunks_uuid` (`uuid`),
    UNIQUE KEY `uq_knowledge_chunks_document_index` (`document_id`, `chunk_index`),
    UNIQUE KEY `uq_knowledge_chunks_vector_ref` (`vector_collection`, `vector_id`),
    KEY `idx_knowledge_chunks_document_created` (`document_id`, `created_at`),
    KEY `idx_knowledge_chunks_content_hash` (`content_hash`),
    KEY `idx_knowledge_chunks_embedding_model` (`embedding_model`),
    CONSTRAINT `fk_knowledge_chunks_document_id`
        FOREIGN KEY (`document_id`) REFERENCES `knowledge_documents` (`id`)
        ON UPDATE CASCADE
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `feedback` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `user_id` BIGINT UNSIGNED NOT NULL,
    `message_id` BIGINT UNSIGNED NOT NULL,
    `chunk_id` BIGINT UNSIGNED NULL,
    `rating` TINYINT UNSIGNED NOT NULL,
    `category` ENUM('helpful', 'not_helpful', 'incorrect', 'unsafe', 'missing_citation', 'other') NOT NULL,
    `comment` TEXT NULL,
    `citation_snapshot` JSON NULL,
    `chunk_unique_key` BIGINT UNSIGNED GENERATED ALWAYS AS (COALESCE(`chunk_id`, 0)) STORED,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_feedback_uuid` (`uuid`),
    UNIQUE KEY `uq_feedback_user_message_chunk` (`user_id`, `message_id`, `chunk_unique_key`),
    KEY `idx_feedback_message_created` (`message_id`, `created_at`),
    KEY `idx_feedback_chunk_created` (`chunk_id`, `created_at`),
    KEY `idx_feedback_rating_category` (`rating`, `category`),
    CONSTRAINT `chk_feedback_rating_range` CHECK (`rating` BETWEEN 1 AND 5),
    CONSTRAINT `fk_feedback_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT `fk_feedback_message_id`
        FOREIGN KEY (`message_id`) REFERENCES `messages` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT `fk_feedback_chunk_id`
        FOREIGN KEY (`chunk_id`) REFERENCES `knowledge_chunks` (`id`)
        ON UPDATE CASCADE
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `daily_usage` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `user_id` BIGINT UNSIGNED NOT NULL,
    `usage_date` DATE NOT NULL,
    `message_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `assistant_message_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `upload_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `retrieval_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `prompt_tokens` BIGINT UNSIGNED NOT NULL DEFAULT 0,
    `completion_tokens` BIGINT UNSIGNED NOT NULL DEFAULT 0,
    `embedding_tokens` BIGINT UNSIGNED NOT NULL DEFAULT 0,
    `llm_request_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `llm_error_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_daily_usage_uuid` (`uuid`),
    UNIQUE KEY `uq_daily_usage_user_date` (`user_id`, `usage_date`),
    KEY `idx_daily_usage_date` (`usage_date`),
    CONSTRAINT `fk_daily_usage_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `system_logs` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `uuid` CHAR(36) NOT NULL,
    `trace_id` VARCHAR(64) NULL,
    `request_id` VARCHAR(64) NULL,
    `user_id` BIGINT UNSIGNED NULL,
    `level` ENUM('debug', 'info', 'warning', 'error', 'critical') NOT NULL,
    `event_type` VARCHAR(96) NOT NULL,
    `source` VARCHAR(128) NOT NULL,
    `message` VARCHAR(1024) NOT NULL,
    `error_code` VARCHAR(64) NULL,
    `payload` JSON NULL,
    `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_system_logs_uuid` (`uuid`),
    KEY `idx_system_logs_trace_id` (`trace_id`),
    KEY `idx_system_logs_request_id` (`request_id`),
    KEY `idx_system_logs_user_created` (`user_id`, `created_at`),
    KEY `idx_system_logs_level_created` (`level`, `created_at`),
    KEY `idx_system_logs_event_created` (`event_type`, `created_at`),
    KEY `idx_system_logs_created_at` (`created_at`),
    CONSTRAINT `fk_system_logs_user_id`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON UPDATE CASCADE
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;
