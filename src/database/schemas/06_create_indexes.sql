-- Indexes pour optimiser les requêtes
-- Feedback
CREATE INDEX IF NOT EXISTS idx_feedback_status           ON feedback_table(feedback_status);
CREATE INDEX IF NOT EXISTS idx_feedback_logs_id          ON feedback_table(logs_id);  

-- Logs
CREATE INDEX IF NOT EXISTS idx_logs_created_at           ON logs_table(created_at);
CREATE INDEX IF NOT EXISTS idx_logs_image_id             ON logs_table(image_id);
CREATE INDEX IF NOT EXISTS idx_logs_class_id             ON logs_table(class_id);

-- Images
CREATE INDEX IF NOT EXISTS idx_image_uploaded_at         ON image_table(uploaded_at);
