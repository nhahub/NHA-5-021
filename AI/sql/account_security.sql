-- Apply after workspace_accounts.sql and account_management.sql, in one DBA transaction.
IF DB_NAME() <> N'NASA_DB' THROW 51000, 'Expected NASA_DB.', 1;
IF OBJECT_ID('auth.AccountSecurity','U') IS NULL
    CREATE TABLE auth.AccountSecurity (
        user_id varchar(36) PRIMARY KEY REFERENCES auth.Users(user_id) ON DELETE CASCADE,
        pending bit NOT NULL DEFAULT 0,
        verified_at datetime2 NULL,
        factor varbinary(512) NULL,
        last_step bigint NOT NULL DEFAULT -1,
        backup_hash char(64) NULL
    );
-- Only store reservation times. One shared budget across restarts and workers.
IF OBJECT_ID('auth.MailDispatch','U') IS NULL
    CREATE TABLE auth.MailDispatch (issued datetime2 NOT NULL);
IF OBJECT_ID('auth.MailChallenges','U') IS NULL
    CREATE TABLE auth.MailChallenges (
        user_id varchar(36) REFERENCES auth.Users(user_id) ON DELETE CASCADE,
        purpose varchar(8) CHECK (purpose IN ('verify','reset')),
        token_hash char(64) NOT NULL UNIQUE,
        issued datetime2 NOT NULL,
        attempts int NOT NULL DEFAULT 0,
        verifier char(64) NOT NULL,
        PRIMARY KEY(user_id,purpose)
    );
GO
-- Block old or misconfigured clients from opening a password-only session for a
-- pending or enrolled user, even if the web app feature setting is removed.
CREATE OR ALTER PROCEDURE auth.OpenWebSession @id varchar(36), @verifier char(64), @token char(64),
    @factor_checked bit=0
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    UPDATE auth.Users SET last_login_at=SYSUTCDATETIME()
        WHERE user_id=@id AND password_hash=@verifier AND is_active=1;
    IF @@ROWCOUNT<>1 THROW 51013,'Session unavailable.',1;
    IF EXISTS (SELECT 1 FROM auth.AccountSecurity WHERE user_id=@id
               AND (pending=1 OR (factor IS NOT NULL AND ISNULL(@factor_checked,0)=0)))
        THROW 51013,'Additional verification required.',1;
    UPDATE auth.PasswordCredentials SET attempts=0,window_start=NULL WHERE user_id=@id;
    INSERT auth.UserSessions(session_id,user_id,token_hash,created_at,expires_at)
        VALUES(CONVERT(varchar(36),NEWID()),@id,@token,SYSUTCDATETIME(),DATEADD(hour,12,SYSUTCDATETIME()));
    SELECT * FROM auth.ActiveSession(@token);
END;
GO
CREATE OR ALTER PROCEDURE auth.SecurityState @email varchar(255), @pending bit=0
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @id varchar(36);
    SELECT @id=user_id FROM auth.Users WITH(UPDLOCK,HOLDLOCK) WHERE email=@email AND is_active=1;
    IF @id IS NOT NULL AND @pending=1
        INSERT auth.AccountSecurity(user_id,pending) VALUES(@id,1);
    SELECT s.pending,s.verified_at,s.factor,s.last_step,s.backup_hash
    FROM auth.AccountSecurity s WHERE s.user_id=@id;
END;
GO
CREATE OR ALTER PROCEDURE auth.SecurityFactor
    @session char(64), @verifier char(64), @factor varbinary(512), @step bigint, @backup char(64)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @id varchar(36);
    SELECT @id=u.user_id FROM auth.Users u WITH(UPDLOCK,HOLDLOCK)
    JOIN auth.ActiveSession(@session) a ON a.user_id=u.user_id WHERE u.password_hash=@verifier;
    IF @id IS NULL THROW 51013,'Session required.',1;
    IF NOT EXISTS (SELECT 1 FROM auth.AccountSecurity WHERE user_id=@id)
        INSERT auth.AccountSecurity(user_id) VALUES(@id);
    UPDATE auth.AccountSecurity SET factor=@factor,last_step=@step,backup_hash=@backup
    WHERE user_id=@id AND ((factor IS NULL AND @factor IS NOT NULL) OR (factor IS NOT NULL AND @factor IS NULL));
    IF @@ROWCOUNT<>1 THROW 51013,'Reload account settings.',1;
    UPDATE auth.UserSessions SET revoked_at=SYSUTCDATETIME()
    WHERE user_id=@id AND token_hash<>@session AND revoked_at IS NULL;
    DELETE FROM auth.MailChallenges WHERE user_id=@id AND purpose='reset';
END;
GO
CREATE OR ALTER PROCEDURE auth.UseFactor @email varchar(255), @step bigint, @backup char(64)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE s SET last_step=CASE WHEN @backup IS NULL THEN @step ELSE last_step END,
        backup_hash=CASE WHEN @backup IS NULL THEN backup_hash ELSE NULL END
    FROM auth.AccountSecurity s JOIN auth.Users u ON u.user_id=s.user_id
    WHERE u.email=@email AND s.factor IS NOT NULL AND
        ((@backup IS NULL AND s.last_step<@step) OR (@backup IS NOT NULL AND s.backup_hash=@backup));
    SELECT @@ROWCOUNT AS accepted;
