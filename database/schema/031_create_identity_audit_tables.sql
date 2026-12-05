-- Migration 031: Application identity, RBAC and generalized audit actors.
--
-- Creates exactly eight tables:
--   1. app_users
--   2. app_roles
--   3. app_permissions
--   4. app_user_roles
--   5. app_role_permissions
--   6. app_sessions
--   7. app_user_identities
--   8. audit_actors
--
-- Audit standard on all eight tables:
--   created_at, created_by, created_executed_by, created_session_id,
--   updated_at, updated_by, updated_executed_by, updated_session_id,
--   attribute1 through attribute5.
--
-- Important:
--   * This file is a reviewed draft. Do not execute until approved.
--   * Existing migrations 001-030 must remain unchanged.
--   * Guest sessions and service credentials are out of scope.
--   * Database composite foreign keys enforce HUMAN-only login identities
--     and sessions; the application must still enforce authentication rules.
--   * The application must establish trusted audit context; clients must
--     never supply audit actor/execution/session identifiers directly.
--   * Audit actor IDs use BIGINT identity values. Guest references remain
--     UUIDs; no PostgreSQL extension is required.

-- ============================================================
-- 1. Application users
-- ============================================================

CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_type VARCHAR(20) NOT NULL
        CHECK (user_type IN ('HUMAN', 'SERVICE')),

    display_name VARCHAR(150) NOT NULL
        CHECK (BTRIM(display_name) <> ''),

    email VARCHAR(254)
        CHECK (email IS NULL OR BTRIM(email) <> ''),

    password_hash TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255),

    CONSTRAINT app_users_password_hash_check
        CHECK (
            password_hash IS NULL
            OR password_hash LIKE '$argon2id$%'
        ),

    CONSTRAINT app_users_service_password_check
        CHECK (
            user_type <> 'SERVICE'
            OR password_hash IS NULL
        ),

    CONSTRAINT app_users_id_user_type_key
        UNIQUE (user_id, user_type)
);


-- ============================================================
-- 2. Application roles
-- ============================================================

CREATE TABLE app_roles (
    role_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    role_code VARCHAR(50) NOT NULL UNIQUE
        CHECK (
            BTRIM(role_code) <> ''
            AND role_code = BTRIM(role_code)
            AND role_code = UPPER(role_code)
        ),

    role_name VARCHAR(100) NOT NULL
        CHECK (BTRIM(role_name) <> ''),

    description TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255)
);


-- ============================================================
-- 3. Application permissions
-- ============================================================

CREATE TABLE app_permissions (
    permission_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    permission_code VARCHAR(100) NOT NULL UNIQUE
        CHECK (
            BTRIM(permission_code) <> ''
            AND permission_code = BTRIM(permission_code)
            AND permission_code = UPPER(permission_code)
        ),

    description TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255)
);


-- ============================================================
-- 4. User-role assignments
-- ============================================================

CREATE TABLE app_user_roles (
    user_role_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_id BIGINT NOT NULL
        REFERENCES app_users(user_id) ON DELETE RESTRICT,

    role_id BIGINT NOT NULL
        REFERENCES app_roles(role_id) ON DELETE RESTRICT,

    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255),

    CONSTRAINT app_user_roles_user_role_key
        UNIQUE (user_id, role_id)
);

CREATE INDEX idx_app_user_roles_role_id
    ON app_user_roles(role_id);


-- ============================================================
-- 5. Role-permission assignments
-- ============================================================

CREATE TABLE app_role_permissions (
    role_permission_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    role_id BIGINT NOT NULL
        REFERENCES app_roles(role_id) ON DELETE RESTRICT,

    permission_id BIGINT NOT NULL
        REFERENCES app_permissions(permission_id) ON DELETE RESTRICT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255),

    CONSTRAINT app_role_permissions_role_permission_key
        UNIQUE (role_id, permission_id)
);

CREATE INDEX idx_app_role_permissions_permission_id
    ON app_role_permissions(permission_id);


-- ============================================================
-- 6. Authenticated human sessions
-- ============================================================

