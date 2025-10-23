USE voter_records;

DESCRIBE users;

INSERT INTO users (
    username,
    password_hash,
    email,
    full_name,
    role,
    is_active
) 
VALUES (
    'admin',
    'pbkdf2:sha256:600000$ggvipEICjx8CNofR$8d1e01c9c4ee72942e96b9ad277607d29ce30c7014f4f307ad741d6b51978fc9',
    'admin@roxascity.gov.ph',
    'System Administrator',
    'admin',
    1
); 