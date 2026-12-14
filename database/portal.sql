-- Select online_library in Workbench before running.
CREATE TABLE IF NOT EXISTS portal_accounts (
    registration_id INT PRIMARY KEY,
    salt BINARY(16) NOT NULL,
    password_hash BINARY(32) NOT NULL,
    first_login BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (registration_id) REFERENCES members(registration_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS portal_sessions (
    token_hash BINARY(32) PRIMARY KEY,
    role ENUM('student','librarian') NOT NULL,
    registration_id INT NULL,
    expires_at DATETIME NOT NULL,
    INDEX (expires_at),
    FOREIGN KEY (registration_id) REFERENCES members(registration_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS portal_events (
 event_key VARCHAR(100) PRIMARY KEY, sent_at DATETIME NOT NULL
) ENGINE=InnoDB;
