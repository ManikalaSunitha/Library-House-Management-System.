"""Portal accounts and opaque eight-hour sessions."""
import hashlib
import hmac
import os
import secrets
from domain import RequestError, registration_id

class SignedOut(RequestError):
    pass

def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)

def token_hash(token):
    return hashlib.sha256(token.encode()).digest()

def set_password(cur, member, password, temporary):
    salt = secrets.token_bytes(16)
    digest = derive(password, salt)
    cur.execute("""INSERT INTO portal_accounts(registration_id,salt,password_hash,first_login)
        VALUES(%s,%s,%s,%s) ON DUPLICATE KEY UPDATE salt=%s,password_hash=%s,first_login=%s""",
        (member,salt,digest,temporary,salt,digest,temporary))
    cur.execute("DELETE FROM portal_sessions WHERE registration_id=%s",(member,))

def session(cur, role, member):
    token = secrets.token_urlsafe(32)
    cur.execute("DELETE FROM portal_sessions WHERE expires_at<=NOW()")
    cur.execute("""INSERT INTO portal_sessions VALUES (%s,%s,%s,NOW()+INTERVAL 8 HOUR)""",
                (token_hash(token),role,member))
    return token

def login(cur, form):
    password = form.get("password","")
    if not isinstance(password,str) or not 1 <= len(password) <= 256:
        raise RequestError("Check your sign-in details.")
    role = form.get("role")
    member = None
    if role == "student":
        member = registration_id(form)
        cur.execute("SELECT salt,password_hash FROM portal_accounts WHERE registration_id=%s FOR UPDATE",(member,))
        row = cur.fetchone()
        valid = hmac.compare_digest(derive(password,bytes(row[0]) if row else bytes(16)), bytes(row[1]) if row else bytes(32))
    elif role == "librarian":
        expected = os.environ.get("LIB_STAFF_PASSWORD","")
        valid = bool(expected) and hmac.compare_digest(password.encode(),expected.encode())
    else:
        valid = False
    if not valid:
        raise RequestError("Check your sign-in details. Students need the credentials issued by the librarian.")
    return {"ticket":session(cur,role,member)}

def identity(cur, token):
    if not isinstance(token,str) or not token:
        raise SignedOut("Please sign in.")
    cur.execute("""SELECT s.role,s.registration_id,COALESCE(a.first_login,0) FROM portal_sessions s
        LEFT JOIN portal_accounts a ON a.registration_id=s.registration_id
        WHERE s.token_hash=%s AND s.expires_at>NOW()""",(token_hash(token),))
    row=cur.fetchone()
    if not row:
        raise SignedOut("Your session has ended. Please sign in again.")
    return row

