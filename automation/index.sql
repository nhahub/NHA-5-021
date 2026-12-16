BEGIN;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS nvip.feed_jobs (
  job text NOT NULL, started timestamptz NOT NULL DEFAULT now(), finished timestamptz,
  result jsonb
);
CREATE TABLE IF NOT EXISTS nvip.feed_vectors (
  model text NOT NULL, work text NOT NULL, fingerprint text NOT NULL, idx integer NOT NULL,
  passage text NOT NULL, embedding vector(384) NOT NULL,
  PRIMARY KEY(model,work,idx)
);
ALTER TABLE nvip.feed_vectors ADD COLUMN IF NOT EXISTS citation_id text;
CREATE INDEX IF NOT EXISTS feed_citation ON nvip.feed_vectors(model,citation_id);
-- Enforce removal in every query, including immediately after a withdrawal or model rollback.
CREATE OR REPLACE VIEW nvip.allowed_feed AS
SELECT coalesce(p.doi,p.source||':'||p.source_id) AS work,p.title,p.url,p.authors,p.rights,
 p.abstract, p.published, md5(jsonb_build_array(p.title,p.abstract,p.rights,p.authors,p.source_updated)::text) AS fingerprint
FROM nvip.paper_search p
WHERE p.source='arxiv' AND p.abstract<>'' AND jsonb_array_length(p.authors)>0
 AND p.rights ~* '^https?://creativecommons[.]org/(licenses/by/4[.]0|publicdomain/zero/1[.]0)/?$'
 AND jsonb_array_length(p.relation->'notices')=0
 AND (p.doi IS NULL OR EXISTS(
    SELECT 1 FROM nvip.papers other WHERE other.doi=p.doi AND other.crossref_checked IS NOT NULL));
CREATE OR REPLACE VIEW nvip.live_vectors AS
  SELECT v.*, a.title,a.url,a.authors,a.rights FROM nvip.feed_vectors v
  INNER JOIN nvip.allowed_feed a USING(work,fingerprint);
COMMIT;
