-- Review/backup your database before running this manually.
-- The Flask application runs equivalent additive migrations automatically.
USE uas_app;

ALTER TABLE users MODIFY password_hash VARCHAR(255) NOT NULL;
ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(120) NULL;
ALTER TABLE users ADD UNIQUE INDEX uq_users_email (email);
ALTER TABLE personal_data ADD COLUMN IF NOT EXISTS user_id INT NULL;
