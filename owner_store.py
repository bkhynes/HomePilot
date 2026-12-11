import os, hmac
import psycopg

def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5, sslmode="require")

def owner_subject():
    with connect() as conn:
        row=conn.execute("SELECT google_sub FROM homepilot_owner WHERE singleton=true").fetchone()
        return row[0] if row else None

def bootstrap_configured():
    return len(os.environ.get("OWNER_BOOTSTRAP_TOKEN","")) >= 32

def claim_owner(subject, token):
    if not isinstance(subject,str) or not subject:
        return False
    expected=os.environ.get("OWNER_BOOTSTRAP_TOKEN","")
    if not bootstrap_configured() or not isinstance(token,str) or not hmac.compare_digest(expected.encode(),token.encode()):
        return False
    with connect() as conn:
        row=conn.execute("INSERT INTO homepilot_owner (singleton, google_sub) VALUES (true, %s) ON CONFLICT (singleton) DO NOTHING RETURNING google_sub",(subject,)).fetchone()
        return row is not None

def is_owner(subject):
    return bool(subject and owner_subject()==subject)
