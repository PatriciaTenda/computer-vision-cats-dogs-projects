CREATE TABLE IF NOT EXISTS image_table(
    image_id SERIAL PRIMARY KEY,
    image_path TEXT NOT NULL,
    uploaded_at  TIMESTAMP NOT NULL DEFAULT NOW()
);