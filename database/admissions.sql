CREATE TABLE IF NOT EXISTS admission_roster (
 student_id VARCHAR(40) PRIMARY KEY, student_name VARCHAR(100) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS member_admissions (
 registration_id INT PRIMARY KEY, student_id VARCHAR(40) NOT NULL UNIQUE,
 FOREIGN KEY (registration_id) REFERENCES members(registration_id),
 FOREIGN KEY (student_id) REFERENCES admission_roster(student_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS registration_requests (
 request_code CHAR(24) PRIMARY KEY, student_id VARCHAR(40) NOT NULL,
 full_name VARCHAR(100) NOT NULL,address VARCHAR(255) NOT NULL, contact_number VARCHAR(15) NOT NULL,
 email VARCHAR(100) NOT NULL,membership_duration INT NOT NULL CHECK(membership_duration IN(6,12)),
 salt BINARY(16) NOT NULL,password_hash BINARY(32) NOT NULL,registration_id INT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(registration_id) REFERENCES members(registration_id)
) ENGINE=InnoDB;

