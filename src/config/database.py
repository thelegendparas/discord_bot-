import os
import psycopg2
from dotenv import load_dotenv


load_dotenv()


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "postgres"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD") or os.getenv("DATABASE_PASSWORD", "Illegalkebab@1"),
    )


def init_db() -> None:
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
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
                    """
                )
    finally:
        conn.close()