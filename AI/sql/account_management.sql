-- Additive stored procedures for self-service profile and password updates.
-- Apply after workspace_accounts.sql on NASA_DB. Do not auto-execute without DBA review.
IF DB_NAME() <> N'NASA_DB' THROW 51000, 'Expected NASA_DB.', 1;
GO
CREATE OR ALTER PROCEDURE auth.BeginWebReauth @token char(64)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @now datetime2 = SYSUTCDATETIME(), @uid varchar(36);
    SELECT @uid = user_id FROM auth.ActiveSession(@token);
    IF @uid IS NULL THROW 51013, 'Sign in required.', 1;

    -- Share the existing password-attempt budget across login, devices and workers.
    UPDATE c
    SET attempts = CASE WHEN c.window_start > DATEADD(minute, -10, @now) THEN c.attempts + 1 ELSE 1 END,
        window_start = CASE WHEN c.window_start > DATEADD(minute, -10, @now) THEN c.window_start ELSE @now END
    OUTPUT inserted.salt, u.password_hash
    FROM auth.PasswordCredentials c
    JOIN auth.Users u ON u.user_id = c.user_id
    WHERE c.user_id = @uid AND u.is_active = 1
      AND (c.attempts < 10 OR c.window_start IS NULL OR c.window_start <= DATEADD(minute, -10, @now));
END;
GO
CREATE OR ALTER PROCEDURE auth.UpdateWebProfile
    @token char(64), @name nvarchar(200)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    UPDATE u
    SET full_name = @name, updated_at = SYSUTCDATETIME()
    FROM auth.Users u JOIN auth.ActiveSession(@token) s ON s.user_id = u.user_id;
    IF @@ROWCOUNT <> 1 THROW 51013, 'Sign in required.', 1;
    SELECT * FROM auth.ActiveSession(@token);
END;
GO
CREATE OR ALTER PROCEDURE auth.UpdateWebPassword
    @token char(64), @old_verifier char(64), @new_salt binary(16), @new_verifier char(64), @new_token char(64)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @uid varchar(36);
    SELECT @uid = user_id FROM auth.ActiveSession(@token);
    IF @uid IS NULL THROW 51013, 'Sign in required.', 1;
    UPDATE auth.Users
    SET password_hash = @new_verifier, updated_at = SYSUTCDATETIME()
    WHERE user_id = @uid AND password_hash = @old_verifier AND is_active = 1
      AND EXISTS (SELECT 1 FROM auth.ActiveSession(@token) WHERE user_id = @uid);
    IF @@ROWCOUNT <> 1 THROW 51015, 'Current password verification failed.', 1;
    UPDATE auth.PasswordCredentials
    SET salt = @new_salt, attempts = 0, window_start = NULL
    WHERE user_id = @uid;
    UPDATE auth.UserSessions
    SET revoked_at = SYSUTCDATETIME()
    WHERE user_id = @uid AND revoked_at IS NULL;
    INSERT auth.UserSessions(session_id, user_id, token_hash, created_at, expires_at)
    VALUES(CONVERT(varchar(36), NEWID()), @uid, @new_token, SYSUTCDATETIME(), DATEADD(hour, 12, SYSUTCDATETIME()));
    SELECT * FROM auth.ActiveSession(@new_token);
END;
GO
GRANT EXECUTE ON OBJECT::auth.BeginWebReauth TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.UpdateWebProfile TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.UpdateWebPassword TO [ai-in-space];
GO
