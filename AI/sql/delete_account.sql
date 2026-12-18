-- DBA migration after account_management.sql. The application passes a session, never a target ID.
-- Use a single transaction with a runner that stops on the first failed batch.
IF DB_NAME() NOT IN (N'NASA_DB', N'NASA_DB_Review')
    THROW 51000, 'Expected the production NVIP database.', 1;
IF OBJECT_ID(N'auth.BeginWebReauth', N'P') IS NULL OR DATABASE_PRINCIPAL_ID(N'ai-in-space') IS NULL
    THROW 51000, 'Account management and the website identity must already exist.', 1;
GO
CREATE OR ALTER PROCEDURE auth.DeleteWebAccount
    @token char(64), @verifier char(64), @confirmation nvarchar(256)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    BEGIN TRANSACTION;
    DECLARE @uid varchar(36), @expected nvarchar(256);
    SELECT @uid=u.user_id, @expected=N'YES I WANT TO DELETE ' + u.full_name
    FROM auth.Users u WITH (UPDLOCK,HOLDLOCK)
    JOIN auth.UserSessions s WITH (UPDLOCK,HOLDLOCK) ON s.user_id=u.user_id
    WHERE s.token_hash=@token AND s.revoked_at IS NULL AND s.expires_at>SYSUTCDATETIME()
      AND u.is_active=1 AND u.password_hash=@verifier;
    IF @uid IS NULL THROW 51013, 'Sign in again.', 1;
    IF @confirmation IS NULL OR DATALENGTH(@confirmation)<>DATALENGTH(@expected)
       OR CONVERT(varbinary(max), @confirmation)<>CONVERT(varbinary(max), @expected)
        THROW 51016, 'Check the confirmation text.', 1;

    -- Never remove a colleague's work or leave a shared room without an owner.
    DECLARE @private TABLE (id uniqueidentifier PRIMARY KEY);
    INSERT @private(id)
        SELECT o.workspace_id FROM research.WorkspaceOwners o WITH (UPDLOCK,HOLDLOCK)
        WHERE o.user_id=@uid AND NOT EXISTS (
            SELECT 1 FROM research.WorkspaceOwners other WITH (UPDLOCK,HOLDLOCK)
            WHERE other.workspace_id=o.workspace_id AND other.user_id<>@uid
        );
    IF EXISTS (SELECT 1 FROM @private p JOIN research.WorkspaceMembers m WITH (UPDLOCK,HOLDLOCK)
               ON m.workspace_id=p.id WHERE m.user_id<>@uid)
       OR EXISTS (SELECT 1 FROM @private p JOIN research.Messages m WITH (UPDLOCK,HOLDLOCK)
                  ON m.workspace_id=p.id WHERE m.author_id<>@uid)
        THROW 51017, 'Transfer workspace ownership first.', 1;

    DELETE FROM research.Messages WHERE author_id=@uid;
    DELETE FROM research.WorkspaceInvites WHERE workspace_id IN (SELECT id FROM @private);
    DELETE FROM research.WorkspaceMembers WHERE user_id=@uid;
    DELETE FROM research.Workspaces WHERE workspace_id IN (SELECT id FROM @private);
    -- Sessions, login credentials and preferences cascade from the account.
    DELETE FROM auth.Users WHERE user_id=@uid;
    IF @@ROWCOUNT<>1 THROW 51013, 'Sign in again.', 1;
    COMMIT;
    SELECT CAST(1 AS bit) AS deleted;
END;
GO
GRANT EXECUTE ON OBJECT::auth.DeleteWebAccount TO [ai-in-space];
GO
