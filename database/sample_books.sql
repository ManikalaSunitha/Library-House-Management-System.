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

