-- Apply to NASA_DB as a database administrator in a single transaction.
IF DB_NAME() <> N'NASA_DB' THROW 51000, 'Expected NASA_DB.', 1;
IF SCHEMA_ID(N'research') IS NULL EXEC(N'CREATE SCHEMA research AUTHORIZATION dbo');
IF OBJECT_ID(N'research.Workspaces', N'U') IS NULL
    CREATE TABLE research.Workspaces (
        workspace_id uniqueidentifier PRIMARY KEY DEFAULT NEWID(),
        title nvarchar(160) NOT NULL CHECK (LEN(TRIM(title)) > 0),
        created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
IF OBJECT_ID(N'research.WorkspaceMembers', N'U') IS NULL
    CREATE TABLE research.WorkspaceMembers (
        workspace_id uniqueidentifier NOT NULL REFERENCES research.Workspaces(workspace_id),
        user_id varchar(36) NOT NULL REFERENCES auth.Users(user_id),
        PRIMARY KEY (workspace_id, user_id)
    );
IF OBJECT_ID(N'research.Messages', N'U') IS NULL
    CREATE TABLE research.Messages (
        message_id bigint IDENTITY PRIMARY KEY,
        workspace_id uniqueidentifier NOT NULL REFERENCES research.Workspaces(workspace_id),
        author_id varchar(36) NOT NULL REFERENCES auth.Users(user_id),
        client_id uniqueidentifier NOT NULL,
        body nvarchar(2000) NOT NULL CHECK (LEN(TRIM(body)) > 0),
        created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
        UNIQUE (workspace_id, author_id, client_id),
        INDEX IX_Messages_workspace (workspace_id, message_id)
    );
GO
CREATE OR ALTER FUNCTION research.SessionMember(@token_hash char(64), @workspace_id uniqueidentifier)
RETURNS TABLE AS RETURN (
    SELECT DISTINCT u.user_id
    FROM auth.UserSessions s
    JOIN auth.Users u ON u.user_id = s.user_id AND u.is_active = 1
    JOIN research.WorkspaceMembers m ON m.user_id = u.user_id AND m.workspace_id = @workspace_id
    WHERE s.token_hash = @token_hash AND s.revoked_at IS NULL AND s.expires_at > SYSUTCDATETIME()
);
GO
CREATE OR ALTER PROCEDURE research.ReadMessages
    @token_hash char(64), @workspace_id uniqueidentifier, @after_id bigint = 0
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM research.SessionMember(@token_hash, @workspace_id))
        THROW 51001, 'Workspace access denied.', 1;
    SELECT TOP (100) m.message_id, m.author_id, m.body, m.created_at, u.full_name AS author_name
    FROM research.Messages m
    JOIN auth.Users u ON u.user_id=m.author_id
    WHERE m.workspace_id = @workspace_id AND m.message_id > @after_id
      AND EXISTS (SELECT 1 FROM research.SessionMember(@token_hash, @workspace_id))
    ORDER BY m.message_id;
END;
GO
CREATE OR ALTER PROCEDURE research.PostMessage
    @token_hash char(64), @workspace_id uniqueidentifier, @client_id uniqueidentifier, @body nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @client_id IS NULL OR @body IS NULL OR LEN(TRIM(@body)) = 0 OR DATALENGTH(@body) > 4000
        THROW 51002, 'Expected a message ID and 1 to 2000 UTF-16 units of text.', 1;
    BEGIN TRANSACTION;
    DECLARE @author varchar(36) = (SELECT user_id FROM research.SessionMember(@token_hash, @workspace_id));
    IF @author IS NULL THROW 51001, 'Workspace access denied.', 1;
    -- Serialize allocation per workspace so a polling reader cannot skip a later commit with an earlier ID.
    DECLARE @locked uniqueidentifier;
    SELECT @locked = workspace_id FROM research.Workspaces WITH (UPDLOCK, HOLDLOCK)
        WHERE workspace_id = @workspace_id;
    DECLARE @id bigint, @saved nvarchar(2000);
    SELECT @id = message_id, @saved = body FROM research.Messages WITH (UPDLOCK, HOLDLOCK)
    WHERE workspace_id = @workspace_id AND author_id = @author AND client_id = @client_id;
    IF @id IS NULL
    BEGIN
        INSERT INTO research.Messages (workspace_id, author_id, client_id, body)
            VALUES (@workspace_id, @author, @client_id, @body);
        SET @id = CONVERT(bigint, SCOPE_IDENTITY());
    END
    ELSE IF CONVERT(varbinary(max), @saved) <> CONVERT(varbinary(max), @body) OR DATALENGTH(@saved) <> DATALENGTH(@body)
        THROW 51003, 'Message ID already used for different text.', 1;
    COMMIT;
    SELECT @id AS message_id;
END;
GO
GRANT EXECUTE ON OBJECT::research.ReadMessages TO [ai-in-space];
GRANT EXECUTE ON OBJECT::research.PostMessage TO [ai-in-space];