END;
GO
CREATE OR ALTER PROCEDURE auth.RecoverFactor @email varchar(255)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @id varchar(36);
    SELECT @id=user_id FROM auth.Users WHERE email=@email AND is_active=1;
    UPDATE auth.AccountSecurity SET factor=NULL,last_step=-1
    WHERE user_id=@id AND backup_hash IS NULL AND factor IS NOT NULL;
    IF @@ROWCOUNT<>1 THROW 51013,'Recovery failed.',1;
    UPDATE auth.UserSessions SET revoked_at=SYSUTCDATETIME() WHERE user_id=@id AND revoked_at IS NULL;
    DELETE FROM auth.MailChallenges WHERE user_id=@id;
END;
GO
CREATE OR ALTER PROCEDURE auth.IssueChallenge @email varchar(255), @purpose varchar(8), @digest char(64)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @id varchar(36), @now datetime2=SYSUTCDATETIME(), @verifier char(64);
    SELECT @id=user_id,@verifier=password_hash FROM auth.Users WITH(UPDLOCK,HOLDLOCK)
    WHERE email=@email AND is_active=1;
    IF @id IS NULL OR EXISTS (SELECT 1 FROM auth.MailChallenges
            WHERE user_id=@id AND purpose=@purpose AND issued>DATEADD(minute,-2,@now))
    BEGIN
        SELECT 0 AS issued;
        RETURN;
    END;
    -- app_cursor holds the transaction through issuance. Reserve before replacing
    -- any still-valid code. Failed SMTP attempts also consume a reservation.
    IF @@TRANCOUNT=0 THROW 51020, 'Mail issuance requires a transaction.', 1;
    DELETE FROM auth.MailDispatch WITH(TABLOCKX) WHERE issued<=DATEADD(hour,-24,@now);
    IF (SELECT COUNT(*) FROM auth.MailDispatch)>=280
    BEGIN
        SELECT 0 AS issued;
        RETURN;
    END;
    INSERT auth.MailDispatch(issued) VALUES(@now);
    DELETE FROM auth.MailChallenges WHERE user_id=@id AND purpose=@purpose;
    INSERT auth.MailChallenges(user_id,purpose,token_hash,issued,verifier) VALUES(@id,@purpose,@digest,@now,@verifier);
    SELECT 1 AS issued, email AS recipient FROM auth.Users WHERE user_id=@id;
END;
GO
CREATE OR ALTER PROCEDURE auth.UseChallenge @purpose varchar(8), @digest char(64),
    @email varchar(255)=NULL, @salt binary(16)=NULL, @new char(64)=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @id varchar(36), @now datetime2=SYSUTCDATETIME(), @verifier char(64);
    IF @purpose='verify'
        UPDATE c SET attempts=attempts+1 FROM auth.MailChallenges c JOIN auth.Users u ON u.user_id=c.user_id
        WHERE c.purpose='verify' AND u.email=@email AND attempts<6;
    DECLARE @consumed TABLE(user_id varchar(36),verifier char(64));
    DELETE FROM auth.MailChallenges
    OUTPUT deleted.user_id,deleted.verifier INTO @consumed
    WHERE purpose=@purpose AND token_hash=@digest AND issued>DATEADD(minute,-15,@now) AND attempts<=5;
    SELECT @id=user_id,@verifier=verifier FROM @consumed;
    IF @id IS NULL OR NOT EXISTS (SELECT 1 FROM auth.Users WITH(UPDLOCK,HOLDLOCK)
        WHERE user_id=@id AND is_active=1 AND password_hash=@verifier AND (@purpose='reset' OR email=@email))
    BEGIN
        SELECT 0 AS accepted;
        RETURN;
    END;
    IF @purpose='verify'
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM auth.AccountSecurity WHERE user_id=@id)
            INSERT auth.AccountSecurity(user_id) VALUES(@id);
        UPDATE auth.AccountSecurity SET verified_at=@now,pending=0 WHERE user_id=@id;
    END
    ELSE
    BEGIN
        UPDATE auth.Users SET password_hash=@new,updated_at=@now WHERE user_id=@id;
        UPDATE auth.PasswordCredentials SET salt=@salt,attempts=0,window_start=NULL WHERE user_id=@id;
        IF @@ROWCOUNT<>1 THROW 51013,'Unavailable account.',1;
        UPDATE auth.UserSessions SET revoked_at=@now WHERE user_id=@id AND revoked_at IS NULL;
        DELETE FROM auth.MailChallenges WHERE user_id=@id;
    END;
    SELECT 1 AS accepted;
END;
GO
GRANT EXECUTE ON OBJECT::auth.RecoverFactor TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.SecurityState TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.SecurityFactor TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.UseFactor TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.IssueChallenge TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.UseChallenge TO [ai-in-space];
