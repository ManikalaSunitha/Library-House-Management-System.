-- Run ONLY in online_library_test after installing both schema scripts.
DROP PROCEDURE IF EXISTS verify_circulation;
DELIMITER $$
CREATE PROCEDURE verify_circulation()
BEGIN
    DECLARE m, b, n, first_loan, rejected, result INT DEFAULT 0;
    DECLARE mail VARCHAR(100);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF DATABASE() <> 'online_library_test' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Use online_library_test';
    END IF;
    START TRANSACTION;
    SET mail=CONCAT(UUID(),'@example.org');
    INSERT INTO members(full_name,address,contact_number,email,membership_duration)
        VALUES('Demo Reader','Study Lane','0123456789',mail,6);
    SET m=LAST_INSERT_ID();
    WHILE n<4 DO
        INSERT INTO book_copies(title,author) VALUES(CONCAT('Test book ',n+1),'Demo Author');
        SET b=LAST_INSERT_ID();
        IF n<3 THEN
            CALL change_library_loan('borrow',m,mail,b);
            IF n=0 THEN
                SELECT loan_id INTO first_loan FROM book_loans WHERE open_copy=b;
            END IF;
        END IF;
        SET n=n+1;
    END WHILE;
    BEGIN
        DECLARE CONTINUE HANDLER FOR SQLSTATE '45000' SET rejected=1;
        CALL change_library_loan('borrow',m,mail,b);
    END;
    IF rejected<>1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Fourth book allowed'; END IF;
    SELECT COUNT(*) INTO result FROM v_library_loans WHERE registration_id=m AND due_on=DATE_ADD(CURRENT_DATE,INTERVAL 10 DAY);
    IF result<>3 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Incorrect initial due date or open count'; END IF;
    UPDATE book_loans SET borrowed_on=CURRENT_DATE-INTERVAL 10 DAY,due_on=CURRENT_DATE WHERE loan_id=first_loan;
    SELECT fine_rupees INTO result FROM v_library_loans WHERE loan_id=first_loan;
    IF result<>0 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Fee on due date'; END IF;
    CALL change_library_loan('renew',m,mail,first_loan);
    SELECT COUNT(*) INTO result FROM book_loans WHERE loan_id=first_loan AND renewed_on=CURRENT_DATE AND due_on=CURRENT_DATE+INTERVAL 10 DAY;
    IF result<>1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Renewal due date incorrect'; END IF;
    SET rejected=0;
    BEGIN
        DECLARE CONTINUE HANDLER FOR SQLSTATE '45000' SET rejected=1;
        CALL change_library_loan('renew',m,mail,first_loan);
    END;
    IF rejected<>1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Duplicate renewal allowed'; END IF;
    UPDATE book_loans SET borrowed_on=CURRENT_DATE-INTERVAL 21 DAY,renewed_on=CURRENT_DATE-INTERVAL 11 DAY,due_on=CURRENT_DATE-INTERVAL 1 DAY WHERE loan_id=first_loan;
    SELECT fine_rupees INTO result FROM v_library_loans WHERE loan_id=first_loan;
    IF result<>10 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='First late day must cost ten rupees'; END IF;
    UPDATE book_loans SET borrowed_on=CURRENT_DATE-INTERVAL 12 DAY,due_on=CURRENT_DATE-INTERVAL 2 DAY
        WHERE registration_id=m AND loan_id<>first_loan ORDER BY loan_id LIMIT 1;
    SELECT SUM(fine_rupees) INTO result FROM v_library_loans WHERE registration_id=m;
    IF result<>30 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Per-book fines did not add independently'; END IF;
    SET rejected=0;
    BEGIN
        DECLARE CONTINUE HANDLER FOR SQLSTATE '45000' SET rejected=1;
        CALL change_library_loan('return',m,'other@example.org',first_loan);
    END;
    IF rejected<>1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Incorrect email accepted'; END IF;
    CALL change_library_loan('return',m,mail,first_loan);
    CALL change_library_loan('borrow',m,mail,b);
    SELECT COUNT(*) INTO result FROM book_loans WHERE registration_id=m AND returned_on IS NULL;
    IF result<>3 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Return did not free a slot'; END IF;
    UPDATE book_loans SET borrowed_on=CURRENT_DATE-INTERVAL 30 DAY,due_on=CURRENT_DATE-INTERVAL 10 DAY,returned_on=CURRENT_DATE-INTERVAL 7 DAY WHERE loan_id=first_loan;
    SELECT fine_rupees INTO result FROM v_library_loans WHERE loan_id=first_loan;
    IF result<>30 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Fee continued after return'; END IF;
    ROLLBACK;
END$$
DELIMITER ;
CALL verify_circulation();

