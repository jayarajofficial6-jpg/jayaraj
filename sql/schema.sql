-- Vehicle Parking Management System - MySQL Schema (XAMPP / MariaDB / MySQL 8+)

CREATE DATABASE IF NOT EXISTS `vehicle_parking_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `vehicle_parking_db`;

-- 1. Users table
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `full_name` VARCHAR(120) NOT NULL,
  `email` VARCHAR(150) NOT NULL,
  `phone` VARCHAR(20) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `role` ENUM('user', 'attendant', 'admin') NOT NULL DEFAULT 'user',
  `assigned_zone_id` INT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `ix_users_role` (`role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Revoked JWT tokens (logout support)
CREATE TABLE IF NOT EXISTS `token_blocklist` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `jti` VARCHAR(64) NOT NULL,
  `token_type` VARCHAR(20) NOT NULL DEFAULT 'access',
  `user_id` INT NULL,
  `revoked_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `expires_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_token_blocklist_jti` (`jti`),
  KEY `ix_token_blocklist_user_id` (`user_id`),
  CONSTRAINT `fk_token_blocklist_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Vehicles table
CREATE TABLE IF NOT EXISTS `vehicles` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `vehicle_number` VARCHAR(20) NOT NULL,
  `vehicle_type` ENUM('two_wheeler', 'four_wheeler', 'suv', 'ev', 'heavy') NOT NULL,
  `brand` VARCHAR(80) NULL,
  `model` VARCHAR(80) NULL,
  `color` VARCHAR(40) NULL,
  `notes` VARCHAR(255) NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_vehicles_number` (`vehicle_number`),
  KEY `ix_vehicles_user_id` (`user_id`),
  CONSTRAINT `fk_vehicles_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Parking zones table
CREATE TABLE IF NOT EXISTS `parking_zones` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `code` VARCHAR(30) NOT NULL,
  `name` VARCHAR(120) NOT NULL,
  `location` VARCHAR(200) NOT NULL DEFAULT '',
  `capacity` INT NOT NULL DEFAULT 10,
  `status` VARCHAR(20) NOT NULL DEFAULT 'Active',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_parking_zones_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Parking slots table
CREATE TABLE IF NOT EXISTS `parking_slots` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `slot_code` VARCHAR(20) NOT NULL,
  `floor` VARCHAR(30) NOT NULL DEFAULT 'Ground',
  `zone` VARCHAR(60) NOT NULL DEFAULT 'A',
  `zone_id` INT NULL,
  `vehicle_type` ENUM('two_wheeler', 'four_wheeler', 'suv', 'ev', 'heavy') NOT NULL,
  `hourly_rate` DECIMAL(10, 2) NOT NULL DEFAULT 20.00,
  `status` ENUM('available', 'occupied', 'reserved', 'maintenance') NOT NULL DEFAULT 'available',
  `maintenance_note` VARCHAR(255) NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_parking_slots_code` (`slot_code`),
  KEY `ix_parking_slots_zone_id` (`zone_id`),
  KEY `ix_parking_slots_vehicle_type` (`vehicle_type`),
  KEY `ix_parking_slots_status` (`status`),
  CONSTRAINT `fk_parking_slots_zone`
    FOREIGN KEY (`zone_id`) REFERENCES `parking_zones` (`id`)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Tariffs table
CREATE TABLE IF NOT EXISTS `tariffs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `vehicle_type` ENUM('two_wheeler', 'four_wheeler', 'suv', 'ev', 'heavy') NOT NULL,
  `base_charge` DECIMAL(10, 2) NOT NULL DEFAULT 20.00,
  `hourly_rate` DECIMAL(10, 2) NOT NULL DEFAULT 20.00,
  `grace_period_minutes` INT NOT NULL DEFAULT 10,
  `version` VARCHAR(30) NOT NULL DEFAULT 'v1.0',
  `status` VARCHAR(20) NOT NULL DEFAULT 'Active',
  `effective_from` VARCHAR(20) NOT NULL DEFAULT '2026-10-01',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tariffs_vehicle_type` (`vehicle_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Bookings table
