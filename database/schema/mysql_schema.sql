-- MySQL 8 Schema DDL for School Procurement Forecast & Reorder Advisory Workbench
CREATE DATABASE IF NOT EXISTS school_procurement CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE school_procurement;
SET FOREIGN_KEY_CHECKS = 0;

-- Table: audit_logs
DROP TABLE IF EXISTS audit_logs;
CREATE TABLE `audit_logs` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int DEFAULT NULL,
  `username` varchar(80) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `role_name` varchar(40) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `school_id` int DEFAULT NULL,
  `action` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `entity_type` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `entity_id` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `details_json` text COLLATE utf8mb4_unicode_ci,
  `ip_address` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_audit_logs_created_at` (`created_at`),
  KEY `ix_audit_logs_action` (`action`),
  KEY `ix_audit_logs_user_id` (`user_id`),
  KEY `ix_audit_logs_entity_type` (`entity_type`),
  KEY `ix_audit_logs_school_id` (`school_id`),
  CONSTRAINT `audit_logs_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`),
  CONSTRAINT `audit_logs_ibfk_2` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=31 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: forecast_evaluations
DROP TABLE IF EXISTS forecast_evaluations;
CREATE TABLE `forecast_evaluations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `model_version` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `category_id` int DEFAULT NULL,
  `category_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `sample_count` int NOT NULL,
  `train_window` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `holdout_window` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `model_mae` decimal(12,4) NOT NULL,
  `baseline_mae` decimal(12,4) NOT NULL,
  `improvement_pct` decimal(8,2) DEFAULT NULL,
  `winner` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  `interval_coverage_pct` decimal(6,2) DEFAULT NULL,
  `evaluated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `category_id` (`category_id`),
  KEY `ix_forecast_evaluations_model_version` (`model_version`),
  CONSTRAINT `forecast_evaluations_ibfk_1` FOREIGN KEY (`category_id`) REFERENCES `item_categories` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: forecasts
DROP TABLE IF EXISTS forecasts;
CREATE TABLE `forecasts` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_id` int NOT NULL,
  `item_id` int NOT NULL,
  `model_version` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `run_date` date NOT NULL,
  `target_month` date NOT NULL,
  `predicted_qty` decimal(12,2) NOT NULL,
  `lower_bound` decimal(12,2) NOT NULL,
  `upper_bound` decimal(12,2) NOT NULL,
  `baseline_qty` decimal(12,2) NOT NULL,
  `calendar_adjustment_note` text COLLATE utf8mb4_unicode_ci,
  `explanation` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_forecast_school_item_month_ver` (`school_id`,`item_id`,`target_month`,`model_version`),
  KEY `ix_forecasts_item_id` (`item_id`),
  KEY `ix_forecasts_target_month` (`target_month`),
  KEY `ix_forecasts_school_id` (`school_id`),
  CONSTRAINT `forecasts_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `forecasts_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=1405 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: goods_receipt_items
