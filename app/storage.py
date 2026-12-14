"""Each operation owns its database connection and transaction."""
import os
from contextlib import closing, contextmanager



class Repository:
    @contextmanager
    def session(self):
        import mysql.connector
        conn = mysql.connector.connect(
            host="127.0.0.1",
            port=int(os.getenv("LIB_DB_PORT", "3306")),
            user=os.getenv("LIB_DB_USER", "library_app"),
            password=os.environ["LIB_DB_PASSWORD"],
            database=os.getenv("LIB_DB_NAME", "online_library"),
            connection_timeout=5,
        )
        with closing(conn), closing(conn.cursor()) as cursor:
            try:
                yield conn, cursor
                conn.commit()
            except Exception:
                conn.rollback()
                raise
