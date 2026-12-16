\getenv password FEED_DB_PASSWORD
CREATE ROLE nvip_feed LOGIN PASSWORD :'password';
GRANT USAGE ON SCHEMA nvip TO nvip_feed;
GRANT SELECT, INSERT, UPDATE, DELETE ON nvip.papers, nvip.harvest, nvip.retracted,
 nvip.paper_notices, nvip.feed_jobs, nvip.feed_vectors TO nvip_feed;
GRANT SELECT, INSERT ON nvip.paper_history TO nvip_feed;
GRANT EXECUTE ON FUNCTION nvip.record_page(text,bigint,jsonb,text,boolean), nvip.record_paper(jsonb) TO nvip_feed;
GRANT SELECT ON nvip.allowed_feed, nvip.live_vectors, nvip.paper_search TO nvip_feed;
