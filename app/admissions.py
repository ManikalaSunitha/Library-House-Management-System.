import hmac
import re
import secrets
from accounts import derive
from domain import RequestError, clean_text, member_values

def student_id(form):
    sid=clean_text(form,"student_id",40).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._/-]*",sid):
        raise RequestError("Enter your admission student ID.")
    return sid

def same_name(left,right):
    return " ".join(left.split()).casefold()==" ".join(right.split()).casefold()

def roster_match(cur,sid,name):
    cur.execute("SELECT student_name FROM admission_roster WHERE student_id=%s",(sid,))
    row=cur.fetchone()
    return bool(row and same_name(row[0],name))

def issue(cur,sid,values,salt,digest):
    cur.execute("SELECT registration_id FROM member_admissions WHERE student_id=%s",(sid,))
    if cur.fetchone():raise RequestError("This admission already has a membership. Contact the librarian.")
    cur.execute("""INSERT INTO members(full_name,address,contact_number,email,membership_duration)
                VALUES(%s,%s,%s,%s,%s)""",values)
    mid=cur.lastrowid
    cur.execute("INSERT INTO member_admissions VALUES(%s,%s)",(mid,sid))
    cur.execute("INSERT INTO portal_accounts VALUES(%s,%s,%s,FALSE)",(mid,salt,digest))
    return mid

def signup(cur,form):
    sid=student_id(form)
    try:months=int(form.get("membership_duration",0))
    except (TypeError,ValueError):raise RequestError("Choose a membership plan.")
    values=member_values({**form,"membership_duration":months})
    password=form.get("password","")
    if not isinstance(password,str) or not 10<=len(password)<=128:raise RequestError("Choose a password with 10–128 characters.")
    salt=secrets.token_bytes(16);digest=derive(password,salt)
    if roster_match(cur,sid,values[0]):
        mid=issue(cur,sid,values,salt,digest)
        return {"registration_number":f"LIB{mid:05d}"}
    code="REQ-"+secrets.token_hex(10).upper()
    cur.execute("""INSERT INTO registration_requests(request_code,student_id,full_name,address,contact_number,
                email,membership_duration,salt,password_hash) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (code,sid,*values,salt,digest))
    return {"request_code":code}

def pending_status(cur,form):
    code=clean_text(form,"request_code",24).upper()
    password=form.get("password","")
    if not isinstance(password,str) or not 1<=len(password)<=128:raise RequestError("Check your request details.")
    cur.execute("SELECT salt,password_hash,registration_id FROM registration_requests WHERE request_code=%s",(code,))
    row=cur.fetchone()
    if not hmac.compare_digest(derive(password,bytes(row[0]) if row else bytes(16)),bytes(row[1]) if row else bytes(32)):
        raise RequestError("Check the request reference and password.")
    return {"registration_number":f"LIB{row[2]:05d}" if row[2] else None}

def approve(cur,form):
    code=clean_text(form,"request_code",24).upper()
    cur.execute("""SELECT student_id,full_name,address,contact_number,email,membership_duration,
                salt,password_hash,registration_id FROM registration_requests WHERE request_code=%s FOR UPDATE""",(code,))
    row=cur.fetchone()
    if not row:raise RequestError("Request not found.")
    if row[-1]:return {"registration_number":f"LIB{row[-1]:05d}"}
    sid=student_id(form) if form.get("student_id") else row[0]
    name=clean_text(form,"full_name",100) if form.get("full_name") else row[1]
    if not roster_match(cur,sid,name):raise RequestError("ID and name must match the trusted admission roster.")
    mid=issue(cur,sid,(name,*row[2:6]),row[6],row[7])
    cur.execute("UPDATE registration_requests SET registration_id=%s WHERE request_code=%s",(mid,code))
    return {"registration_number":f"LIB{mid:05d}"}

