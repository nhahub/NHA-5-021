-- Migration-owner-only tables retain all original scientific columns and foreign-key relationships.
BEGIN;
ALTER TABLE nvip.people ADD COLUMN IF NOT EXISTS legacy_updated_at timestamptz;
ALTER TABLE nvip.people ADD COLUMN IF NOT EXISTS legacy_last_login_at timestamptz;
CREATE SCHEMA IF NOT EXISTS nvip_archive;
REVOKE ALL ON SCHEMA nvip_archive FROM PUBLIC;
CREATE TABLE IF NOT EXISTS nvip_archive.source_records (
  source_table text NOT NULL, source_id text NOT NULL, payload jsonb NOT NULL,
  PRIMARY KEY (source_table, source_id)
);
CREATE TABLE IF NOT EXISTS nvip_archive.source_links (
  source_table text NOT NULL, source_id text NOT NULL, source_column text NOT NULL,
  target_table text NOT NULL, target_id text NOT NULL,
  PRIMARY KEY (source_table, source_id, source_column),
  FOREIGN KEY (source_table, source_id) REFERENCES nvip_archive.source_records,
  FOREIGN KEY (target_table, target_id) REFERENCES nvip_archive.source_records
);
COMMIT;
