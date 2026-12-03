import psycopg
from psycopg.rows import dict_row

from app.config import required


def connect():
    """Use with connect() as db to commit on success or roll back on error."""
    return psycopg.connect(required("DATABASE_URL"), row_factory=dict_row, connect_timeout=10)
