-- Create trigger for INSERT operations
DELIMITER //
CREATE TRIGGER voters_record_insert_trigger 
AFTER INSERT ON voters_record
FOR EACH ROW 
BEGIN
    INSERT INTO voters_record_history (
        record_id,
        voters_name,
        barangay,
        action_type,
        changes,
        user_id,
        modified_at
    ) VALUES (
        NEW.NO,
        NEW.VOTERS_NAME,
        NEW.BARANGAY,
        'INSERT',
        JSON_OBJECT(
            'VOTERS_NAME', NEW.VOTERS_NAME,
            'BIRTHDATE', NEW.BIRTHDATE,
            'PRECINCT_NO', NEW.PRECINCT_NO,
            'BARANGAY', NEW.BARANGAY,
            'SITIO', NEW.SITIO
        ),
        @user_id,
        NOW()
    );
END//

-- Create trigger for UPDATE operations
CREATE TRIGGER voters_record_update_trigger 
AFTER UPDATE ON voters_record
FOR EACH ROW 
BEGIN
    INSERT INTO voters_record_history (
        record_id,
        voters_name,
        barangay,
        action_type,
        changes,
        user_id,
        modified_at
    ) VALUES (
        NEW.NO,
        NEW.VOTERS_NAME,
        NEW.BARANGAY,
        'UPDATE',
        JSON_OBJECT(
            'VOTERS_NAME', CASE WHEN NEW.VOTERS_NAME != OLD.VOTERS_NAME THEN CONCAT(OLD.VOTERS_NAME, ' -> ', NEW.VOTERS_NAME) END,
            'BIRTHDATE', CASE WHEN NEW.BIRTHDATE != OLD.BIRTHDATE THEN CONCAT(OLD.BIRTHDATE, ' -> ', NEW.BIRTHDATE) END,
            'PRECINCT_NO', CASE WHEN NEW.PRECINCT_NO != OLD.PRECINCT_NO THEN CONCAT(OLD.PRECINCT_NO, ' -> ', NEW.PRECINCT_NO) END,
            'BARANGAY', CASE WHEN NEW.BARANGAY != OLD.BARANGAY THEN CONCAT(OLD.BARANGAY, ' -> ', NEW.BARANGAY) END,
            'SITIO', CASE WHEN NEW.SITIO != OLD.SITIO THEN CONCAT(OLD.SITIO, ' -> ', NEW.SITIO) END
        ),
        @user_id,
        NOW()
    );
END//

-- Create trigger for DELETE operations
CREATE TRIGGER voters_record_delete_trigger 
BEFORE DELETE ON voters_record
FOR EACH ROW 
BEGIN
    INSERT INTO voters_record_history (
        record_id,
        voters_name,
        barangay,
        action_type,
        changes,
        user_id,
        modified_at
    ) VALUES (
        OLD.NO,
        OLD.VOTERS_NAME,
        OLD.BARANGAY,
        'DELETE',
        JSON_OBJECT(
            'VOTERS_NAME', OLD.VOTERS_NAME,
            'BIRTHDATE', OLD.BIRTHDATE,
            'PRECINCT_NO', OLD.PRECINCT_NO,
            'BARANGAY', OLD.BARANGAY,
            'SITIO', OLD.SITIO
        ),
        @user_id,
        NOW()
    );
END//
DELIMITER ;





CREATE TABLE IF NOT EXISTS voters_record_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id INT,
    voters_name VARCHAR(255),
    barangay VARCHAR(255),
    action_type ENUM('INSERT', 'UPDATE', 'DELETE'),
    changes JSON,
    user_id INT,
    modified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);