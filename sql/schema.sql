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
  `role` ENUM('user', 'admin') NOT NULL DEFAULT 'user',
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
  `vehicle_type` ENUM('two_wheeler', 'four_wheeler', 'ev', 'heavy') NOT NULL,
  `brand` VARCHAR(80) NULL,
  `model` VARCHAR(80) NULL,
  `color` VARCHAR(40) NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_vehicles_number` (`vehicle_number`),
  KEY `ix_vehicles_user_id` (`user_id`),
  CONSTRAINT `fk_vehicles_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Parking slots table
CREATE TABLE IF NOT EXISTS `parking_slots` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `slot_code` VARCHAR(20) NOT NULL,
  `floor` VARCHAR(30) NOT NULL DEFAULT 'Ground',
  `zone` VARCHAR(30) NOT NULL DEFAULT 'A',
  `vehicle_type` ENUM('two_wheeler', 'four_wheeler', 'ev', 'heavy') NOT NULL,
  `hourly_rate` DECIMAL(10, 2) NOT NULL DEFAULT 20.00,
  `status` ENUM('available', 'occupied', 'maintenance') NOT NULL DEFAULT 'available',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_parking_slots_code` (`slot_code`),
  KEY `ix_parking_slots_vehicle_type` (`vehicle_type`),
  KEY `ix_parking_slots_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Bookings table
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

-- 6. Payments table
CREATE TABLE IF NOT EXISTS `payments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `transaction_id` VARCHAR(40) NOT NULL,
  `booking_id` INT NOT NULL,
  `user_id` INT NOT NULL,
  `amount` DECIMAL(10, 2) NOT NULL,
  `payment_method` ENUM('card', 'upi', 'cash', 'netbanking', 'wallet') NOT NULL,
  `payment_status` ENUM('pending', 'paid', 'failed', 'refunded') NOT NULL DEFAULT 'pending',
  `paid_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_payments_transaction_id` (`transaction_id`),
  UNIQUE KEY `uq_payments_booking_id` (`booking_id`),
  KEY `ix_payments_user_id` (`user_id`),
  KEY `ix_payments_status` (`payment_status`),
  CONSTRAINT `fk_payments_booking`
    FOREIGN KEY (`booking_id`) REFERENCES `bookings` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_payments_user`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
