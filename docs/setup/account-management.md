# Account editing in NASA_DB

The account migration extends the existing database on `depiserver5645.database.windows.net`. The application deployment packages the SQL file. A database administrator applies it separately.

1. In SSMS connect to `NASA_DB` using the administrator’s Entra identity. Run `SELECT DB_NAME();` and confirm the result is `NASA_DB`.
2. Confirm the existing workspace account schema from [workspace_accounts.sql](../../AI/sql/workspace_accounts.sql) is present, including `auth.Users`, `auth.PasswordCredentials`, `auth.UserSessions`, `auth.ActiveSession`, and the database principal `ai-in-space`. Save any existing definitions and object grants for these three procedures for rollback.
3. Review and run [account_management.sql](../../AI/sql/account_management.sql) in that database. It creates or updates the three procedures below and grants the application EXECUTE on those three objects. It does not create a database or populate user records.
4. Check the metadata. Expect one row per procedure, an object ID, and an explicit EXECUTE grant to the application.

```sql
SELECT name, OBJECT_ID(name, 'P') AS procedure_id,
       p.state_desc AS execute_permission
FROM (VALUES ('auth.BeginWebReauth'), ('auth.UpdateWebProfile'),
             ('auth.UpdateWebPassword')) AS required(name)
LEFT JOIN sys.database_permissions AS p
  ON p.class = 1 AND p.major_id = OBJECT_ID(name, 'P')
 AND p.grantee_principal_id = DATABASE_PRINCIPAL_ID('ai-in-space')
 AND p.permission_name = 'EXECUTE';
```

Use a designated test account to confirm a display-name change and password change, then sign in again. A successful password change revokes prior sessions and issues a replacement session. Web deployment alone does not verify database migration.

## Self-service deletion

Apply [delete_account.sql](../../AI/sql/delete_account.sql) after the existing account migrations, on the active database only. With the recovery setting enabled this is `NASA_DB_Review` on `depiserver5645`. Confirm the target with `SELECT DB_NAME()` and verify the existing reauthentication procedure. An administrator should run the batches on one connection in a transaction, stopping and rolling back on the first error. Leave the original paused database untouched. The script adds a single procedure and grants only its execution to the website identity. The account page calls POST `/api/web/auth/delete-check` with an authenticated session. It shows the control only when SQL confirms that this application's identity can execute both the deletion and reauthentication procedures. Refresh Account & Settings after applying the migration. If unavailable, the API returns an error and the client keeps the user signed in.

POST `/api/web/auth/delete` requires an authenticated session, the normal same-origin request header and a JSON body containing only `current_password` and `confirmation`. The phrase must match `YES I WANT TO DELETE ` followed by the saved full name exactly. The server shares the failed-attempt counter with password changes and checks the session, verifier and confirmation again inside the deletion transaction. Success expires the browser cookie and returns `{"deleted":true,"user":null}`.

Deletion removes the account, credentials, preferences, sessions, authored workspace messages, memberships and solely owned private workspaces. A sole owner of a shared room must arrange an ownership transfer before deleting the account. Other members and their messages remain. Do not run the [disposable test fixture](../../tests/sql/delete_account.sql) against a populated database. Use an isolated LocalDB with the test schema and a loginless application principal.
