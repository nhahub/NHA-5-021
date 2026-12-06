-- Apply after research_communication.sql on a single connection in one transaction.
IF DB_NAME() <> N'NASA_DB' THROW 51000, 'Expected NASA_DB.', 1;
IF COL_LENGTH('auth.Users','full_name') < 400
    ALTER TABLE auth.Users ALTER COLUMN full_name nvarchar(200) NOT NULL;
IF COL_LENGTH('auth.UserPreferences','color_palette') < 50
    ALTER TABLE auth.UserPreferences ALTER COLUMN color_palette varchar(50) NOT NULL;
IF OBJECT_ID('auth.PasswordCredentials','U') IS NULL
    CREATE TABLE auth.PasswordCredentials (
        user_id varchar(36) PRIMARY KEY REFERENCES auth.Users(user_id) ON DELETE CASCADE,
        salt binary(16) NOT NULL, attempts int NOT NULL DEFAULT 0, window_start datetime2 NULL
    );
IF OBJECT_ID('research.WorkspaceOwners','U') IS NULL
    CREATE TABLE research.WorkspaceOwners (
        workspace_id uniqueidentifier NOT NULL, user_id varchar(36) NOT NULL,
        PRIMARY KEY(workspace_id,user_id), FOREIGN KEY(workspace_id,user_id)
            REFERENCES research.WorkspaceMembers(workspace_id,user_id) ON DELETE CASCADE
    );
IF OBJECT_ID('research.WorkspaceInvites','U') IS NULL
    CREATE TABLE research.WorkspaceInvites (
        code_hash char(64) PRIMARY KEY, workspace_id uniqueidentifier NOT NULL
            REFERENCES research.Workspaces(workspace_id) ON DELETE CASCADE,
        expires_at datetime2 NOT NULL, used_at datetime2 NULL
    );
GO
CREATE OR ALTER FUNCTION auth.ActiveSession(@token char(64))
RETURNS TABLE AS RETURN (
    SELECT u.user_id,u.full_name,u.email,u.role FROM auth.UserSessions s
    JOIN auth.Users u ON u.user_id=s.user_id
    WHERE s.token_hash=@token AND s.revoked_at IS NULL AND s.expires_at>SYSUTCDATETIME() AND u.is_active=1
);
GO
CREATE OR ALTER PROCEDURE auth.RegisterWebUser
    @email varchar(255), @name nvarchar(200), @role varchar(30), @salt binary(16), @verifier char(64)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @role NOT IN ('researcher','explorer') THROW 51012,'Invalid role.',1;
    DECLARE @id varchar(36)=CONVERT(varchar(36),NEWID());
    INSERT auth.Users(user_id,full_name,email,password_hash,role,is_active,created_at,updated_at)
        VALUES(@id,@name,@email,@verifier,@role,1,SYSUTCDATETIME(),SYSUTCDATETIME());
    INSERT auth.PasswordCredentials(user_id,salt) VALUES(@id,@salt);
    SELECT user_id,full_name,email,role FROM auth.Users WHERE user_id=@id;
END;
GO
CREATE OR ALTER PROCEDURE auth.BeginWebLogin @email varchar(255)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @now datetime2=SYSUTCDATETIME();
    UPDATE c SET attempts=CASE WHEN c.window_start>DATEADD(minute,-10,@now) THEN c.attempts+1 ELSE 1 END,
        window_start=CASE WHEN c.window_start>DATEADD(minute,-10,@now) THEN c.window_start ELSE @now END
    OUTPUT inserted.user_id,inserted.salt,u.password_hash
    FROM auth.PasswordCredentials c JOIN auth.Users u ON c.user_id=u.user_id
    WHERE u.email=@email AND u.is_active=1 AND
        (c.attempts<10 OR c.window_start IS NULL OR c.window_start<=DATEADD(minute,-10,@now));
END;
GO
CREATE OR ALTER PROCEDURE auth.OpenWebSession @id varchar(36), @verifier char(64), @token char(64)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    UPDATE auth.Users SET last_login_at=SYSUTCDATETIME()
        WHERE user_id=@id AND password_hash=@verifier AND is_active=1;
    IF @@ROWCOUNT<>1 THROW 51013,'Session unavailable.',1;
    UPDATE auth.PasswordCredentials SET attempts=0,window_start=NULL WHERE user_id=@id;
    INSERT auth.UserSessions(session_id,user_id,token_hash,created_at,expires_at)
        VALUES(CONVERT(varchar(36),NEWID()),@id,@token,SYSUTCDATETIME(),DATEADD(hour,12,SYSUTCDATETIME()));
    SELECT * FROM auth.ActiveSession(@token);
END;
GO
CREATE OR ALTER PROCEDURE auth.WebSession @token char(64)
AS SELECT * FROM auth.ActiveSession(@token);
GO
CREATE OR ALTER PROCEDURE auth.CloseWebSession @token char(64)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE auth.UserSessions SET revoked_at=SYSUTCDATETIME()
        WHERE token_hash=@token AND revoked_at IS NULL AND expires_at>SYSUTCDATETIME();
    SELECT @@ROWCOUNT AS revoked;
