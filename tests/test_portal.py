import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
import portal
import admissions
from domain import RequestError, membership_details

class PortalRules(unittest.TestCase):
    def setUp(self):
        self.form=dict(student_id="demo1001",full_name="Mira Rao",address="12 Library Lane",
                       contact_number="09876543210",email="mira@example.org",membership_duration="6",
                       password="ReaderPassword123")
        self.cur=Mock()
    def test_admission_name_and_id(self):
        self.assertTrue(admissions.same_name(" Mira   RAO","Mira Rao"))
        self.assertFalse(admissions.same_name("Mira Rao","Mira Sen"))
        self.assertEqual(admissions.student_id(self.form),"DEMO1001")
    def test_match_issues_registration(self):
        with patch("admissions.roster_match",return_value=True),patch("admissions.issue",return_value=23) as issue:
            self.assertEqual(admissions.signup(self.cur,self.form)["registration_number"],"LIB00023")
            self.assertNotEqual(issue.call_args.args[-1],self.form["password"])
    def test_mismatch_creates_pending_only(self):
        with patch("admissions.roster_match",return_value=False),patch("admissions.issue") as issue:
            r=admissions.signup(self.cur,self.form)
            self.assertTrue(r["request_code"].startswith("REQ-"))
            self.assertNotIn("registration_number",r)
            issue.assert_not_called()
    def test_student_read_only(self):
        with patch("portal.identity",return_value=("student",1,False)):
            for action in ("borrow","renew","return","edit","directory","ledger","approve","access"):
                with self.subTest(action=action),self.assertRaises(RequestError):
                    portal.handle(self.cur,action,{"member":2},"session")
    def test_student_cannot_select_another_member(self):
        self.cur.fetchone.return_value=(date.today(),)
        with patch("portal.identity",return_value=("student",1,False)),patch("portal.overview") as read:
            portal.handle(self.cur,"overview",{"member":99},"session")
            read.assert_called_once_with(self.cur,1,date.today())
    def test_lookup_requires_two_identifiers(self):
        with self.assertRaises(RequestError):portal.find_member(self.cur,{"email":"mira@example.org"})
    def test_expiry_calendar(self):
        info=membership_details((1,"Mira",6,"2023-08-31"),date(2024,2,29))
        self.assertEqual(info["expires"],"2024-02-29")
        self.assertEqual(info["membership_status"],"Expired")

