"""Optional integration test against a dedicated MySQL test schema."""
import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from domain import RequestError
from portal import handle
from storage import Repository

@unittest.skipUnless(os.getenv("LIB_TEST_MYSQL")=="1","Enable the isolated MySQL test schema")
class LivePortal(unittest.TestCase):
    def test_student_librarian_workflow(self):
        self.assertEqual(os.getenv("LIB_DB_NAME"),"online_library_test")
        repo=Repository()
        suffix=secrets.token_hex(8)
        sid="TEST"+suffix
        def call(action,form,ticket=""):
            with repo.session() as (_,cur):return handle(cur,action,form,ticket)
        form=dict(student_id=sid,full_name="Test Student",address="Demo Lane",contact_number="09876543210",
                  email=suffix+"@example.org",password="Example-password-"+suffix,membership_duration="6")
        pending=call("signup",form)["request_code"]
        with repo.session() as (_,cur):
            cur.execute("INSERT INTO admission_roster VALUES(%s,%s)",(sid,form["full_name"]))
        with patch.dict(os.environ,{"LIB_STAFF_PASSWORD":"test-desk-password"}):
            staff=call("login",dict(role="librarian",password="test-desk-password"))["ticket"]
        reg=call("approve",dict(request_code=pending),staff)["registration_number"]
        self.assertEqual(call("request_status",dict(request_code=pending,password=form["password"]))["registration_number"],reg)
        user=call("login",dict(role="student",registration_number=reg,password=form["password"]))["ticket"]
        mid=int(reg[3:])
        self.assertEqual(call("overview",{"member":mid+999},user)["profile"]["student_id"],sid)
        with self.assertRaises(RequestError):call("borrow",{"item":1},user)
        with repo.session() as (_,cur):
            cur.execute("INSERT INTO book_copies(title,author) VALUES('Live test book','Demo author')")
            copy=cur.lastrowid
        call("borrow",dict(member=mid,item=copy),staff)
        account=call("overview",{},user)
        self.assertEqual(account["open"][0]["days_left"],10)
        loan=account["open"][0]["loan_id"]
        call("renew",dict(member=mid,item=loan),staff)
        self.assertEqual(call("overview",{},user)["open"][0]["days_left"],20)
        call("return",dict(member=mid,item=loan),staff)
        self.assertEqual(call("overview",{},user)["open"],[])
        self.assertTrue(call("history",{},user)["items"][0]["returned_on"])

