BEGIN;
CREATE TABLE IF NOT EXISTS nvip.candidates (
 mission text NOT NULL CHECK(mission IN ('Kepler','TESS')), candidate_id text NOT NULL, star_id text,
 payload jsonb NOT NULL, PRIMARY KEY(mission,candidate_id)
);
CREATE TABLE IF NOT EXISTS nvip.signals (
 signal_id text PRIMARY KEY, mission text NOT NULL CHECK(mission IN ('Kepler','TESS')), star_id text,
 candidate_id text, payload jsonb NOT NULL, FOREIGN KEY(mission,candidate_id) REFERENCES nvip.candidates(mission,candidate_id)
);
CREATE INDEX IF NOT EXISTS candidate_star ON nvip.candidates(mission,star_id);
CREATE INDEX IF NOT EXISTS signal_parent ON nvip.signals(mission,candidate_id);
CREATE OR REPLACE VIEW nvip.mission_summary AS
 WITH c AS (SELECT mission,count(*) AS candidates,count(DISTINCT star_id) host_stars,
 count(NULLIF(payload->>'period_days','')) measured_periods,avg(NULLIF(payload->>'period_days','')::numeric) mean_period_days
 FROM nvip.candidates GROUP BY mission), s AS (SELECT mission,count(*) signals,count(candidate_id) linked_signals,
 avg(NULLIF(payload->>'baseline_days','')::numeric) mean_signal_baseline_days FROM nvip.signals GROUP BY mission)
 SELECT c.*,coalesce(s.signals,0) signals,s.mean_signal_baseline_days,coalesce(s.linked_signals,0) linked_signals,
 coalesce(s.signals-s.linked_signals,0) unlinked_signals FROM c LEFT JOIN s USING(mission);
COMMIT;