END;
GO
CREATE OR ALTER PROCEDURE auth.WebPreferences
    @uid varchar(36), @write bit=0, @mute bit=NULL, @volume int=NULL, @contrast bit=NULL,
    @motion bit=NULL, @palette varchar(50)=NULL, @scale float=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @write=1
    BEGIN
        UPDATE auth.UserPreferences WITH (UPDLOCK,HOLDLOCK)
        SET audio_muted=COALESCE(@mute,audio_muted), audio_volume=COALESCE(@volume,audio_volume),
            high_contrast=COALESCE(@contrast,high_contrast), reduced_motion=COALESCE(@motion,reduced_motion),
            color_palette=COALESCE(@palette,color_palette), text_scale=COALESCE(@scale,text_scale), updated_at=SYSUTCDATETIME()
        WHERE user_id=@uid;
        IF @@ROWCOUNT=0
            INSERT auth.UserPreferences(user_id,audio_muted,audio_volume,high_contrast,reduced_motion,color_palette,text_scale,updated_at)
            VALUES(@uid,COALESCE(@mute,0),COALESCE(@volume,70),COALESCE(@contrast,0),COALESCE(@motion,0),COALESCE(@palette,'default'),COALESCE(@scale,1),SYSUTCDATETIME());
    END;
    SELECT audio_muted,audio_volume,high_contrast,reduced_motion,color_palette,text_scale,updated_at
    FROM auth.UserPreferences WHERE user_id=@uid;
END;
GO
CREATE OR ALTER PROCEDURE research.ManageRooms
    @token char(64), @action varchar(10), @room uniqueidentifier=NULL, @title nvarchar(160)=NULL, @code char(64)=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @uid varchar(36), @role varchar(30);
    SELECT @uid=user_id,@role=role FROM auth.ActiveSession(@token);
    IF @uid IS NULL THROW 51013,'Sign in required.',1;
    IF @role <> 'researcher' THROW 51001,'Researcher access required.',1;
    IF @action='create'
    BEGIN
        IF NULLIF(TRIM(@title),'') IS NULL THROW 51012,'Title required.',1;
        SET @room=NEWID();
        INSERT research.Workspaces(workspace_id,title) VALUES(@room,@title);
        INSERT research.WorkspaceMembers(workspace_id,user_id) VALUES(@room,@uid);
        INSERT research.WorkspaceOwners(workspace_id,user_id) VALUES(@room,@uid);
    END
    ELSE IF @action='invite'
    BEGIN
        IF @code IS NULL OR NOT EXISTS(SELECT 1 FROM research.WorkspaceOwners WHERE workspace_id=@room AND user_id=@uid)
            THROW 51001,'Owner access required.',1;
        INSERT research.WorkspaceInvites(code_hash,workspace_id,expires_at) VALUES(@code,@room,DATEADD(day,1,SYSUTCDATETIME()));
    END
    ELSE IF @action='join'
    BEGIN
        DECLARE @claimed TABLE(id uniqueidentifier);
        UPDATE research.WorkspaceInvites SET used_at=SYSUTCDATETIME() OUTPUT inserted.workspace_id INTO @claimed
            WHERE code_hash=@code AND used_at IS NULL AND expires_at>SYSUTCDATETIME();
        IF @@ROWCOUNT<>1 THROW 51014,'Invitation invalid or expired.',1;
        SELECT @room=id FROM @claimed;
        IF NOT EXISTS(SELECT 1 FROM research.WorkspaceMembers WITH (UPDLOCK,HOLDLOCK) WHERE workspace_id=@room AND user_id=@uid)
            INSERT research.WorkspaceMembers(workspace_id,user_id) VALUES(@room,@uid);
    END
    ELSE IF @action<>'list' THROW 51012,'Unknown action.',1;
    SELECT w.workspace_id,w.title, CAST(CASE WHEN o.user_id IS NULL THEN 0 ELSE 1 END AS bit) AS is_owner FROM research.Workspaces w
        JOIN research.WorkspaceMembers m ON m.workspace_id=w.workspace_id AND m.user_id=@uid
        LEFT JOIN research.WorkspaceOwners o ON o.workspace_id=w.workspace_id AND o.user_id=m.user_id
        WHERE @action='list' OR w.workspace_id=@room ORDER BY w.title,w.workspace_id;
END;
GO
GRANT EXECUTE ON OBJECT::auth.RegisterWebUser TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.BeginWebLogin TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.OpenWebSession TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.WebSession TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.CloseWebSession TO [ai-in-space];
GRANT EXECUTE ON OBJECT::research.ManageRooms TO [ai-in-space];
GRANT EXECUTE ON OBJECT::auth.WebPreferences TO [ai-in-space];
