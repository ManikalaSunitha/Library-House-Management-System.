"""Student self-service recovery for the portal's single TCP service process."""
import hashlib
import hmac
import logging
import os
import secrets
import time
from dataclasses import dataclass
from email.message import EmailMessage
from queue import Full, Queue
from accounts import set_password
from domain import RequestError, email_address, registration_id
from mailer import deliver

TTL = 600
NOTICE = "If the details match a student account, a reset code will arrive at the registered email. Check your inbox and spam folder."
INVALID = "This code is incorrect or expired. Check the details or request a new code."
outbox = Queue(maxsize=50)
key = secrets.token_bytes(32)

@dataclass
class Challenge:
    proof: bytes
    email: str
    prior_hash: bytes
    issued: float
    attempts: int = 5

# Only the serial TCP request handler accesses these maps. Restarting expires all codes.
challenges = {}
sent = {}

def proof(member, code):
    return hmac.digest(key, f"{member}:{code}".encode(), hashlib.sha256)

def deliver_codes():
    while True:
        expires, msg = outbox.get()
        try:
            if time.monotonic() < expires:
                deliver(msg)
        except Exception as exc:
            logging.warning("Password reset email delivery failed (%s). Check SMTP settings.",type(exc).__name__)
        finally:
            outbox.task_done()

def request_reset(cur, form):
    if not os.getenv("LIB_SMTP_HOST") or not os.getenv("LIB_MAIL_FROM"):
        raise RequestError("Email recovery is unavailable. Ask the library to enable its outgoing mail service.")
    member, email = registration_id(form), email_address(form)
    now = time.monotonic()
    for mid, challenge in list(challenges.items()):
        if now >= challenge.issued + TTL:
            del challenges[mid]
    for mid, times in list(sent.items()):
        remaining = [at for at in times if now-at < TTL]
        if remaining: sent[mid] = remaining
        else: del sent[mid]
    cur.execute("""SELECT m.email,a.password_hash FROM members m JOIN portal_accounts a
        ON a.registration_id=m.registration_id WHERE m.registration_id=%s AND LOWER(m.email)=%s""",(member,email))
    row = cur.fetchone()
    times = sent.get(member, [])
    if row and (not times or now-times[-1] >= 60) and len(times)<3:
        code = f"{secrets.randbelow(100000000):08d}"
        msg = EmailMessage()
        msg["From"] = os.environ["LIB_MAIL_FROM"]
        msg["To"] = row[0]
        msg["Subject"] = "Library House student password reset"
        msg.set_content(f"Your password reset code for LIB{member:05d} is {code}. It expires in 10 minutes. If you did not request a reset, ignore this message.")
        try:
            outbox.put_nowait((now+TTL,msg))
        except Full:
            logging.warning("Password recovery mail queue is full.")
        else:
            challenges[member] = Challenge(proof(member,code),row[0].lower(),bytes(row[1]),now)
            sent[member] = times + [now]
    return {"message":NOTICE}

def complete_reset(cur, form):
    member = registration_id(form)
    password = form.get("password","")
    if not isinstance(password,str) or not 10<=len(password)<=128:
        raise RequestError("Choose a new password with 10–128 characters.")
    challenge = challenges.get(member)
    if not challenge or time.monotonic() >= challenge.issued+TTL:
        challenges.pop(member,None)
        raise RequestError(INVALID)
    code = form.get("code","")
    if not isinstance(code,str) or not hmac.compare_digest(proof(member,code.strip()),challenge.proof):
        challenge.attempts -= 1
        if not challenge.attempts: del challenges[member]
        raise RequestError(INVALID)
    del challenges[member]
    cur.execute("""SELECT m.email,a.password_hash FROM portal_accounts a JOIN members m
        ON m.registration_id=a.registration_id WHERE a.registration_id=%s FOR UPDATE""",(member,))
    row = cur.fetchone()
    if not row or row[0].lower()!=challenge.email or not hmac.compare_digest(bytes(row[1]),challenge.prior_hash):
        raise RequestError(INVALID)
    set_password(cur,member,password,False)
    return {"message":"Password reset. Sign in with your new password."}

