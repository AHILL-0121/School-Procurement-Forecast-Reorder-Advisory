-- Dedicated MySQL Read-Only User Setup for the Natural Language Procurement Assistant
-- Run as MySQL root/admin after creating the schema and tables.

CREATE USER IF NOT EXISTS 'procurement_app'@'%' IDENTIFIED BY 'CHANGE_ME_STRONG_APP_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
  ON school_procurement.* TO 'procurement_app'@'%';

-- Strictly SELECT-only user for Natural Language Assistant (SRS FR-141, NFR-004)
CREATE USER IF NOT EXISTS 'procurement_ro'@'%' IDENTIFIED BY 'CHANGE_ME_STRONG_RO_PASSWORD';
GRANT SELECT ON school_procurement.* TO 'procurement_ro'@'%';

-- Explicitly do NOT grant access to users.password_hash via application views if preferred:
-- CREATE OR REPLACE VIEW school_procurement.vw_public_users AS
--   SELECT id, username, full_name, role_id, assigned_school_id, is_active FROM school_procurement.users;

FLUSH PRIVILEGES;
