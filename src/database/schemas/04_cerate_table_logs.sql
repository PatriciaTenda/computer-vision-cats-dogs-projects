CREATE TABLE IF NOT EXISTS logs_table (
  logs_id SERIAL PRIMARY KEY,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  inference_time_ms INT NOT NULL,
  is_success BOOLEAN NOT NULL,
  class_id INT REFERENCES class(class_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  image_id INT NOT NULL REFERENCES image_table(image_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  confidence NUMERIC(5,4)
);
