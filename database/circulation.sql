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

