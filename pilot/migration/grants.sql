-- Run as the staging owner after installing the pilot schema, functions and Neon Auth bridge.
BEGIN;
DO $roles$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='nvip_web') THEN CREATE ROLE nvip_web NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='nvip_harvest') THEN CREATE ROLE nvip_harvest NOLOGIN; END IF;
  IF EXISTS (SELECT FROM pg_roles WHERE rolname IN ('nvip_web','nvip_harvest')
     AND (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)) THEN
    RAISE EXCEPTION 'Pilot group role has unexpected privileges';
  END IF;
END $roles$;
GRANT USAGE ON SCHEMA nvip TO nvip_web, nvip_harvest;
GRANT SELECT ON nvip.people,nvip.workspaces,nvip.members,nvip.messages,nvip.invites,
  nvip.catalog,nvip.candidates,nvip.signals,nvip.mission_summary,nvip.paper_search TO nvip_web;
GRANT SELECT (source,day,last_success,last_error) ON nvip.harvest TO nvip_web;
GRANT INSERT (user_id,auth_subject,email_key,display_name,role), UPDATE (display_name,preferences) ON nvip.people TO nvip_web;
GRANT INSERT ON nvip.workspaces,nvip.members,nvip.messages,nvip.invites TO nvip_web;
GRANT UPDATE (body) ON nvip.messages TO nvip_web;
GRANT UPDATE (used_at) ON nvip.invites TO nvip_web;
GRANT USAGE ON SEQUENCE nvip.messages_message_id_seq TO nvip_web;
GRANT EXECUTE ON FUNCTION nvip.password_changed(text) TO nvip_web;

-- The harvesting functions run with the caller's privileges. They never access private accounts.
GRANT SELECT, INSERT, UPDATE ON nvip.harvest, nvip.papers, nvip.retracted, nvip.paper_notices TO nvip_harvest;
GRANT SELECT, INSERT ON nvip.paper_history TO nvip_harvest;
GRANT EXECUTE ON FUNCTION nvip.record_paper(jsonb),nvip.record_page(text,bigint,jsonb,text,boolean) TO nvip_harvest;
COMMIT;
