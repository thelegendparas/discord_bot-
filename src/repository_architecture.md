# Repository Architecture

This project follows a simple folder contract so code stays ordered, easy to read, and easy to extend.

## Goal

The codebase is structured so any developer can quickly understand:
- where setup/configuration code belongs,
- where bot feature logic belongs,
- where service orchestration belongs.

This avoids mixing responsibilities in `bot.py` and keeps growth manageable.

## Folder Responsibilities

### `src/config/`
Use this folder for configuration and setup logic.

Includes:
- one-time setup logic (for example, creating initial database tables),
- runtime setup logic that is needed each start (for example, startup initialization),
- environment-variable based configuration helpers.

Current example:
- `src/config/database.py` contains `init_db()` for database connection and initial schema creation.
- `src/config/command_release.py` contains environment-driven command release configuration.
- `src/config/migrate_user_schema.sql` contains the SQL used to normalize the user-related tables.

### `src/services/`
Use this folder for calling or initializing other services.

Services should:
- coordinate external systems (database, APIs, Discord integrations, schedulers),
- initialize and compose dependencies,
- avoid containing detailed feature logic.

Think of this layer as orchestration.

Current database-oriented services:
- `src/services/user_service.py` handles user identity + privilege access patterns.
  - Includes privilege reads/writes and economy balance reads used by command handlers.

### `src/utils/`
Use this folder for bot internal logic and reusable feature logic.

Utils should contain:
- bot feature helpers,
- reusable internal business logic,
- shared utility functions used by commands/events.

This layer is where most feature-level bot behavior should live.

## Entry Point Rule

`bot.py` should remain the entry point and stay lightweight:
- load environment,
- initialize required setup from `config`,
- register/start the bot.

Heavy setup or domain logic should be moved to `config`, `services`, or `utils` based on responsibility.

## Why this structure

This restructuring is done to keep the repository clean, ordered, and maintainable.
When any programmer reads this project later, they should immediately know where to place and find code.

## Slash Command Release Workflow

Slash commands support staged rollout so you can test functionality in selected servers without changing global behavior.

### Environment variables

- `TEST_GUILD_IDS`: comma-separated guild IDs used for test-only command rollout.
  - Example: `TEST_GUILD_IDS=111111111111111111,222222222222222222`
- `GLOBAL_COMMANDS`: comma-separated slash command names that should be globally available.
  - Example: `GLOBAL_COMMANDS=set_privilege`

### Operational rules

- Register command logic in `src/utils/commands.py`.
- Keep rollout decisions in `src/config/command_release.py`.
- Keep sync behavior in `src/utils/events.py`.
- Test new/changed commands in test guilds first.
- Promote a command to global by adding its name to `GLOBAL_COMMANDS` and restarting the bot.
- `/show_balance` is slash-only and reads from `economy`.
- `/show_balance` without a target shows caller balance.
- `/show_balance` with a target requires caller privilege level `>= 5`.
- `/show_balance` also shows the target's rank among non-bot members of the current guild, computed from `economy` filtered to current guild member IDs. In DMs the rank field is omitted.
- `/leaderboard` is slash-only, guild-only, and reads from `economy` filtered to non-bot guild members who have an `economy` row.
- `/leaderboard` results are paginated at 10 entries per page via a `discord.ui.View`; only the invoking user can navigate, and buttons disable on timeout (120s).

### Privileged intents

- The bot requires the Discord **Server Members Intent** (enabled on `discord.Intents` as `intents.members = True` in [bot.py](bot.py)).
- Must also be toggled on in the Discord Developer Portal under the bot's settings.
- This intent is required so `interaction.guild.members` returns the full roster for `/leaderboard` and for the guild-scoped rank shown by `/show_balance`; without it, only cached members are visible.

## Database Schema

The bot uses a split user schema for scalability and clearer responsibilities.

### `users`

Stores core identity fields only:
- `user_id`
- `username`
- `created_at`

### `economy`

Stores economy-related data:
- `user_id`
- `coins`
- `gain_multiplier`
- `last_updated`

### `privileges`

Stores permission-related data:
- `user_id`
- `privilege_level`

### `cooldowns`

Stores per-command cooldown timestamps:
- `user_id`
- `command_name`
- `last_used`

### Schema split rules

- Keep shared identity data in `users`.
- Keep economy fields in `economy`.
- Keep authorization fields in `privileges`.
- Keep command timing state in `cooldowns`.
- Access tables through services instead of writing SQL in commands.

### Migration and cleanup

- Existing `users.coins` and `users.privilege_level` values are migrated into `economy` and `privileges`.
- After migration, old columns are removed from `users` so the schema stays normalized.
- `cooldowns` starts empty unless future logic begins writing cooldown data.

## DB Change Logging

All successful database write/change operations triggered by commands are logged to:
- `logs/db_changes.log`

### Required log fields

Each log record includes:
- `timestamp_utc` (ISO-8601, UTC)
- `timestamp_ist` (Asia/Kolkata)
- `actor_id`
- `actor_name`
- `command`
- `operation`
- `details`

`details` should be a flexible object that describes what was changed. This keeps the logger general enough for:
- changing another user's data,
- changing the caller's own data,
- future DB writes on other entities besides users.

### Logging rule

- Log only successful DB commits.
- Do not log permission denials or validation failures that do not write to DB.

## Command Invocation Logging

All command invocation attempts (successful, denied, and invalid) are logged separately to:
- `logs/command_usage.log`

### Required log fields

Each command log record includes:
- `timestamp_utc` (ISO-8601, UTC)
- `timestamp_ist` (Asia/Kolkata)
- `actor_id`
- `actor_name`
- `command`
- `status` (for example `attempt_denied`, `attempt_invalid`, `success`)
- `details` (flexible object with command-specific context, such as arguments or failure reasons)

### Logging rule

- Log every invocation attempt for commands that are wired to the command logger.
- Use DB-change logging only for successful writes; use command invocation logging for all attempts.
