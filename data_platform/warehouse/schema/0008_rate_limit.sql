-- request counters for the limits that protect login, upload and the assistant: kept in the database so a restart or a second API process does not reset them
CREATE TABLE app.rate_hit (
  bucket text NOT NULL, ip text NOT NULL, window_start bigint NOT NULL, n int NOT NULL DEFAULT 0,
  PRIMARY KEY (bucket, ip, window_start)
);
