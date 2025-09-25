CREATE TABLE IF NOT EXISTS feedback_table (
  feedback_id SERIAL PRIMARY KEY,
  logs_id INT NOT NULL REFERENCES logs_table(logs_id) ON DELETE CASCADE,
  feedback_status feedback_status NOT NULL DEFAULT 'no_alert',
  feedback_origin VARCHAR(8) NOT NULL DEFAULT 'auto' 
    CHECK (feedback_origin IN ('auto','user')),
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);
