"""Optional email alerts. Run inside the library service, using configured SMTP."""
import logging
import os
import smtplib
import ssl
import time
from email.message import EmailMessage

def deliver(msg):
    with smtplib.SMTP(os.environ["LIB_SMTP_HOST"],int(os.getenv("LIB_SMTP_PORT","587")),timeout=10) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if os.getenv("LIB_SMTP_USER"):
            smtp.login(os.environ["LIB_SMTP_USER"],os.environ["LIB_SMTP_PASSWORD"])
        smtp.send_message(msg)

def tick(repo):
    with repo.session() as (_,cur):
        cur.execute("""SELECT 'book',l.loan_id,l.due_on,DATEDIFF(l.due_on,CURRENT_DATE),m.email,b.title
            FROM book_loans l JOIN members m ON m.registration_id=l.registration_id
            JOIN book_copies b ON b.copy_id=l.copy_id
            WHERE l.returned_on IS NULL AND l.due_on BETWEEN CURRENT_DATE AND CURRENT_DATE+INTERVAL 2 DAY
            UNION ALL
            SELECT 'membership',registration_id,DATE_ADD(DATE(registration_date),INTERVAL membership_duration MONTH),
            DATEDIFF(DATE_ADD(DATE(registration_date),INTERVAL membership_duration MONTH),CURRENT_DATE),
            email,'Your library membership' FROM members
            WHERE DATE_ADD(DATE(registration_date),INTERVAL membership_duration MONTH)
            BETWEEN CURRENT_DATE AND CURRENT_DATE+INTERVAL 10 DAY""")
        pending=cur.fetchall()
    for kind,identifier,due,days,email,label in pending:
        key=f"{kind}:{identifier}:{due}:{'today' if days==0 else 'advance'}"
        try:
            with repo.session() as (_,cur):
                cur.execute("INSERT IGNORE INTO portal_events VALUES (%s,NOW())",(key,))
                if not cur.rowcount:continue
                if kind=="book":
                    cur.execute("SELECT 1 FROM book_loans WHERE loan_id=%s AND due_on=%s AND returned_on IS NULL",(identifier,due))
                    if not cur.fetchone():continue
                msg=EmailMessage()
                msg["Subject"]="Book return reminder" if kind=="book" else "Library membership expiry reminder"
                msg["From"]=os.environ["LIB_MAIL_FROM"];msg["To"]=email
                msg.set_content(f"{label}: {'due' if kind=='book' else 'expires'} {due}. Visit your library account or contact the librarian.")
                deliver(msg)
        except Exception as exc:
            logging.warning("Mail reminder %s failed (%s); will retry.",key,type(exc).__name__)

def run(repo):
    while True:
        try:tick(repo)
        except Exception as exc:logging.warning("Reminder check failed: %s",type(exc).__name__)
        time.sleep(60)

