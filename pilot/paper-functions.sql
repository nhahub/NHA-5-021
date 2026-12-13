BEGIN;
ALTER TABLE nvip.papers ADD COLUMN IF NOT EXISTS abstract text NOT NULL DEFAULT '';
ALTER TABLE nvip.papers ADD COLUMN IF NOT EXISTS authors jsonb NOT NULL DEFAULT '[]';
ALTER TABLE nvip.papers ADD COLUMN IF NOT EXISTS crossref_checked timestamptz;
CREATE TABLE IF NOT EXISTS nvip.retracted (doi text PRIMARY KEY, notice text NOT NULL);
CREATE TABLE IF NOT EXISTS nvip.paper_notices (
  doi text NOT NULL, notice text NOT NULL, notice_type text NOT NULL, source_updated text NOT NULL,
  PRIMARY KEY (doi, notice, notice_type)
);

-- The web role sees this view only. Retracted source IDs and their aliases never reach search.
CREATE OR REPLACE VIEW nvip.paper_search AS
WITH identities AS (
  SELECT p.*, coalesce(p.doi,p.source||':'||p.source_id) AS work_id FROM nvip.papers p
), visible AS (
  SELECT i.* FROM identities i WHERE NOT i.withdrawn
    AND NOT EXISTS (SELECT FROM nvip.retracted r WHERE r.doi=i.doi)
    AND NOT EXISTS (SELECT FROM nvip.paper_notices n WHERE n.doi=i.doi AND n.notice_type='retraction')
    AND NOT EXISTS (SELECT FROM nvip.papers r WHERE r.doi=i.doi AND r.withdrawn)
), preferred AS (
  SELECT DISTINCT ON (work_id) * FROM visible
  ORDER BY work_id,(abstract<>'') DESC,(source='crossref') DESC,source_updated DESC,source,source_id
), names AS (
  SELECT work_id, array_agg(source||':'||source_id ORDER BY source,source_id) AS aliases,
    string_agg(title,' ') AS alternate_titles
  FROM visible GROUP BY work_id
)
SELECT p.source,p.source_id,p.doi,p.title,p.url,p.published,p.rights,p.source_updated,p.abstract,p.authors,
  coalesce(cr.relation,p.relation) || jsonb_build_object('notices',coalesce((
    SELECT jsonb_agg(jsonb_build_object('doi',n.notice,'type',n.notice_type) ORDER BY n.notice,n.notice_type)
    FROM nvip.paper_notices n WHERE n.doi=p.doi
  ),'[]'::jsonb)) AS relation,names.aliases,names.alternate_titles,
  coalesce(cr.relation->>'venue',p.relation->>'venue','') AS venue
FROM preferred p JOIN names USING(work_id)
LEFT JOIN visible cr ON cr.source='crossref' AND cr.source_id=p.doi;

CREATE OR REPLACE FUNCTION nvip.record_paper(r jsonb) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  IF r->>'kind'='notice' THEN
    -- A global Crossref updates page covers many subjects. Keep only notices for our own sources.
    IF EXISTS (SELECT FROM nvip.papers WHERE doi=r->>'doi') THEN
      INSERT INTO nvip.paper_notices VALUES (r->>'doi',r->>'notice',r->>'notice_type',r->>'updated')
      ON CONFLICT(doi,notice,notice_type) DO UPDATE SET source_updated=excluded.source_updated
        WHERE excluded.source_updated>nvip.paper_notices.source_updated;
    END IF;
    RETURN;
  END IF;
  INSERT INTO nvip.paper_history VALUES (r->>'source',r->>'id',r->>'version',r)
    ON CONFLICT(source,source_id,version) DO NOTHING;
  INSERT INTO nvip.papers(source,source_id,version,doi,title,url,published,rights,source_updated,withdrawn,relation,abstract,authors)
  VALUES(r->>'source',r->>'id',r->>'version',r->>'doi',r->>'title',r->>'url',r->>'published',r->>'rights',
         r->>'updated',coalesce((r->>'withdrawn')::boolean,false),coalesce(r->'relation','{}'),coalesce(r->>'abstract',''),coalesce(r->'authors','[]'))
  ON CONFLICT(source,source_id) DO UPDATE SET version=excluded.version,doi=coalesce(excluded.doi,nvip.papers.doi),title=excluded.title,
    url=excluded.url,published=excluded.published,rights=excluded.rights,source_updated=excluded.source_updated,withdrawn=excluded.withdrawn,
    relation=excluded.relation,abstract=excluded.abstract,authors=excluded.authors WHERE excluded.source_updated>=nvip.papers.source_updated;
END $$;
CREATE OR REPLACE FUNCTION nvip.record_page(src text,rev bigint,records jsonb,token text,restart boolean) RETURNS boolean
LANGUAGE plpgsql AS $$
DECLARE r jsonb;
BEGIN
  PERFORM 1 FROM nvip.harvest WHERE source=src AND revision=rev FOR UPDATE;
  IF NOT FOUND THEN RETURN false; END IF;
  IF NOT restart THEN
    FOR r IN SELECT * FROM jsonb_array_elements(records) LOOP
      PERFORM nvip.record_paper(r);
    END LOOP;
  END IF;
  UPDATE nvip.harvest SET cursor=token,revision=revision+1,last_error=NULL,retry_after=NULL,
    last_success=CASE WHEN token IS NULL AND NOT restart THEN now() ELSE last_success END,
    day=CASE WHEN token IS NULL AND NOT restart THEN day+1 ELSE day END WHERE source=src;
  RETURN true;
END $$;
REVOKE ALL ON FUNCTION nvip.record_page(text,bigint,jsonb,text,boolean), nvip.record_paper(jsonb) FROM PUBLIC;
COMMIT;