CREATE TABLE IF NOT EXISTS `bookings` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `booking_code` VARCHAR(32) NOT NULL,
  `user_id` INT NOT NULL,
  `vehicle_id` INT NOT NULL,
  `slot_id` INT NOT NULL,
  `start_time` DATETIME NOT NULL,
  `end_time` DATETIME NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'cancelled', 'completed') NOT NULL DEFAULT 'pending',
  `estimated_amount` DECIMAL(10, 2) NOT NULL,
  `notes` VARCHAR(255) NULL,
  `admin_remarks` VARCHAR(255) NULL,
  `approved_by` INT NULL,
  `approved_at` DATETIME NULL,
  `cancelled_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_bookings_code` (`booking_code`),
  KEY `ix_bookings_user_id` (`user_id`),
  KEY `ix_bookings_vehicle_id` (`vehicle_id`),
  KEY `ix_bookings_slot_id` (`slot_id`),
  KEY `ix_bookings_status` (`status`),
  KEY `ix_bookings_time_range` (`start_time`, `end_time`),
  CONSTRAINT `chk_booking_time_range` CHECK (`end_time` > `start_time`),
  CONSTRAINT `fk_bookings_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_bookings_vehicle`
    FOREIGN KEY (`vehicle_id`) REFERENCES `vehicles` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_bookings_slot`
    FOREIGN KEY (`slot_id`) REFERENCES `parking_slots` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_bookings_approver`
    FOREIGN KEY (`approved_by`) REFERENCES `users` (`id`)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Gate parking sessions table
CREATE TABLE IF NOT EXISTS `parking_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `session_code` VARCHAR(32) NOT NULL,
  `vehicle_id` INT NOT NULL,
  `slot_id` INT NOT NULL,
  `booking_id` INT NULL,
  `entry_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `exit_time` DATETIME NULL,
  `calculated_fee` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `status` ENUM('Active', 'Closed', 'Cancelled') NOT NULL DEFAULT 'Active',
  `entry_attendant_id` INT NULL,
  `exit_attendant_id` INT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_parking_sessions_code` (`session_code`),
  KEY `ix_parking_sessions_vehicle_id` (`vehicle_id`),
  KEY `ix_parking_sessions_slot_id` (`slot_id`),
  KEY `ix_parking_sessions_status` (`status`),
  CONSTRAINT `fk_parking_sessions_vehicle`
    FOREIGN KEY (`vehicle_id`) REFERENCES `vehicles` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_parking_sessions_slot`
    FOREIGN KEY (`slot_id`) REFERENCES `parking_slots` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_parking_sessions_booking`
    FOREIGN KEY (`booking_id`) REFERENCES `bookings` (`id`)
    ON DELETE SET NULL,
  CONSTRAINT `fk_parking_sessions_entry_attendant`
    FOREIGN KEY (`entry_attendant_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL,
  CONSTRAINT `fk_parking_sessions_exit_attendant`
    FOREIGN KEY (`exit_attendant_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Payments table
CREATE TABLE IF NOT EXISTS `payments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `transaction_id` VARCHAR(40) NOT NULL,
  `receipt_no` VARCHAR(40) NULL,
  `booking_id` INT NULL,
  `session_id` INT NULL,
  `user_id` INT NOT NULL,
  `amount` DECIMAL(10, 2) NOT NULL,
  `discount` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `additional_charges` DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  `payment_method` ENUM('card', 'upi', 'cash', 'netbanking', 'wallet') NOT NULL,
  `reference_no` VARCHAR(60) NULL,
  `payment_status` ENUM('pending', 'paid', 'failed', 'refunded') NOT NULL DEFAULT 'pending',
  `applied_rate_snapshot` TEXT NULL,
  `paid_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_payments_transaction_id` (`transaction_id`),
  UNIQUE KEY `uq_payments_receipt_no` (`receipt_no`),
  UNIQUE KEY `uq_payments_booking_id` (`booking_id`),
  UNIQUE KEY `uq_payments_session_id` (`session_id`),
  KEY `ix_payments_user_id` (`user_id`),
  KEY `ix_payments_status` (`payment_status`),
  CONSTRAINT `fk_payments_booking`
    FOREIGN KEY (`booking_id`) REFERENCES `bookings` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_payments_session`
    FOREIGN KEY (`session_id`) REFERENCES `parking_sessions` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_payments_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Audit logs table
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `event_code` VARCHAR(32) NOT NULL,
  `actor_id` INT NULL,
  `actor_name` VARCHAR(120) NOT NULL DEFAULT 'System',
  `actor_role` VARCHAR(40) NOT NULL DEFAULT 'System',
  `action` VARCHAR(80) NOT NULL,
  `target_id` VARCHAR(120) NOT NULL DEFAULT '',
  `reason` VARCHAR(255) NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_audit_logs_event_code` (`event_code`),
  KEY `ix_audit_logs_action` (`action`),
  CONSTRAINT `fk_audit_logs_actor`
    FOREIGN KEY (`actor_id`) REFERENCES `users` (`id`)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
