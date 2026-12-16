-- Only run on an isolated, empty LocalDB with the account schema and no real accounts.
SET NOCOUNT ON;
DECLARE @id varchar(36), @other varchar(36), @room uniqueidentifier=NEWID(),
    @token char(64)=REPLICATE('x',64), @hash char(64)=REPLICATE('a',64);
EXEC auth.RegisterWebUser 'demo@example.invalid',N'Demo User','researcher',0x0,@hash;
EXEC auth.RegisterWebUser 'other@example.invalid',N'Other User','researcher',0x0,@hash;
SELECT @id=user_id FROM auth.Users WHERE email='demo@example.invalid';
SELECT @other=user_id FROM auth.Users WHERE email='other@example.invalid';
INSERT auth.UserSessions VALUES(NEWID(),@id,@token,SYSUTCDATETIME(),DATEADD(hour,1,SYSUTCDATETIME()),NULL);
INSERT auth.UserSessions VALUES(NEWID(),@id,'other_session',SYSUTCDATETIME(),DATEADD(hour,1,SYSUTCDATETIME()),NULL);
INSERT research.Workspaces(workspace_id,title) VALUES(@room,'Shared');
INSERT research.WorkspaceMembers VALUES(@room,@id),(@room,@other);
INSERT research.WorkspaceOwners VALUES(@room,@id);
INSERT research.Messages(workspace_id,author_id,client_id,body) VALUES(@room,@id,NEWID(),'Mine'),(@room,@other,NEWID(),'Theirs');
BEGIN TRY
 EXEC auth.DeleteWebAccount @token,@hash,N'YES I WANT TO DELETE Demo User ';
 THROW 51501,'Bad phrase accepted.',1;
END TRY
BEGIN CATCH
 IF ERROR_NUMBER()<>51016 THROW;
 IF @@TRANCOUNT>0 ROLLBACK;
END CATCH;
BEGIN TRY
 EXEC auth.DeleteWebAccount @token,'wrong',N'YES I WANT TO DELETE Demo User';
 THROW 51502,'Stale password accepted.',1;
END TRY
BEGIN CATCH
 IF ERROR_NUMBER()<>51013 THROW;
 IF @@TRANCOUNT>0 ROLLBACK;
END CATCH;
BEGIN TRY
 EXEC auth.DeleteWebAccount @token,@hash,N'YES I WANT TO DELETE Demo User';
 THROW 51503,'Orphaned shared room.',1;
END TRY
BEGIN CATCH
 IF ERROR_NUMBER()<>51017 THROW;
 IF @@TRANCOUNT>0 ROLLBACK;
END CATCH;
IF (SELECT COUNT(*) FROM research.Messages)<>2 THROW 51504,'Deletion on failed check.',1;
INSERT research.WorkspaceOwners VALUES(@room,@other);
EXEC research.ManageRooms @token,'create',NULL,N'Private';
EXECUTE AS USER='ai-in-space';
EXEC auth.DeleteWebAccount @token,@hash,N'YES I WANT TO DELETE Demo User';
REVERT;
IF EXISTS(SELECT 1 FROM auth.Users WHERE user_id=@id) OR EXISTS(SELECT 1 FROM auth.UserSessions)
 OR EXISTS(SELECT 1 FROM auth.PasswordCredentials WHERE user_id=@id)
 OR EXISTS(SELECT 1 FROM research.WorkspaceMembers WHERE user_id=@id)
 OR (SELECT COUNT(*) FROM research.Workspaces)<>1
 OR (SELECT COUNT(*) FROM research.Messages)<>1
 OR NOT EXISTS(SELECT 1 FROM research.Messages WHERE author_id=@other AND body='Theirs')
 OR NOT EXISTS(SELECT 1 FROM auth.Users WHERE user_id=@other) THROW 51505,'Wrong final state.',1;
PRINT 'PASS disposable account, rollback and shared owner tests';
