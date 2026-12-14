-- Run in MySQL Workbench. Compatible with the original members table.
CREATE DATABASE IF NOT EXISTS online_library;
USE online_library;
CREATE TABLE IF NOT EXISTS members (
    registration_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    address VARCHAR(255) NOT NULL,
    contact_number VARCHAR(15) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    membership_duration INT NOT NULL CHECK (membership_duration IN (6,12)),
    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

