"""Every request is authorised by the service before reading or changing MySQL."""
import secrets
from admissions import signup, pending_status, approve, roster_match, student_id
from datetime import date
from accounts import identity, login, session, set_password, token_hash
from domain import RequestError, member_values, membership_details, registration_id, clean_text, email_address

def numeric(value, minimum=1):
    value=str(value)
    if not value.isascii() or not value.isdecimal() or len(value)>10 or not minimum<=int(value)<=2147483647:
        raise RequestError("Enter a valid numeric ID.")
    return int(value)

def rows(cur):
    labels=[col[0] for col in cur.description]
    return [dict(zip(labels,(v.isoformat() if isinstance(v,date) else v for v in row))) for row in cur.fetchall()]

def member_profile(cur, mid, today):
    cur.execute("""SELECT registration_id,full_name,membership_duration,registration_date,address,contact_number,email
                FROM members WHERE registration_id=%s""",(mid,))
    row=cur.fetchone()
    if not row: raise RequestError("Member not found.")
    profile=dict(membership_details(row[:4],today),id=mid,address=row[4],phone=row[5],email=row[6])
    cur.execute("SELECT student_id FROM member_admissions WHERE registration_id=%s",(mid,))
    linked=cur.fetchone()
    profile["student_id"]=linked[0] if linked else None
    profile["membership_days"]=(date.fromisoformat(profile["expires"])-today).days
    return profile

def loans(cur,mid,after=0,active=False):
    where=["loan_id>%s"];args=[after]
    if mid is not None: where.append("registration_id=%s");args.append(mid)
    if active: where.append("returned_on IS NULL")
    cur.execute("""SELECT loan_id,registration_id,full_name,copy_id,title,borrowed_on,due_on,renewed_on,returned_on,
        CAST(fine_rupees AS SIGNED) AS fine, DATEDIFF(due_on,CURRENT_DATE) AS days_left
        FROM v_library_loans WHERE """+" AND ".join(where)+" ORDER BY loan_id LIMIT 21",tuple(args))
    result=rows(cur)
    return {"items":result[:20],"more":len(result)>20}

def overview(cur,mid,today):
    profile=member_profile(cur,mid,today)
    cur.execute("SELECT COALESCE(SUM(fine_rupees),0) FROM v_library_loans WHERE registration_id=%s",(mid,))
    return {"profile":profile,"total_fines":int(cur.fetchone()[0]),"open":loans(cur,mid,active=True)["items"]}

def find_member(cur,form):
    fields=[];values=[]
    if form.get("registration_number"):
        fields.append("registration_id=%s");values.append(registration_id(form))
    if form.get("email"):
        fields.append("LOWER(email)=%s");values.append(email_address(form))
    if form.get("phone"):
        fields.append("contact_number=%s");values.append(clean_text(form,"phone",15))
    if len(fields)<2: raise RequestError("Enter at least two matching details.")
    cur.execute("SELECT registration_id FROM members WHERE "+" AND ".join(fields),tuple(values))
    row=cur.fetchone()
    if not row: raise RequestError("No student matches those details.")
    return row[0]

def edit_member(cur,form,today):
    try: form["membership_duration"]=int(form.get("membership_duration",""))
    except (TypeError,ValueError): raise RequestError("Choose a 6- or 12-month plan.")
    values=member_values(form)
    mid=numeric(form.get("member"))
    current=member_profile(cur,mid,today)
    if current["student_id"] and not roster_match(cur,current["student_id"],values[0]):
        raise RequestError("The student name must match their admission record.")
    cur.execute("""UPDATE members SET full_name=%s,address=%s,contact_number=%s,email=%s,membership_duration=%s
                   WHERE registration_id=%s""",(*values,mid))
    return overview(cur,mid,today)

