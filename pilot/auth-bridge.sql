-- Install after enabling Neon Auth on the staging project. The web service only sees a timestamp.
CREATE OR REPLACE FUNCTION nvip.password_changed(subject text) RETURNS timestamptz
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT max(a."updatedAt") FROM neon_auth.account a WHERE a."userId"::text=subject AND a."providerId"='credential'
$$;
REVOKE ALL ON FUNCTION nvip.password_changed(text) FROM PUBLIC;
