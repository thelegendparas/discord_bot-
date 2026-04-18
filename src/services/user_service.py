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
