import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from queue import Queue
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
import recovery
from domain import RequestError

class SelfServiceReset(unittest.TestCase):
    def setUp(self):
        self.cur=Mock()
        self.cur.fetchone.return_value=("member@example.org",b"a"*32)
        self.form={"registration_number":"LIB00001","email":"member@example.org","password":"My new password"}
        for patcher in (patch.dict(os.environ,{"LIB_MAIL_FROM":"library@example.org","LIB_SMTP_HOST":"smtp.example.org"}),
                        patch.object(recovery,"outbox",Queue()),patch.object(recovery,"challenges",{}),
                        patch.object(recovery,"sent",{}),patch.object(recovery.secrets,"randbelow",return_value=1234)):
            patcher.start();self.addCleanup(patcher.stop)
    def issue(self):
        return recovery.request_reset(self.cur,self.form)
    def complete(self,code="00001234"):
        return recovery.complete_reset(self.cur,{**self.form,"code":code})
    def test_email_reset_and_session_revocation(self):
        self.issue()
        _,mail=recovery.outbox.get_nowait()
        self.assertEqual(mail["To"],"member@example.org")
        self.assertIn("00001234",mail.get_content())
        self.complete()
        sql=[call.args[0] for call in self.cur.execute.call_args_list]
        self.assertTrue(any("INSERT INTO portal_accounts" in q for q in sql))
        self.assertTrue(any("DELETE FROM portal_sessions" in q for q in sql))
        with self.assertRaises(RequestError):self.complete()
    def test_generic_response_for_nonmatch(self):
        expected=self.issue()
        self.cur.fetchone.return_value=None
        self.assertEqual(self.issue(),expected)
        self.assertEqual(recovery.outbox.qsize(),1)
    def test_resend_limit(self):
        with patch.object(recovery.time,"monotonic",side_effect=[100,105,160,220,280]):
            for _ in range(5):self.issue()
        self.assertEqual(recovery.outbox.qsize(),3)
    def test_guess_limit_and_expiry(self):
        self.issue()
        for _ in range(5):
            with self.assertRaises(RequestError):self.complete("99999999")
        with self.assertRaises(RequestError):self.complete()
        recovery.sent.clear()
        with patch.object(recovery.time,"monotonic",side_effect=[100,700]):
            self.issue()
            with self.assertRaises(RequestError):self.complete()
    def test_account_changed_invalidates_code(self):
        self.issue()
        self.cur.fetchone.return_value=("new@example.org",b"a"*32)
        with self.assertRaises(RequestError):self.complete()
    def test_requires_delivery_configuration(self):
        with patch.dict(os.environ,{"LIB_SMTP_HOST":""}),self.assertRaises(RequestError):
            self.issue()

