@echo off
mysql -u root -p"Test@123" voter_records -e "DELETE FROM voters_record;"
mysql -u root -p"Test@123" voter_records -e "ALTER TABLE voters_record AUTO_INCREMENT = 1;"
mysql -u root -p"Test@123" voter_records < voter_record_system/insert_data.sql
mysql -u root -p"Test@123" voter_records -e "SELECT COUNT(*) as total_records FROM voters_record;"
mysql -u root -p"Test@123" voter_records -e "SELECT * FROM voters_record LIMIT 5;"
pause 