CREATE TABLE app_sessions (
    session_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_id BIGINT NOT NULL,

    -- Fixed discriminator allows a composite FK to enforce HUMAN ownership.
    user_type VARCHAR(20) NOT NULL DEFAULT 'HUMAN'
        CHECK (user_type = 'HUMAN'),

    -- Store only a cryptographic hash of the random session token.
    token_hash VARCHAR(255) NOT NULL UNIQUE
        CHECK (BTRIM(token_hash) <> ''),

    authentication_method VARCHAR(30) NOT NULL
        CHECK (
            BTRIM(authentication_method) <> ''
            AND authentication_method = BTRIM(authentication_method)
            AND authentication_method = UPPER(authentication_method)
        ),

    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    expires_at TIMESTAMPTZ NOT NULL,

    revoked_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255),

    CONSTRAINT app_sessions_human_user_fkey
        FOREIGN KEY (user_id, user_type)
        REFERENCES app_users(user_id, user_type)
        ON DELETE RESTRICT,

    CONSTRAINT app_sessions_expiry_check
        CHECK (expires_at > created_at),

    CONSTRAINT app_sessions_revocation_check
        CHECK (revoked_at IS NULL OR revoked_at >= created_at)
);

CREATE INDEX idx_app_sessions_user_id
    ON app_sessions(user_id);

CREATE INDEX idx_app_sessions_expires_at
    ON app_sessions(expires_at);


-- ============================================================
-- 7. Local and external login identities
-- ============================================================

CREATE TABLE app_user_identities (
    user_identity_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_id BIGINT NOT NULL,

    -- Fixed discriminator allows a composite FK to enforce HUMAN ownership.
    user_type VARCHAR(20) NOT NULL DEFAULT 'HUMAN'
        CHECK (user_type = 'HUMAN'),

    -- Examples: LOCAL, GOOGLE, FACEBOOK. Store provider codes uppercase.
    provider VARCHAR(30) NOT NULL
        CHECK (
            BTRIM(provider) <> ''
            AND provider = BTRIM(provider)
            AND provider = UPPER(provider)
        ),

    -- For LOCAL, the application stores a normalized login identifier.
    -- For SSO, this is the stable subject supplied by the identity provider.
    provider_subject VARCHAR(255) NOT NULL
        CHECK (BTRIM(provider_subject) <> ''),

    email_at_provider VARCHAR(254)
        CHECK (
            email_at_provider IS NULL
            OR BTRIM(email_at_provider) <> ''
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255),

    CONSTRAINT app_user_identities_human_user_fkey
        FOREIGN KEY (user_id, user_type)
        REFERENCES app_users(user_id, user_type)
        ON DELETE RESTRICT,

    CONSTRAINT app_user_identities_provider_subject_key
        UNIQUE (provider, provider_subject)
);

CREATE INDEX idx_app_user_identities_user_id
    ON app_user_identities(user_id);


-- ============================================================
-- 8. Generalized audit actors
-- ============================================================

CREATE TABLE audit_actors (
    actor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    actor_type VARCHAR(20) NOT NULL
        CHECK (actor_type IN ('HUMAN', 'SERVICE', 'GUEST', 'SYSTEM')),

    app_user_id BIGINT,

    -- Opaque reference for a guest. Do not store guest PII here.
    guest_reference UUID,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by BIGINT,
    created_executed_by BIGINT,
    created_session_id BIGINT,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by BIGINT,
    updated_executed_by BIGINT,
    updated_session_id BIGINT,

    attribute1 VARCHAR(255),
    attribute2 VARCHAR(255),
    attribute3 VARCHAR(255),
    attribute4 VARCHAR(255),
    attribute5 VARCHAR(255),

    CONSTRAINT audit_actors_user_type_fkey
        FOREIGN KEY (app_user_id, actor_type)
        REFERENCES app_users(user_id, user_type)
        ON DELETE RESTRICT,

    CONSTRAINT audit_actors_type_reference_check
        CHECK (
            (
                actor_type IN ('HUMAN', 'SERVICE')
                AND app_user_id IS NOT NULL
                AND guest_reference IS NULL
            )
            OR
            (
                actor_type = 'GUEST'
                AND app_user_id IS NULL
                AND guest_reference IS NOT NULL
            )
            OR
            (
                actor_type = 'SYSTEM'
                AND app_user_id IS NULL
                AND guest_reference IS NULL
            )
        )
);