DROP TABLE IF EXISTS goods_receipt_items;
CREATE TABLE `goods_receipt_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `goods_receipt_id` int NOT NULL,
  `purchase_order_item_id` int NOT NULL,
  `item_id` int NOT NULL,
  `accepted_qty` int NOT NULL,
  `rejected_qty` int NOT NULL,
  `rejection_reason` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `purchase_order_item_id` (`purchase_order_item_id`),
  KEY `item_id` (`item_id`),
  KEY `ix_goods_receipt_items_goods_receipt_id` (`goods_receipt_id`),
  CONSTRAINT `goods_receipt_items_ibfk_1` FOREIGN KEY (`goods_receipt_id`) REFERENCES `goods_receipts` (`id`),
  CONSTRAINT `goods_receipt_items_ibfk_2` FOREIGN KEY (`purchase_order_item_id`) REFERENCES `purchase_order_items` (`id`),
  CONSTRAINT `goods_receipt_items_ibfk_3` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=127 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: goods_receipts
DROP TABLE IF EXISTS goods_receipts;
CREATE TABLE `goods_receipts` (
  `id` int NOT NULL AUTO_INCREMENT,
  `grn_number` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `purchase_order_id` int NOT NULL,
  `school_id` int NOT NULL,
  `receipt_date` date NOT NULL,
  `delivery_note_ref` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `received_by` int NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_goods_receipts_grn_number` (`grn_number`),
  KEY `received_by` (`received_by`),
  KEY `ix_goods_receipts_purchase_order_id` (`purchase_order_id`),
  KEY `ix_goods_receipts_school_id` (`school_id`),
  CONSTRAINT `goods_receipts_ibfk_1` FOREIGN KEY (`purchase_order_id`) REFERENCES `purchase_orders` (`id`),
  CONSTRAINT `goods_receipts_ibfk_2` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `goods_receipts_ibfk_3` FOREIGN KEY (`received_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=43 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: inventory_movements
DROP TABLE IF EXISTS inventory_movements;
CREATE TABLE `inventory_movements` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_id` int NOT NULL,
  `item_id` int NOT NULL,
  `movement_type` enum('received','issued','adjusted') COLLATE utf8mb4_unicode_ci NOT NULL,
  `signed_quantity` int NOT NULL,
  `unit_cost` decimal(12,2) DEFAULT NULL,
  `reference_type` varchar(40) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reference_id` int DEFAULT NULL,
  `reference_code` varchar(80) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reason` text COLLATE utf8mb4_unicode_ci,
  `performed_by` int NOT NULL,
  `movement_date` datetime NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `performed_by` (`performed_by`),
  KEY `ix_inventory_movements_item_id` (`item_id`),
  KEY `ix_inventory_movements_school_id` (`school_id`),
  KEY `ix_inv_mov_school_item_date` (`school_id`,`item_id`,`movement_date`),
  KEY `ix_inventory_movements_movement_type` (`movement_type`),
  KEY `ix_inventory_movements_movement_date` (`movement_date`),
  CONSTRAINT `inventory_movements_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `inventory_movements_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `inventory_movements_ibfk_3` FOREIGN KEY (`performed_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=151 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: item_categories
DROP TABLE IF EXISTS item_categories;
CREATE TABLE `item_categories` (
  `id` int NOT NULL AUTO_INCREMENT,
  `code` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`),
  UNIQUE KEY `ix_item_categories_code` (`code`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: items
DROP TABLE IF EXISTS items;
CREATE TABLE `items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `item_code` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(180) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `category_id` int NOT NULL,
  `base_unit` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `pack_unit` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `pack_size` int NOT NULL,
  `moq` int NOT NULL,
  `standard_gst_rate` decimal(5,2) NOT NULL,
  `reference_unit_cost` decimal(12,2) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_items_item_code` (`item_code`),
  KEY `ix_items_name` (`name`),
  KEY `ix_items_category_id` (`category_id`),
  CONSTRAINT `items_ibfk_1` FOREIGN KEY (`category_id`) REFERENCES `item_categories` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=157 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: monthly_usage
DROP TABLE IF EXISTS monthly_usage;
CREATE TABLE `monthly_usage` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_id` int NOT NULL,
  `item_id` int NOT NULL,
  `usage_month` date NOT NULL,
  `quantity_used` decimal(12,2) NOT NULL,
  `source` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  `import_batch_id` int DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_monthly_usage_school_item_month` (`school_id`,`item_id`,`usage_month`),
  KEY `import_batch_id` (`import_batch_id`),
  KEY `ix_monthly_usage_school_id` (`school_id`),
  KEY `ix_monthly_usage_usage_month` (`usage_month`),
  KEY `ix_monthly_usage_item_id` (`item_id`),
  KEY `ix_usage_school_month` (`school_id`,`usage_month`),
  CONSTRAINT `monthly_usage_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `monthly_usage_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `monthly_usage_ibfk_3` FOREIGN KEY (`import_batch_id`) REFERENCES `usage_imports` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=8425 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: purchase_order_approvals
DROP TABLE IF EXISTS purchase_order_approvals;
CREATE TABLE `purchase_order_approvals` (
  `id` int NOT NULL AUTO_INCREMENT,
  `purchase_order_id` int NOT NULL,
  `approver_id` int NOT NULL,
  `decision` enum('approved','rejected','invalidated') COLLATE utf8mb4_unicode_ci NOT NULL,
  `comments` text COLLATE utf8mb4_unicode_ci,
  `decided_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `approver_id` (`approver_id`),
  KEY `ix_purchase_order_approvals_purchase_order_id` (`purchase_order_id`),
  CONSTRAINT `purchase_order_approvals_ibfk_1` FOREIGN KEY (`purchase_order_id`) REFERENCES `purchase_orders` (`id`),
  CONSTRAINT `purchase_order_approvals_ibfk_2` FOREIGN KEY (`approver_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: purchase_order_items
DROP TABLE IF EXISTS purchase_order_items;
CREATE TABLE `purchase_order_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `purchase_order_id` int NOT NULL,
  `item_id` int NOT NULL,
  `ordered_qty` int NOT NULL,
  `received_qty` int NOT NULL,
  `rejected_qty` int NOT NULL,
  `cancelled_qty` int NOT NULL,
  `unit_price` decimal(12,2) NOT NULL,
  `gst_rate` decimal(5,2) NOT NULL,
  `line_subtotal` decimal(14,2) NOT NULL,
  `line_gst` decimal(14,2) NOT NULL,
  `line_total` decimal(14,2) NOT NULL,
  `source_recommendation_id` int DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_purchase_order_items_purchase_order_id` (`purchase_order_id`),
  KEY `ix_purchase_order_items_item_id` (`item_id`),
  CONSTRAINT `purchase_order_items_ibfk_1` FOREIGN KEY (`purchase_order_id`) REFERENCES `purchase_orders` (`id`),
  CONSTRAINT `purchase_order_items_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=131 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: purchase_orders
DROP TABLE IF EXISTS purchase_orders;
CREATE TABLE `purchase_orders` (
  `id` int NOT NULL AUTO_INCREMENT,
  `po_number` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `school_id` int NOT NULL,
  `supplier_id` int NOT NULL,
  `purchase_request_id` int DEFAULT NULL,
  `status` enum('draft','approved','sent','partly_received','received','closed','cancelled') COLLATE utf8mb4_unicode_ci NOT NULL,
  `order_date` date NOT NULL,
  `promised_delivery_date` date DEFAULT NULL,
  `actual_completion_date` date DEFAULT NULL,
  `subtotal` decimal(14,2) NOT NULL,
  `gst_total` decimal(14,2) NOT NULL,
  `other_charges` decimal(14,2) NOT NULL,
  `grand_total` decimal(14,2) NOT NULL,
  `requires_principal_approval` tinyint(1) NOT NULL,
  `is_principal_approved` tinyint(1) NOT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `cancel_reason` text COLLATE utf8mb4_unicode_ci,
  `created_by` int NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_purchase_orders_po_number` (`po_number`),
  KEY `purchase_request_id` (`purchase_request_id`),
  KEY `created_by` (`created_by`),
  KEY `ix_purchase_orders_supplier_id` (`supplier_id`),
  KEY `ix_purchase_orders_promised_delivery_date` (`promised_delivery_date`),
  KEY `ix_purchase_orders_school_id` (`school_id`),
  KEY `ix_purchase_orders_status` (`status`),
  KEY `ix_purchase_orders_order_date` (`order_date`),
  CONSTRAINT `purchase_orders_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `purchase_orders_ibfk_2` FOREIGN KEY (`supplier_id`) REFERENCES `suppliers` (`id`),
  CONSTRAINT `purchase_orders_ibfk_3` FOREIGN KEY (`purchase_request_id`) REFERENCES `purchase_requests` (`id`),
  CONSTRAINT `purchase_orders_ibfk_4` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=47 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: purchase_request_items
DROP TABLE IF EXISTS purchase_request_items;
CREATE TABLE `purchase_request_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `purchase_request_id` int NOT NULL,
  `item_id` int NOT NULL,
  `requested_qty` int NOT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `item_id` (`item_id`),
  KEY `ix_purchase_request_items_purchase_request_id` (`purchase_request_id`),
  CONSTRAINT `purchase_request_items_ibfk_1` FOREIGN KEY (`purchase_request_id`) REFERENCES `purchase_requests` (`id`),
  CONSTRAINT `purchase_request_items_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: purchase_requests
DROP TABLE IF EXISTS purchase_requests;
CREATE TABLE `purchase_requests` (
  `id` int NOT NULL AUTO_INCREMENT,
  `pr_number` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `school_id` int NOT NULL,
  `requested_by` int NOT NULL,
  `required_by_date` date NOT NULL,
  `status` enum('draft','open','quoted','converted','cancelled') COLLATE utf8mb4_unicode_ci NOT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_purchase_requests_pr_number` (`pr_number`),
  KEY `requested_by` (`requested_by`),
  KEY `ix_purchase_requests_school_id` (`school_id`),
  KEY `ix_purchase_requests_status` (`status`),
  CONSTRAINT `purchase_requests_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `purchase_requests_ibfk_2` FOREIGN KEY (`requested_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: quotation_items
DROP TABLE IF EXISTS quotation_items;
CREATE TABLE `quotation_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `quotation_id` int NOT NULL,
  `line_number` int NOT NULL,
  `raw_description` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `matched_item_id` int DEFAULT NULL,
  `match_confidence` decimal(5,2) DEFAULT NULL,
  `unit` varchar(40) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `quantity` decimal(12,2) NOT NULL,
  `unit_price` decimal(12,2) NOT NULL,
  `gst_rate` decimal(5,2) NOT NULL,
  `gst_inclusive` tinyint(1) NOT NULL,
  `discount_amount` decimal(12,2) NOT NULL,
  `freight_charge` decimal(12,2) NOT NULL,
  `line_total` decimal(14,2) NOT NULL,
  `effective_base_unit_price_incl_gst` decimal(14,4) DEFAULT NULL,
  `field_confidences_json` text COLLATE utf8mb4_unicode_ci,
  `is_verified` tinyint(1) NOT NULL,
  `manually_corrected` tinyint(1) NOT NULL,
  `corrected_by` int DEFAULT NULL,
  `corrected_at` datetime DEFAULT NULL,
  `validation_flags_json` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `corrected_by` (`corrected_by`),
  KEY `ix_quotation_items_matched_item_id` (`matched_item_id`),
  KEY `ix_quotation_items_quotation_id` (`quotation_id`),
  CONSTRAINT `quotation_items_ibfk_1` FOREIGN KEY (`quotation_id`) REFERENCES `quotations` (`id`),
  CONSTRAINT `quotation_items_ibfk_2` FOREIGN KEY (`matched_item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `quotation_items_ibfk_3` FOREIGN KEY (`corrected_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=97 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: quotations
DROP TABLE IF EXISTS quotations;
CREATE TABLE `quotations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `quotation_number` varchar(60) COLLATE utf8mb4_unicode_ci NOT NULL,
  `purchase_request_id` int DEFAULT NULL,
  `supplier_id` int DEFAULT NULL,
  `supplier_name_extracted` varchar(200) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `file_path` varchar(500) COLLATE utf8mb4_unicode_ci NOT NULL,
  `original_filename` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `file_type` varchar(16) COLLATE utf8mb4_unicode_ci NOT NULL,
  `file_size_bytes` int NOT NULL,
  `is_scanned` tinyint(1) NOT NULL,
  `quotation_date` date DEFAULT NULL,
  `validity_date` date DEFAULT NULL,
  `delivery_terms` varchar(200) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `extraction_status` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `extraction_confidence` decimal(5,2) DEFAULT NULL,
  `raw_text` text COLLATE utf8mb4_unicode_ci,
  `extraction_notes` text COLLATE utf8mb4_unicode_ci,
  `verified_by` int DEFAULT NULL,
  `verified_at` datetime DEFAULT NULL,
  `has_flags` tinyint(1) NOT NULL,
  `flags_summary_json` text COLLATE utf8mb4_unicode_ci,
  `uploaded_by` int NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_quotations_quotation_number` (`quotation_number`),
  KEY `verified_by` (`verified_by`),
  KEY `uploaded_by` (`uploaded_by`),
  KEY `ix_quotations_supplier_id` (`supplier_id`),
  KEY `ix_quotations_purchase_request_id` (`purchase_request_id`),
  CONSTRAINT `quotations_ibfk_1` FOREIGN KEY (`purchase_request_id`) REFERENCES `purchase_requests` (`id`),
  CONSTRAINT `quotations_ibfk_2` FOREIGN KEY (`supplier_id`) REFERENCES `suppliers` (`id`),
  CONSTRAINT `quotations_ibfk_3` FOREIGN KEY (`verified_by`) REFERENCES `users` (`id`),
  CONSTRAINT `quotations_ibfk_4` FOREIGN KEY (`uploaded_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: reorder_recommendations
DROP TABLE IF EXISTS reorder_recommendations;
CREATE TABLE `reorder_recommendations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_id` int NOT NULL,
  `item_id` int NOT NULL,
  `recommended_supplier_id` int DEFAULT NULL,
  `current_stock` int NOT NULL,
  `on_order_qty` int NOT NULL,
  `safety_stock` int NOT NULL,
  `forecast_need_until_delivery` decimal(12,2) NOT NULL,
  `predicted_shortage_date` date DEFAULT NULL,
  `lead_time_days` int NOT NULL,
  `raw_shortfall_qty` decimal(12,2) NOT NULL,
  `suggested_qty` int NOT NULL,
  `final_qty` int DEFAULT NULL,
  `pack_size` int NOT NULL,
  `moq` int NOT NULL,
  `urgency` varchar(24) COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` enum('pending','accepted','edited','dismissed') COLLATE utf8mb4_unicode_ci NOT NULL,
  `explanation` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `dismissal_reason` text COLLATE utf8mb4_unicode_ci,
  `reviewed_by` int DEFAULT NULL,
  `reviewed_at` datetime DEFAULT NULL,
  `created_po_id` int DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `reviewed_by` (`reviewed_by`),
  KEY `created_po_id` (`created_po_id`),
  KEY `ix_reorder_recommendations_predicted_shortage_date` (`predicted_shortage_date`),
  KEY `ix_reorder_recommendations_item_id` (`item_id`),
  KEY `ix_reorder_recommendations_status` (`status`),
  KEY `ix_reorder_recommendations_school_id` (`school_id`),
  KEY `ix_reorder_recommendations_recommended_supplier_id` (`recommended_supplier_id`),
  CONSTRAINT `reorder_recommendations_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `reorder_recommendations_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `reorder_recommendations_ibfk_3` FOREIGN KEY (`recommended_supplier_id`) REFERENCES `suppliers` (`id`),
  CONSTRAINT `reorder_recommendations_ibfk_4` FOREIGN KEY (`reviewed_by`) REFERENCES `users` (`id`),
  CONSTRAINT `reorder_recommendations_ibfk_5` FOREIGN KEY (`created_po_id`) REFERENCES `purchase_orders` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=98 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: roles
DROP TABLE IF EXISTS roles;
CREATE TABLE `roles` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `display_name` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_roles_name` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: school_calendar
DROP TABLE IF EXISTS school_calendar;
CREATE TABLE `school_calendar` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_id` int DEFAULT NULL,
  `event_name` varchar(160) COLLATE utf8mb4_unicode_ci NOT NULL,
  `event_type` enum('term','exam','holiday','vacation') COLLATE utf8mb4_unicode_ci NOT NULL,
  `start_date` date NOT NULL,
  `end_date` date NOT NULL,
  `demand_factor` decimal(5,2) NOT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_school_calendar_start_date` (`start_date`),
  KEY `ix_school_calendar_end_date` (`end_date`),
  KEY `ix_school_calendar_event_type` (`event_type`),
  KEY `ix_school_calendar_school_id` (`school_id`),
  CONSTRAINT `school_calendar_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: school_item_settings
DROP TABLE IF EXISTS school_item_settings;
CREATE TABLE `school_item_settings` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_id` int NOT NULL,
  `item_id` int NOT NULL,
  `safety_stock` int NOT NULL,
  `minimum_level` int NOT NULL,
  `opening_balance` int NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_school_item_setting` (`school_id`,`item_id`),
  KEY `ix_school_item_settings_school_id` (`school_id`),
  KEY `ix_school_item_settings_item_id` (`item_id`),
  CONSTRAINT `school_item_settings_ibfk_1` FOREIGN KEY (`school_id`) REFERENCES `schools` (`id`),
  CONSTRAINT `school_item_settings_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=469 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: schools
DROP TABLE IF EXISTS schools;
CREATE TABLE `schools` (
  `id` int NOT NULL AUTO_INCREMENT,
  `school_code` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `address` text COLLATE utf8mb4_unicode_ci,
  `city` varchar(80) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_email` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_phone` varchar(32) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `student_count` int DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_schools_school_code` (`school_code`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: supplier_evaluations
DROP TABLE IF EXISTS supplier_evaluations;
CREATE TABLE `supplier_evaluations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `supplier_id` int NOT NULL,
  `period_start` date NOT NULL,
  `period_end` date NOT NULL,
  `total_completed_orders` int NOT NULL,
  `on_time_orders` int NOT NULL,
  `late_orders` int NOT NULL,
  `on_time_rate` decimal(6,2) DEFAULT NULL,
  `avg_delay_days` decimal(6,2) NOT NULL,
  `price_competitiveness_score` decimal(6,2) DEFAULT NULL,
  `overall_score` decimal(6,2) DEFAULT NULL,
  `is_provisional` tinyint(1) NOT NULL,
  `notes` text COLLATE utf8mb4_unicode_ci,
  `evaluated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_supplier_evaluations_supplier_id` (`supplier_id`),
  CONSTRAINT `supplier_evaluations_ibfk_1` FOREIGN KEY (`supplier_id`) REFERENCES `suppliers` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: supplier_items
DROP TABLE IF EXISTS supplier_items;
CREATE TABLE `supplier_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `supplier_id` int NOT NULL,
  `item_id` int NOT NULL,
  `lead_time_days` int NOT NULL,
  `supplier_pack_size` int DEFAULT NULL,
  `supplier_moq` int DEFAULT NULL,
  `base_price_excl_gst` decimal(12,2) NOT NULL,
  `gst_rate` decimal(5,2) NOT NULL,
  `is_preferred` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_supplier_item` (`supplier_id`,`item_id`),
  KEY `ix_supplier_items_item_id` (`item_id`),
  KEY `ix_supplier_items_supplier_id` (`supplier_id`),
  CONSTRAINT `supplier_items_ibfk_1` FOREIGN KEY (`supplier_id`) REFERENCES `suppliers` (`id`),
  CONSTRAINT `supplier_items_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=637 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: suppliers
DROP TABLE IF EXISTS suppliers;
CREATE TABLE `suppliers` (
  `id` int NOT NULL AUTO_INCREMENT,
  `supplier_code` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(180) COLLATE utf8mb4_unicode_ci NOT NULL,
  `gstin` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_person` varchar(120) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `email` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `phone` varchar(40) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `address` text COLLATE utf8mb4_unicode_ci,
  `payment_terms` varchar(120) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_suppliers_supplier_code` (`supplier_code`),
  UNIQUE KEY `ix_suppliers_gstin` (`gstin`),
  KEY `ix_suppliers_name` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: system_config
DROP TABLE IF EXISTS system_config;
CREATE TABLE `system_config` (
  `id` int NOT NULL AUTO_INCREMENT,
  `config_key` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `config_value` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `updated_by` int DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_system_config_config_key` (`config_key`),
  KEY `updated_by` (`updated_by`),
  CONSTRAINT `system_config_ibfk_1` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: usage_imports
DROP TABLE IF EXISTS usage_imports;
CREATE TABLE `usage_imports` (
  `id` int NOT NULL AUTO_INCREMENT,
  `batch_code` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `filename` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `file_hash` varchar(64) COLLATE utf8mb4_unicode_ci NOT NULL,
  `total_rows` int NOT NULL,
  `accepted_rows` int NOT NULL,
  `duplicate_rows` int NOT NULL,
  `rejected_rows` int NOT NULL,
  `status` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  `error_report_json` text COLLATE utf8mb4_unicode_ci,
  `uploaded_by` int NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_usage_imports_batch_code` (`batch_code`),
  KEY `uploaded_by` (`uploaded_by`),
  KEY `ix_usage_imports_created_at` (`created_at`),
  KEY `ix_usage_imports_file_hash` (`file_hash`),
  CONSTRAINT `usage_imports_ibfk_1` FOREIGN KEY (`uploaded_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: users
DROP TABLE IF EXISTS users;
CREATE TABLE `users` (
  `id` int NOT NULL AUTO_INCREMENT,
  `username` varchar(80) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `full_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `password_hash` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `role_id` int NOT NULL,
  `assigned_school_id` int DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL,
  `last_login_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_users_username` (`username`),
  UNIQUE KEY `ix_users_email` (`email`),
  KEY `role_id` (`role_id`),
  KEY `assigned_school_id` (`assigned_school_id`),
  CONSTRAINT `users_ibfk_1` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`),
  CONSTRAINT `users_ibfk_2` FOREIGN KEY (`assigned_school_id`) REFERENCES `schools` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;