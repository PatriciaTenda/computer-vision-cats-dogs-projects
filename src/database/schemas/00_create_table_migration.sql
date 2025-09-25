-- journal des migrations (si absent)
CREATE TABLE IF NOT EXISTS schema_migrations (
  migration_id SERIAL PRIMARY KEY,
  migration_file TEXT UNIQUE NOT NULL,
  applied_at TIMESTAMP NOT NULL DEFAULT NOW()
);