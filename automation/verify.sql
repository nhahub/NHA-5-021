-- Run with the feed role in psql. Read only, no credentials or paper text in output.
\set ON_ERROR_STOP on
BEGIN READ ONLY;
WITH expected(source) AS (
  VALUES ('arxiv-astronomy'), ('arxiv-imagery'), ('ntrs'), ('crossref-updates')
)
SELECT e.source, h.day AS next_utc_day, h.last_success, h.revision,
       CASE WHEN h.last_error IS NOT NULL THEN 'deferred'
            WHEN h.day IS NULL THEN 'missing'
            WHEN h.cursor IS NOT NULL OR h.day < (now() AT TIME ZONE 'UTC')::date THEN 'catching up'
            WHEN h.last_success IS NULL THEN 'unverified'
            ELSE 'current' END AS status
FROM expected e LEFT JOIN nvip.harvest h USING(source) ORDER BY e.source;
SELECT source, count(*) AS source_records, count(*) FILTER (WHERE withdrawn) AS withdrawn
FROM nvip.papers GROUP BY source ORDER BY source;
SELECT (SELECT count(*) FROM nvip.paper_search) AS searchable,
       (SELECT count(*) FROM nvip.allowed_feed) AS eligible,
       count(DISTINCT work) AS indexed, count(*) AS passages,
       count(*) - count(DISTINCT citation_id) AS duplicate_or_null_citations
FROM nvip.live_vectors WHERE model=:'model';
SELECT job, started, finished, result->>'status' AS outcome, result->>'indexed' AS indexed_this_run
FROM nvip.feed_jobs ORDER BY started DESC LIMIT 8;
SELECT count(*) AS duplicate_search_identities FROM
  (SELECT coalesce(doi,source||':'||source_id)
   FROM nvip.paper_search GROUP BY 1 HAVING count(*) > 1) duplicates;
COMMIT;
