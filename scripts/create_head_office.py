from app.auth import passwords
from app.config import required
from app.db import connect


def main():
    with connect() as db:
        created = db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES ('head-office', %s, 'head_office') "
            "ON CONFLICT (username) DO NOTHING RETURNING id",
            (passwords.hash(required("HEAD_OFFICE_PASSWORD")),),
        ).fetchone()
    print("Head-office account created." if created else "Username already exists.")


if __name__ == "__main__":
    main()