def handle(cur,action,form,token):
    if action in ("request_reset","complete_reset"):
        from recovery import request_reset, complete_reset
        return request_reset(cur,form) if action=="request_reset" else complete_reset(cur,form)
    if action=="signup": return signup(cur,form)
    if action=="request_status": return pending_status(cur,form)
    if action=="login": return login(cur,form)
    role,owner,temporary=identity(cur,token)
    if action=="logout":
        cur.execute("DELETE FROM portal_sessions WHERE token_hash=%s",(token_hash(token),))
        return {}
    if action=="me": return {"role":role,"first_login":bool(temporary)}
    if action=="password" and role=="student":
        password=form.get("password","")
        if not isinstance(password,str) or not 10<=len(password)<=128:
            raise RequestError("Choose a password with 10–128 characters.")
        set_password(cur,owner,password,False)
        return {"ticket":session(cur,role,owner)}
    if temporary: raise RequestError("Set your own password before opening your account.")
    staff=role=="librarian"
    if not staff and action not in ("overview","history","catalogue"):
        raise RequestError("Librarian sign-in required.")
    cur.execute("SELECT CURRENT_DATE");today=cur.fetchone()[0]
    after=numeric(form.get("after",0),0)
    if action=="edit": return edit_member(cur,form,today)
    if action=="approve": return approve(cur,form)
    if action=="pending":
        cur.execute("""SELECT request_code,student_id,full_name,email,created_at FROM registration_requests
            WHERE registration_id IS NULL AND request_code>%s ORDER BY request_code LIMIT 21""",(str(form.get("cursor","")),))
        result=rows(cur);return {"items":result[:20],"more":len(result)>20}
    if action=="find": return overview(cur,find_member(cur,form),today)
    if action=="directory":
        cur.execute("""SELECT registration_id AS id,full_name,email,contact_number AS phone FROM members
                    WHERE registration_id>%s ORDER BY registration_id LIMIT 21""",(after,))
        result=rows(cur);return {"items":result[:20],"more":len(result)>20}
    if action=="ledger": return loans(cur,None,after)
    if action=="add_copy":
        cur.execute("INSERT INTO book_copies(title,author) VALUES(%s,%s)",(clean_text(form,"title",150),clean_text(form,"author",100)))
        return {"message":f"Added copy {cur.lastrowid}."}
    if action=="catalogue":
        search=str(form.get("search",""))[:150]
        cur.execute("""SELECT b.copy_id,b.title,b.author,l.loan_id IS NULL AS available FROM book_copies b
                    LEFT JOIN book_loans l ON l.open_copy=b.copy_id WHERE b.copy_id>%s
                    AND (LOCATE(%s,b.title)>0 OR LOCATE(%s,b.author)>0) ORDER BY b.copy_id LIMIT 21""",(after,search,search))
        result=rows(cur);return {"items":result[:20],"more":len(result)>20}
    mid=numeric(form.get("member")) if staff else owner
    if action=="overview": return overview(cur,mid,today)
    if action=="history": return loans(cur,mid,after)
    if action=="access":
        profile=member_profile(cur,mid,today)
        if not profile["student_id"]:
            sid=student_id(form)
            if not roster_match(cur,sid,profile["full_name"]):raise RequestError("Verify this student's admission ID and name first.")
            cur.execute("INSERT INTO member_admissions VALUES(%s,%s)",(mid,sid))
        password=secrets.token_urlsafe(15);set_password(cur,mid,password,True)
        return {"temporary":password}
    if action in ("borrow","return","renew"):
        cur.execute("SELECT registration_id FROM members WHERE registration_id=%s FOR UPDATE",(mid,))
        if not cur.fetchone(): raise RequestError("Member not found.")
        profile=member_profile(cur,mid,today)
        if action!="return" and profile["membership_status"]!="Active":
            raise RequestError("Your membership has expired. Contact the librarian.")
        cur.execute("CALL change_library_loan(%s,%s,%s,%s)",(action,mid,profile["email"],numeric(form.get("item"))))
        lid=cur.fetchone()[0]
        while cur.nextset():
            if cur.description:cur.fetchall()
        return {"message":f"Loan {lid}: "+{"borrow":"book issued.","renew":"due date extended.","return":"book returned."}[action]}
    raise RequestError("Unknown action.")

