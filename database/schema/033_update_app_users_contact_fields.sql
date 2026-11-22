-- Migration 033: Update application user contact fields.
--
-- HUMAN users:
--   * Email is mandatory and stored in normalized lowercase form.
--   * Phone number is mandatory and stored in E.164 format.
--   * Email must be unique among HUMAN users.
--   * Phone numbers are deliberately not unique.
--
-- SERVICE users:
--   * Email and phone number are optional.
--   * If supplied, both must use normalized formats.
--
-- Phone-number normalization and validation are performed by
-- the application using the Python phonenumbers library.

-- ============================================================
-- 1. Add phone number
-- ============================================================

ALTER TABLE app_users
    ADD COLUMN phone_number VARCHAR(20);


-- ============================================================
-- 2. Enforce email requirements
-- ============================================================

ALTER TABLE app_users
    ADD CONSTRAINT app_users_email_user_type_check
    CHECK (
        (
            user_type = 'HUMAN'
            AND email IS NOT NULL
            AND BTRIM(email) <> ''
            AND email = LOWER(BTRIM(email))
        )
        OR
        (
            user_type = 'SERVICE'
            AND (
                email IS NULL
                OR (
                    BTRIM(email) <> ''
                    AND email = LOWER(BTRIM(email))
                )
            )
        )
    );


-- ============================================================
-- 3. Enforce phone-number requirements
-- ============================================================

ALTER TABLE app_users
    ADD CONSTRAINT app_users_phone_number_user_type_check
    CHECK (
        (
            user_type = 'HUMAN'
            AND phone_number IS NOT NULL
            AND phone_number ~ '^\+[1-9][0-9]{1,14}$'
        )
        OR
        (
            user_type = 'SERVICE'
            AND (
                phone_number IS NULL
                OR phone_number ~ '^\+[1-9][0-9]{1,14}$'
            )
        )
    );


-- ============================================================
-- 4. Enforce unique HUMAN email addresses
-- ============================================================

CREATE UNIQUE INDEX uq_app_users_human_email
    ON app_users (LOWER(BTRIM(email)))
    WHERE user_type = 'HUMAN';