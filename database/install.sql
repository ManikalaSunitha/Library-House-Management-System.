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



-- Select online_library in Workbench before running this migration.
CREATE TABLE IF NOT EXISTS book_copies (
    copy_id INT PRIMARY KEY AUTO_INCREMENT,
    title VARCHAR(150) NOT NULL,
    author VARCHAR(100) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS book_loans (
    loan_id INT PRIMARY KEY AUTO_INCREMENT,
    registration_id INT NOT NULL,
    copy_id INT NOT NULL,
    borrowed_on DATE NOT NULL,
    due_on DATE NOT NULL,
    renewed_on DATE,
    returned_on DATE,
    open_copy INT GENERATED ALWAYS AS
        (CASE WHEN returned_on IS NULL THEN copy_id END) STORED,
    UNIQUE KEY uq_open_copy (open_copy),
    INDEX ix_member_history (registration_id, loan_id),
    FOREIGN KEY (registration_id) REFERENCES members(registration_id),
    FOREIGN KEY (copy_id) REFERENCES book_copies(copy_id),
    CHECK (due_on >= borrowed_on),
    CHECK (returned_on IS NULL OR returned_on >= borrowed_on)
) ENGINE=InnoDB;

-- Keep existing loans on their original rate. Future loans use Rs 10 per late day.
SET @add_rate = IF(EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE()
    AND table_name='book_loans' AND column_name='daily_fine'), 'SELECT 1',
    'ALTER TABLE book_loans ADD COLUMN daily_fine INT UNSIGNED NOT NULL DEFAULT 1');
PREPARE library_rate_change FROM @add_rate;
EXECUTE library_rate_change;
DEALLOCATE PREPARE library_rate_change;
ALTER TABLE book_loans ALTER COLUMN daily_fine SET DEFAULT 10;
CREATE OR REPLACE VIEW v_library_loans AS
SELECT l.loan_id, l.registration_id, m.full_name, b.copy_id, b.title,
       l.borrowed_on, l.due_on, l.renewed_on, l.returned_on,
       l.daily_fine * GREATEST(0, DATEDIFF(COALESCE(l.returned_on, CURRENT_DATE), l.due_on)) AS fine_rupees
FROM book_loans l
JOIN book_copies b ON b.copy_id=l.copy_id
JOIN members m ON m.registration_id=l.registration_id;

-- The Python repository owns the transaction around each call.
DROP PROCEDURE IF EXISTS change_library_loan;
DELIMITER $$
CREATE PROCEDURE change_library_loan(
    IN p_action VARCHAR(12), IN p_member INT, IN p_email VARCHAR(100), IN p_item INT
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_member, v_copy, v_loan, v_count INT DEFAULT NULL;
    DECLARE v_due, v_renewed, v_returned DATE DEFAULT NULL;
    DECLARE v_today DATE DEFAULT (CURRENT_DATE);
    SELECT registration_id INTO v_member FROM members
        WHERE registration_id=p_member AND LOWER(email)=p_email FOR UPDATE;
    IF v_member IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='No membership matches those details.';
    END IF;
    IF p_action='borrow' THEN
        SELECT copy_id INTO v_copy FROM book_copies WHERE copy_id=p_item FOR UPDATE;
        IF v_copy IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Unknown copy ID. Check the catalogue.';
        END IF;
        SELECT COUNT(*) INTO v_count FROM book_loans
            WHERE registration_id=v_member AND returned_on IS NULL;
        IF v_count >= 3 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Three books are already on loan. Return one before borrowing another.';
        END IF;
        IF EXISTS(SELECT 1 FROM book_loans WHERE open_copy=v_copy) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='This copy is already on loan.';
        END IF;
        INSERT INTO book_loans(registration_id,copy_id,borrowed_on,due_on)
            VALUES(v_member,v_copy,v_today,DATE_ADD(v_today,INTERVAL 10 DAY));
        SET v_loan=LAST_INSERT_ID();
    ELSEIF p_action IN ('renew','return') THEN
        SELECT loan_id,due_on,renewed_on,returned_on INTO v_loan,v_due,v_renewed,v_returned
            FROM book_loans WHERE loan_id=p_item AND registration_id=v_member FOR UPDATE;
        IF v_loan IS NULL OR v_returned IS NOT NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='No open loan matches this student and loan ID.';
        END IF;
        IF p_action='return' THEN
            UPDATE book_loans SET returned_on=v_today WHERE loan_id=v_loan;
        ELSE
            IF v_renewed IS NOT NULL OR v_today>v_due THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Renew once, on or before the due date. Otherwise return this copy.';
            END IF;
            UPDATE book_loans SET renewed_on=v_today,due_on=DATE_ADD(v_due,INTERVAL 10 DAY)
                WHERE loan_id=v_loan;
        END IF;
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Unknown loan operation.';
    END IF;
    SELECT v_loan AS loan_id;
END$$
DELIMITER ;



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



CREATE TABLE IF NOT EXISTS sample_inventory (
 barcode CHAR(7) PRIMARY KEY, copy_id INT UNIQUE NOT NULL, FOREIGN KEY(copy_id) REFERENCES book_copies(copy_id)
) ENGINE=InnoDB;
DROP PROCEDURE IF EXISTS seed_library_examples;
DELIMITER $$
CREATE PROCEDURE seed_library_examples()
BEGIN
 DECLARE t,c INT DEFAULT 1;
 DECLARE tag CHAR(7);
 DECLARE title_text VARCHAR(150);
 DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
 START TRANSACTION;
 WHILE t<=10 DO
  SET title_text=ELT(t,'Python Practice Lab','Everyday SQL','Learning Networks','Data Structures Workbook',
   'Statistics for Students','The Database Design Studio','Web Development Basics','Machine Learning Notes',
   'Introduction to Algorithms','Data Visualisation Workshop');
  SET c=1;
  WHILE c<=5 DO
   SET tag=CONCAT('BK',LPAD(t,2,'0'),'-',LPAD(c,2,'0'));
   IF NOT EXISTS(SELECT 1 FROM sample_inventory WHERE barcode=tag) THEN
    INSERT INTO book_copies(title,author) VALUES(title_text,'Library Teaching Team');
    INSERT INTO sample_inventory VALUES(tag,LAST_INSERT_ID());
   END IF;
   SET c=c+1;
  END WHILE;
  SET t=t+1;
 END WHILE;
 COMMIT;
END$$
DELIMITER ;
CALL seed_library_examples();

