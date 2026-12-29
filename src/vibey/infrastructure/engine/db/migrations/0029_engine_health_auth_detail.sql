-- What an engine's last failed login check said, so a job that cannot be placed can give the
-- real reason. NULL once a check passes. Additive: an older worker ignores the column.
ALTER TABLE engine_health ADD COLUMN auth_detail text;
