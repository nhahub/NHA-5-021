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
