create schema auth;
go


-- 1. Parent Table: Users
CREATE TABLE auth.Users (
    user_id        VARCHAR(36)   NOT NULL PRIMARY KEY,
    full_name      NVARCHAR(100) NOT NULL,
    email          VARCHAR(255)  NOT NULL unique,
    password_hash  CHAR(64)      NOT NULL,
    role           VARCHAR(30)   NOT NULL,
    is_active      BIT           NOT NULL DEFAULT 1,
    created_at     DATETIME2     NOT NULL,
    updated_at     DATETIME2     NOT NULL,
    last_login_at  DATETIME2     NULL,

);
GO

-- 2. Child Table (1-to-1): UserPreferences
CREATE TABLE auth.UserPreferences (
    user_id         VARCHAR(36) NOT NULL primary key,
    audio_muted     BIT         NOT NULL DEFAULT 0,
    audio_volume    INT         NOT NULL DEFAULT 50,
    high_contrast   BIT         NOT NULL DEFAULT 0,
    reduced_motion  BIT         NOT NULL DEFAULT 0,
    color_palette   VARCHAR(30) NOT NULL DEFAULT 'default',
    text_scale      FLOAT       NOT NULL DEFAULT 1.0,
    updated_at      DATETIME2   NOT NULL,

    
    FOREIGN KEY (user_id) REFERENCES auth.Users (user_id) ON DELETE CASCADE,
    CONSTRAINT CK_UserPrefs_Volume CHECK (audio_volume BETWEEN 0 AND 100),
    CONSTRAINT CK_UserPrefs_Palette CHECK (color_palette IN ('default', 'protanopia', 'deuteranopia', 'tritanopia')),
    CONSTRAINT CK_UserPrefs_TextScale CHECK (text_scale > 0)
);
GO

-- 3. Child Table (1-to-Many): UserSessions
CREATE TABLE auth.UserSessions (
    session_id  VARCHAR(36) NOT NULL primary key,
    user_id     VARCHAR(36) NOT NULL,
    token_hash  CHAR(64)    NOT NULL unique,
    created_at  DATETIME2   NOT NULL,
    expires_at  DATETIME2   NOT NULL,
    revoked_at  DATETIME2   NULL,

    FOREIGN KEY (user_id) REFERENCES auth.Users (user_id) ON DELETE CASCADE
);
