import argparse
import getpass
import logging
import os
import socketserver
import threading
import time
from accounts import SignedOut
from domain import RequestError
from portal import handle
from protocol import receive, send, REPLY_LIMIT
from mailer import run
from recovery import deliver_codes
from storage import Repository

class Handler(socketserver.StreamRequestHandler):
    timeout=8
    def handle(self):
        try:
            payload=receive(self.rfile)
            form=payload.get("form",{})
            if not isinstance(form,dict):raise RequestError("Invalid form.")
            action=payload.get("action")
            if action=="login":
                key=(str(form.get("role","")),str(form.get("registration_number","")).strip().upper())
                now=time.monotonic()
                self.server.failures={k:v for k,v in self.server.failures.items() if now-v[0]<300}
                start,count=self.server.failures.get(key,(now,0))
                if count>=8:raise RequestError("Too many attempts. Try again in five minutes.")
            with self.server.repo.session() as (_,cur):
                try: result=handle(cur,action,form,payload.get("ticket",""))
                except RequestError:
                    if action=="login":self.server.failures[key]=(start,count+1)
                    raise
            if action=="login":self.server.failures.pop(key,None)
            answer={"ok":True,"result":result}
        except SignedOut as exc:answer={"ok":False,"expired":True,"error":str(exc)}
        except RequestError as exc:answer={"ok":False,"error":str(exc)}
        except Exception as exc:
            if getattr(exc,"sqlstate",None)=="45000":msg=exc.msg
            elif getattr(exc,"errno",None)==1062:msg="This email or copy is already in use."
            else:
                logging.error("Library service error: %s",type(exc).__name__)
                msg="The request could not be completed. Check the database and refresh your account."
            answer={"ok":False,"error":msg}
        try:send(self.request,answer,REPLY_LIMIT)
        except OSError:pass

class Service(socketserver.TCPServer):
    allow_reuse_address=True

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=5000);args=parser.parse_args()
    if not os.getenv("LIB_DB_USER"):os.environ["LIB_DB_USER"]=input("MySQL user [library_app]: ").strip() or "library_app"
    if not os.getenv("LIB_DB_PASSWORD"):os.environ["LIB_DB_PASSWORD"]=getpass.getpass("MySQL password: ")
    if not os.getenv("LIB_STAFF_PASSWORD"):
        os.environ["LIB_STAFF_PASSWORD"]=getpass.getpass("Choose the librarian sign-in password for this run: ")
    if not os.environ["LIB_STAFF_PASSWORD"]:raise SystemExit("A librarian password is required.")
    repo=Repository()
    try:
        with repo.session() as (_,cur):
            for table in ("members","v_library_loans","portal_accounts","portal_sessions","portal_events","admission_roster","sample_inventory"):
                cur.execute("SELECT 1 FROM "+table+" LIMIT 1");cur.fetchall()
        with Service(("127.0.0.1",args.port),Handler) as service:
            service.repo=repo;service.failures={}
            if os.getenv("LIB_SMTP_HOST") and os.getenv("LIB_MAIL_FROM"):
                threading.Thread(target=deliver_codes,daemon=True).start()
                threading.Thread(target=run,args=(repo,),daemon=True).start()
            print(f"MySQL library service ready on port {args.port}. Start client.py in a second terminal.",flush=True)
            service.serve_forever()
    except KeyboardInterrupt:pass
    except ModuleNotFoundError:raise SystemExit("From app run: py -m pip install -r ../requirements-mysql.txt")
    except Exception as exc:raise SystemExit(f"Startup failed ({type(exc).__name__}, {getattr(exc,'errno','')}). Check MySQL, grants, migration scripts and port.")

