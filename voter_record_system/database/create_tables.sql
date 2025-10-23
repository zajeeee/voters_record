-- Create the database if it doesn't exist
CREATE DATABASE IF NOT EXISTS voter_records;
USE voter_records;

-- Create users table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role ENUM('admin', 'user') NOT NULL DEFAULT 'user',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Create voters_record table
CREATE TABLE IF NOT EXISTS voters_record (
    id INT AUTO_INCREMENT PRIMARY KEY,
    voters_name VARCHAR(100) NOT NULL,
    precinct_no VARCHAR(20) NOT NULL,
    barangay VARCHAR(50) NOT NULL,
    sitio VARCHAR(50),
    rice_beneficiary_1 BOOLEAN DEFAULT FALSE,
    rice_beneficiary_head_2 BOOLEAN DEFAULT FALSE,
    barangay_leader_3 BOOLEAN DEFAULT FALSE,
    level_1 BOOLEAN DEFAULT FALSE,
    level_2 BOOLEAN DEFAULT FALSE,
    level_3 BOOLEAN DEFAULT FALSE,
    remarks TEXT,
    rbh_name VARCHAR(100),
    bl_name VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_by INT,
    updated_by INT,
    FOREIGN KEY (created_by) REFERENCES users(id),
    FOREIGN KEY (updated_by) REFERENCES users(id)
);

-- Create voters_record_history table for tracking changes
CREATE TABLE IF NOT EXISTS voters_record_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id INT NOT NULL,
    voters_name VARCHAR(100) NOT NULL,
    precinct_no VARCHAR(20) NOT NULL,
    barangay VARCHAR(50) NOT NULL,
    sitio VARCHAR(50),
    rice_beneficiary_1 BOOLEAN DEFAULT FALSE,
    rice_beneficiary_head_2 BOOLEAN DEFAULT FALSE,
    barangay_leader_3 BOOLEAN DEFAULT FALSE,
    level_1 BOOLEAN DEFAULT FALSE,
    level_2 BOOLEAN DEFAULT FALSE,
    level_3 BOOLEAN DEFAULT FALSE,
    remarks TEXT,
    rbh_name VARCHAR(100),
    bl_name VARCHAR(100),
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    changed_by INT,
    action_type ENUM('INSERT', 'UPDATE', 'DELETE') NOT NULL,
    FOREIGN KEY (record_id) REFERENCES voters_record(id),
    FOREIGN KEY (changed_by) REFERENCES users(id)
);

-- Create triggers to track changes
DELIMITER //

-- Trigger for INSERT operations
CREATE TRIGGER after_voters_record_insert
AFTER INSERT ON voters_record
FOR EACH ROW
BEGIN
    INSERT INTO voters_record_history (
        record_id, voters_name, precinct_no, barangay, sitio,
        rice_beneficiary_1, rice_beneficiary_head_2, barangay_leader_3,
        level_1, level_2, level_3, remarks, rbh_name, bl_name,
        changed_by, action_type
    )
    VALUES (
        NEW.id, NEW.voters_name, NEW.precinct_no, NEW.barangay, NEW.sitio,
        NEW.rice_beneficiary_1, NEW.rice_beneficiary_head_2, NEW.barangay_leader_3,
        NEW.level_1, NEW.level_2, NEW.level_3, NEW.remarks, NEW.rbh_name, NEW.bl_name,
        NEW.created_by, 'INSERT'
    );
END//

-- Trigger for UPDATE operations
CREATE TRIGGER after_voters_record_update
AFTER UPDATE ON voters_record
FOR EACH ROW
BEGIN
    INSERT INTO voters_record_history (
        record_id, voters_name, precinct_no, barangay, sitio,
        rice_beneficiary_1, rice_beneficiary_head_2, barangay_leader_3,
        level_1, level_2, level_3, remarks, rbh_name, bl_name,
        changed_by, action_type
    )
    VALUES (
        NEW.id, NEW.voters_name, NEW.precinct_no, NEW.barangay, NEW.sitio,
        NEW.rice_beneficiary_1, NEW.rice_beneficiary_head_2, NEW.barangay_leader_3,
        NEW.level_1, NEW.level_2, NEW.level_3, NEW.remarks, NEW.rbh_name, NEW.bl_name,
        NEW.updated_by, 'UPDATE'
    );
END//

-- Trigger for DELETE operations
CREATE TRIGGER before_voters_record_delete
BEFORE DELETE ON voters_record
FOR EACH ROW
BEGIN
    INSERT INTO voters_record_history (
        record_id, voters_name, precinct_no, barangay, sitio,
        rice_beneficiary_1, rice_beneficiary_head_2, barangay_leader_3,
        level_1, level_2, level_3, remarks, rbh_name, bl_name,
        changed_by, action_type
    )
    VALUES (
        OLD.id, OLD.voters_name, OLD.precinct_no, OLD.barangay, OLD.sitio,
        OLD.rice_beneficiary_1, OLD.rice_beneficiary_head_2, OLD.barangay_leader_3,
        OLD.level_1, OLD.level_2, OLD.level_3, OLD.remarks, OLD.rbh_name, OLD.bl_name,
        OLD.updated_by, 'DELETE'
    );
END//

DELIMITER ;