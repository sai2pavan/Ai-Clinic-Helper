from secrets import token_urlsafe

from app.auth import passwords
from app.config import required
from app.db import connect
from app.knowledge import save_knowledge
from scripts.create_head_office import main as create_head_office


def add_once(db, branch_id, title, body):
    exists = db.execute("SELECT id FROM knowledge WHERE branch_id IS NOT DISTINCT FROM %s AND title=%s",
                        (branch_id, title)).fetchone()
    if not exists:
        save_knowledge(branch_id, title, body, connection=db)


def main():
    create_head_office()
    clinics = [
        ("Hyderabad", "040-5550-0101", "9 AM to 5 PM", 500, "HYDERABAD_PASSWORD"),
        ("Chennai", "044-5550-0102", "10 AM to 7 PM", 650, "CHENNAI_PASSWORD"),
    ]
    with connect() as db:
        # Only one seed run can create the demo rows at a time.
        db.execute("SELECT pg_advisory_xact_lock(719203)")
        for city, phone, hours, price, setting in clinics:
            username = "demo-" + city.lower()
            user = db.execute("SELECT b.branch_id,b.name FROM users u JOIN branches b USING(branch_id) WHERE u.username=%s",
                              (username,)).fetchone()
            if user and user["name"] != city:
                raise ValueError(f"Demo username already belongs to a different branch: {username}")
            if user:
                branch_id = user["branch_id"]
            else:
                branch_id = db.execute("INSERT INTO branches(name,phone,chat_token) VALUES (%s,%s,%s) RETURNING branch_id",
                                       (city,phone,token_urlsafe(32))).fetchone()["branch_id"]
                db.execute("INSERT INTO users(branch_id,username,role,password_hash) VALUES (%s,%s,'branch_admin',%s)",
                           (branch_id,username,passwords.hash(required(setting))))
            add_once(db, branch_id, "Clinic hours and consultation fee",
                     f"The {city} clinic opens daily from {hours}. A general consultation costs INR {price}.")
        add_once(db, None, "Insurance documents", "Please bring your insurance card and a photo ID for insurance verification.")
    print("Demo branches, logins and knowledge are ready.")


if __name__ == "__main__":
    main()
