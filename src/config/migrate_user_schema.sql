BEGIN;

CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,
    username TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS economy (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    coins INTEGER DEFAULT 0,
    gain_multiplier FLOAT DEFAULT 1.0,
    last_updated TIMESTAMP
);

CREATE TABLE IF NOT EXISTS privileges (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    privilege_level INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS cooldowns (
    user_id BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
    command_name TEXT,
    last_used TIMESTAMP,
    PRIMARY KEY (user_id, command_name)
);

INSERT INTO economy (user_id, coins, gain_multiplier, last_updated)
SELECT
    user_id,
    COALESCE(coins, 0),
    1.0 AS gain_multiplier,
    CURRENT_TIMESTAMP AS last_updated
FROM users
ON CONFLICT (user_id) DO UPDATE SET
    coins = EXCLUDED.coins,
    gain_multiplier = EXCLUDED.gain_multiplier,
    last_updated = EXCLUDED.last_updated;

INSERT INTO privileges (user_id, privilege_level)
SELECT
    user_id,
    COALESCE(privilege_level, 0)
FROM users
ON CONFLICT (user_id) DO UPDATE SET
    privilege_level = EXCLUDED.privilege_level;

ALTER TABLE users DROP COLUMN IF EXISTS coins;
ALTER TABLE users DROP COLUMN IF EXISTS privilege_level;

COMMIT;
