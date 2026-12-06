# Authentication and preferences API contracts

Base URL: the same origin as the NVIP web application. All request and response
bodies use JSON unless stated otherwise. Authentication uses a bearer token in
the `Authorization` header. Sessions expire after 12 hours. Registration always
creates an `Explorer`; clients cannot select a role.

These routes serve bearer-token clients. The website uses the [browser account and workspace routes](setup/research-communication.md). In the managed-identity deployment, both use the same accounts and session store in `NASA_DB`.

## `POST /api/auth/register`

Authentication: none.

Request fields:

```json
{
  "full_name": "Example Researcher",
  "email": "researcher@example.org",
  "password": "a-long-demo-password"
}
```

`full_name` is required (1–200 characters after whitespace normalization),
`email` is required and unique (up to 254 characters), and `password` is
required (12–128 characters). The server normalizes email to lowercase and
assigns the `Explorer` role.

Success (`201`):

```json
{
  "user": {
    "user_id": "<uuid>",
    "full_name": "Example Researcher",
    "email": "researcher@example.org",
    "role": "Explorer"
  }
}
```

Errors: `400` invalid fields; `409` email already registered; `413` body over
1.5 MB; `415` content type is not JSON; `503` database unavailable.

## `POST /api/auth/login`

Authentication: none.

Request: `email` and `password` strings.

Success (`200`):

```json
{
  "user": {
    "user_id": "<uuid>",
    "full_name": "Example Researcher",
    "email": "researcher@example.org",
    "role": "Explorer"
  },
  "session_token": "<opaque-token>",
  "expires_in_seconds": 43200
}
```

Errors: `401` invalid credentials; `429` five failed attempts in 15 minutes
from the same client address; `413` body over 1.5 MB; `415` content type is not
JSON; `503` database unavailable.

## `POST /api/auth/logout`

Authentication: `Authorization: Bearer <session_token>`.

Request body: any non-empty JSON object (for example `{}`).

Success (`200`): `{"message":"Logged out."}`.

Errors: `401` missing, invalid, or expired session; `413` body over 1.5 MB;
`415` content type is not JSON; `503` database unavailable.

## `GET /api/auth/me`

Authentication: `Authorization: Bearer <session_token>`.

Success (`200`): `{"user":{"user_id":"<uuid>","full_name":"Example Researcher","email":"researcher@example.org","role":"Explorer"}}`.

Errors: `401` missing, invalid, or expired session; `503` database unavailable.

## `GET /api/user/preferences`

Authentication: `Authorization: Bearer <session_token>`.

Success (`200`):

```json
{
  "preferences": {
    "audio_muted": false,
    "audio_volume": 70,
    "high_contrast": false,
    "reduced_motion": false,
    "color_palette": "default",
    "text_scale": 1.0,
    "updated_at": null
  }
}
```

Errors: `401` missing, invalid, or expired session; `503` database unavailable.

## `PATCH /api/user/preferences`

Authentication: `Authorization: Bearer <session_token>`.

Send one or more preference fields; unknown fields are rejected.

```json
{
  "audio_muted": true,
  "audio_volume": 40,
  "high_contrast": false,
  "reduced_motion": true,
  "color_palette": "default",
  "text_scale": 1.25
}
```

`audio_muted`, `high_contrast`, and `reduced_motion` are booleans;
`audio_volume` is an integer from 0–100; `color_palette` is a non-empty string
up to 50 characters; `text_scale` is a number from 0.50–3.00.

Success (`200`): `{"preferences":{...saved preference fields...}}`.

Errors: `400` invalid or empty update; `401` missing, invalid, or expired
session; `413` body over 10 KB; `415` content type is not JSON; `503` database
unavailable.

## Browser security note

The API accepts bearer tokens through the `Authorization` header and does not
authenticate with ambient cookies. Browsers do not attach this header
automatically to cross-site requests, so cookie-based CSRF tokens are not part
of this contract. The frontend must keep session tokens out of URLs and logs.

## Database schema check

The supplied `SQLQuery7.sql` only selects table names from `dbo` and `reporting`;
it does not expose the columns or constraints for the three `auth` tables. To
check the agreed auth schema in SQL Server, run:

```sql
SELECT s.name AS schema_name, t.name AS table_name,
       c.column_id, c.name AS column_name,
       TYPE_NAME(c.user_type_id) AS data_type,
       c.max_length, c.is_nullable
FROM sys.schemas AS s
JOIN sys.tables AS t ON t.schema_id = s.schema_id
JOIN sys.columns AS c ON c.object_id = t.object_id
WHERE s.name = N'auth'
  AND t.name IN (N'Users', N'UserSessions', N'UserPreferences')
ORDER BY t.name, c.column_id;
```

Also verify unique indexes/constraints on `auth.Users.email` and the primary or
unique keys used by the session and preference queries.
