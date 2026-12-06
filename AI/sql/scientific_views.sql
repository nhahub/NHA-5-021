-- Run the GO-separated batches on one connection inside a transaction.
IF DB_NAME() <> N'NASA_DB' THROW 51000, 'Expected NASA_DB.', 1;
IF SCHEMA_ID('science') IS NULL EXEC('CREATE SCHEMA science AUTHORIZATION dbo');
GO
CREATE OR ALTER VIEW science.Candidates AS
SELECT 'Kepler' AS mission, k.kepoi_name AS candidate_id, k.kepid AS star_id,
       'KIC' AS star_catalog, k.koi_disposition AS disposition,
       k.koi_period AS period_days, k.koi_duration AS duration_hr, k.koi_depth AS depth_ppm,
       k.kepler_name AS planet_name, k.koi_prad AS planet_radius
FROM dbo.Kepler k
UNION ALL
SELECT 'TESS', t.toidisplay, t.tid, 'TIC', t.tfopwg_disp, t.pl_orbper,
       t.pl_trandurh, t.pl_trandep, NULL, t.pl_rade
FROM dbo.Tess t;
GO
CREATE OR ALTER VIEW science.LightCurveSignals AS
SELECT s.signal_id, s.signal_name, s.mission, s.star_id,
       CASE WHEN s.mission='Kepler' THEN k.kepoi_name WHEN s.mission='TESS' THEN t.toidisplay END AS candidate_id,
       s.label, s.period_days, s.duration_days, s.n_points_clean, s.baseline_days, s.masked_frac,
       s.skip_flag, s.skip_reason, p.epoch_lk, p.shift_hours, p.depth_before, p.depth_after, p.error_flag
FROM dbo.Light_Curve_Signals s
LEFT JOIN dbo.Kepler k ON s.mission='Kepler' AND s.kepoi_name=k.kepoi_name
LEFT JOIN dbo.Tess t ON s.mission='TESS' AND s.toi=t.toi
LEFT JOIN dbo.Light_Curve_Processing p ON p.signal_id=s.signal_id;
GO
CREATE OR ALTER VIEW science.MissionSummary AS
SELECT c.mission, c.candidates, c.host_stars, c.measured_periods, c.mean_period_days,
       COALESCE(s.signals,0) AS signals, s.mean_signal_baseline_days,
       COALESCE(s.linked_signals,0) AS linked_signals, COALESCE(s.signals-s.linked_signals,0) AS unlinked_signals
FROM (SELECT mission, COUNT(*) AS candidates, COUNT(DISTINCT star_id) AS host_stars,
             COUNT(period_days) AS measured_periods, AVG(period_days) AS mean_period_days
      FROM science.Candidates GROUP BY mission) c
LEFT JOIN (SELECT mission, COUNT(*) AS signals, COUNT(candidate_id) AS linked_signals,
                  AVG(baseline_days) AS mean_signal_baseline_days
           FROM science.LightCurveSignals GROUP BY mission) s ON s.mission=c.mission;
GO
GRANT SELECT ON OBJECT::science.Candidates TO [ai-in-space];
GRANT SELECT ON OBJECT::science.LightCurveSignals TO [ai-in-space];
GRANT SELECT ON OBJECT::science.MissionSummary TO [ai-in-space];