CREATE UNIQUE INDEX uq_audit_actors_app_user_id
    ON audit_actors(app_user_id)
    WHERE app_user_id IS NOT NULL;

CREATE UNIQUE INDEX uq_audit_actors_guest_reference
    ON audit_actors(guest_reference)
    WHERE guest_reference IS NOT NULL;

-- The generalized actor registry has exactly one SYSTEM principal.
CREATE UNIQUE INDEX uq_audit_actors_single_system
    ON audit_actors(actor_type)
    WHERE actor_type = 'SYSTEM';


-- ============================================================
-- 9. Audit foreign keys
--
-- Added after all eight tables exist to resolve table-order and
-- self-reference dependencies.
-- ============================================================

-- app_users
ALTER TABLE app_users
    ADD CONSTRAINT app_users_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_users_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_users_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_users_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_users_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_users_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- app_roles
ALTER TABLE app_roles
    ADD CONSTRAINT app_roles_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_roles_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_roles_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_roles_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_roles_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_roles_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- app_permissions
ALTER TABLE app_permissions
    ADD CONSTRAINT app_permissions_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_permissions_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_permissions_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_permissions_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_permissions_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_permissions_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- app_user_roles
ALTER TABLE app_user_roles
    ADD CONSTRAINT app_user_roles_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_roles_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_roles_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_roles_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_roles_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_roles_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- app_role_permissions
ALTER TABLE app_role_permissions
    ADD CONSTRAINT app_role_permissions_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_role_permissions_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_role_permissions_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_role_permissions_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_role_permissions_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_role_permissions_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- app_sessions
ALTER TABLE app_sessions
    ADD CONSTRAINT app_sessions_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_sessions_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_sessions_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_sessions_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_sessions_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_sessions_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- app_user_identities
ALTER TABLE app_user_identities
    ADD CONSTRAINT app_user_identities_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_identities_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_identities_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_identities_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_identities_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT app_user_identities_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;

-- audit_actors (self-referential actor FKs included)
ALTER TABLE audit_actors
    ADD CONSTRAINT audit_actors_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT audit_actors_created_executed_by_fkey
        FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT audit_actors_created_session_id_fkey
        FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT audit_actors_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT audit_actors_updated_executed_by_fkey
        FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT audit_actors_updated_session_id_fkey
        FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id)
        ON DELETE RESTRICT;


-- ============================================================
-- 10. Bootstrap SYSTEM actor and initial role catalogue
-- ============================================================

-- The SYSTEM actor receives a database-generated BIGINT identity.
-- Its own creator/executor/session references remain NULL because no
-- trusted actor or authenticated session exists before this row exists.
-- Capture the generated actor_id and use it to attribute the seed roles.
WITH system_actor AS (
    INSERT INTO audit_actors (
        actor_type,
        app_user_id,
        guest_reference,
        is_active
    )
    VALUES (
        'SYSTEM',
        NULL,
        NULL,
        TRUE
    )
    RETURNING actor_id
),
initial_roles(role_code, role_name, description) AS (
    VALUES
        (
            'OWNER',
            'Owner',
            'Boutique owner with administrative responsibilities.'
        ),
        (
            'BUYER',
            'Buyer',
            'Registered customer using the boutique website.'
        ),
        (
            'EMPLOYEE',
            'Employee',
            'Staff member with assigned operational responsibilities.'
        ),
        (
            'SERVICE',
            'Service',
            'Internal application or service identity.'
        )
)
INSERT INTO app_roles (
    role_code,
    role_name,
    description,
    created_by
)
SELECT
    initial_roles.role_code,
    initial_roles.role_name,
    initial_roles.description,
    system_actor.actor_id
FROM initial_roles
CROSS JOIN system_actor;
