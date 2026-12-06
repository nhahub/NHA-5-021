# Research workspace communication

Signed-in researchers can create a private workspace, issue a single-use invitation and share messages or HTTPS links. Open **Research Center → Research workspaces**. A colleague registers as a researcher, chooses **Join workspace** and pastes the code. Share the code privately; anyone holding it can redeem it once within 24 hours. Display names are chosen by account holders. The conversation refreshes while its tab is visible.

## Database setup

Apply [the messaging schema](../../AI/sql/research_communication.sql) followed by [the web account migration](../../AI/sql/workspace_accounts.sql) to `NASA_DB` as an administrator. Execute each migration's `GO`-separated batches on one connection inside a transaction and commit after all succeed. Both migrations are rerunnable. The database must already contain `auth.Users`, `auth.UserSessions` and the `ai-in-space` app identity.

The public exoplanet catalog uses a separate table, `dbo.NVIPCatalogItems`. After a database replacement, restore it from the model release with [the catalog loader](../../AI/load_sql_catalog.py) and grant the app SELECT on that table. Verify that the website returns `source: azure-sql` for both missions.

## Backend contract

Browser sign-in uses a Secure, HttpOnly, SameSite=Lax host-only cookie. Sessions expire after 12 hours, and logout revokes the server record. Browser writes send JSON and `X-NVIP-Request: 1`. Existing bearer-token clients can continue using the message endpoints. The server hashes tokens before SQL lookup. New accounts use salted PBKDF2-HMAC-SHA256 with 600,000 iterations. Older imported rows without a registered salt require a separately verified credential enrollment. Guest previews have no messaging privileges.

| Endpoint | Purpose |
| --- | --- |
| POST `/api/web/auth/register`, `/api/web/auth/login`, `/api/web/auth/logout` | Register, sign in, or revoke a browser session |
| GET `/api/web/auth/me` | Current account or null |
| GET or POST `/api/workspaces` | List the current researcher's rooms or create a room |
| POST `/api/workspaces/invites`, `/api/workspaces/join` | Owner creates an invitation or researcher redeems the code |

The following actions use `/api/workspaces/{workspace_uuid}/messages`.

| Action | Request | Success |
| --- | --- | --- |
| Read | GET, optional `?after=<message_id>` | Up to 100 messages in ascending order. Poll with the last ID received. |
| Post | POST JSON with a UUID `client_id` and plain text `body` of up to 2,000 UTF-16 units | Returns `message_id`. Retry the same payload with the same client ID to recover the original receipt. |

Message IDs are decimal strings. Times are UTC. Render message bodies as text. HTTP 401 means credentials are missing or malformed. HTTP 403 means the session does not grant access. HTTP 409 means a client ID was reused for different text. HTTP 503 means the database is unavailable.

Messages support plain text and HTTPS links to research work. Linked documents keep their existing access permissions.
