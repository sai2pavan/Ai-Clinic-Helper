from app.config import ROOT
from app.db import connect


def main():
    sql = (ROOT / "schema.sql").read_text(encoding="utf-8")
    with connect() as db:
        db.execute(sql)
    print("Clinic schema applied.")


if __name__ == "__main__":
    main()
