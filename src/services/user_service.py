from src.config.database import get_db_connection
from src.utils.audit_logger import log_db_change


def get_user_privilege_level(user_id: int) -> int:
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT privilege_level FROM privileges WHERE user_id = %s;",
                    (user_id,),
                )
                row = cur.fetchone()
                if row is None:
                    return 0
                return int(row[0])
    finally:
        conn.close()


def get_user_coins(user_id: int) -> int:
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT coins FROM economy WHERE user_id = %s;",
                    (user_id,),
                )
                row = cur.fetchone()
                if row is None:
                    return 0
                return int(row[0])
    finally:
        conn.close()


def get_guild_leaderboard(user_ids: list[int]) -> list[tuple[int, int]]:
    if not user_ids:
        return []
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_id, coins
                    FROM economy
                    WHERE user_id = ANY(%s)
                    ORDER BY coins DESC, user_id ASC;
                    """,
                    (list(user_ids),),
                )
                rows = cur.fetchall()
                return [(int(row[0]), int(row[1])) for row in rows]
    finally:
        conn.close()


def get_user_guild_rank(
    user_id: int, user_ids: list[int]
) -> tuple[int | None, int, int]:
    if not user_ids:
        return (None, 0, 0)
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    WITH ranked AS (
                        SELECT user_id, coins,
                               RANK() OVER (ORDER BY coins DESC) AS rnk
                        FROM economy
                        WHERE user_id = ANY(%s)
                    )
                    SELECT
                        (SELECT rnk FROM ranked WHERE user_id = %s),
                        (SELECT COUNT(*) FROM ranked),
                        COALESCE((SELECT coins FROM ranked WHERE user_id = %s), 0);
                    """,
                    (list(user_ids), user_id, user_id),
                )
                row = cur.fetchone()
                if row is None:
                    return (None, 0, 0)
                rnk, total, coins = row
                return (
                    int(rnk) if rnk is not None else None,
                    int(total or 0),
                    int(coins or 0),
                )
    finally:
        conn.close()


def upsert_user_privilege_level(
    user_id: int,
    username: str,
    privilege_level: int,
    actor_id: int,
    actor_name: str,
    command_name: str,
) -> None:
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (user_id, username)
                    VALUES (%s, %s)
                    ON CONFLICT (user_id)
                    DO UPDATE SET
                        username = EXCLUDED.username;
                    """,
                    (user_id, username),
                )
                cur.execute(
                    """
                    INSERT INTO privileges (user_id, privilege_level)
                    VALUES (%s, %s)
                    ON CONFLICT (user_id)
                    DO UPDATE SET
                        privilege_level = EXCLUDED.privilege_level;
                    """,
                    (user_id, privilege_level),
                )
        log_db_change(
            actor_id=actor_id,
            actor_name=actor_name,
            command=command_name,
            operation="upsert_user_privilege_level",
            details={
                "entity": "privileges",
                "entity_id": user_id,
                "entity_name": username,
                "changes": {"privilege_level": privilege_level},
            },
        )
    finally:
        conn.close()
