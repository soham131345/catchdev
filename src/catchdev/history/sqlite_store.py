"""Transactional SQLite history for a single team runner. Raw logs remain external."""
from __future__ import annotations
import json,sqlite3,uuid
from datetime import datetime,timezone,timedelta
from importlib.resources import files
from pathlib import Path
from typing import Any
from ..ai.artifacts import digest

def now(): return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
class SQLiteStore:
    def __init__(self,path: str|Path):
        self.path=Path(path); self.path = self.path / "history.db" if self.path.suffix == "" or self.path.is_dir() else self.path; self.path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.path); self.db.row_factory=sqlite3.Row; self.db.execute("PRAGMA foreign_keys=ON"); self.migrate()
    def close(self): self.db.close()
    def migrate(self):
        sql=files("catchdev.history.migrations").joinpath("001.sql").read_text(); self.db.executescript(sql); self.db.commit()
    def add_run(self,evidence: dict[str,Any]) -> str:
        with self.db:
            self.db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",(evidence["run_id"],evidence["repository"].get("name",""),evidence["revisions"].get("base_commit"),evidence["revisions"].get("head_commit"),evidence["created_at"],evidence["verdict"],evidence["exit_code"],evidence["evidence_digest"],digest(evidence["policy"]),json.dumps(evidence,sort_keys=True),"active"))
            for c in evidence["checks"]:
                outcomes={s["state"] for s in c["states"]}; outcome=next((x for x in ["NEW","CHANGED","UNKNOWN","INFRA","FLAKY","PRE_EXISTING","PASS"] if x in outcomes),"PASS")
                self.db.execute("INSERT INTO checks VALUES(?,?,?,?,?)",(evidence["run_id"],c["check_id"],c["runner"],c["mode"],outcome))
                for s in c["states"]: self.db.execute("INSERT INTO observations(run_id,check_id,subject,fingerprint,outcome,message,created_at) VALUES(?,?,?,?,?,?,?)",(evidence["run_id"],c["check_id"],s["subject"],s.get("fingerprint",""),s["state"],s.get("message",""),evidence["created_at"]))
                for a in c.get("attempts",[]): self.db.execute("INSERT INTO attempts(run_id,check_id,side,number,exit_code,error,stdout_digest,stderr_digest,stdout_location,stderr_location) VALUES(?,?,?,?,?,?,?,?,?,?)",(evidence["run_id"],c["check_id"],a["side"],a["number"],a.get("exit_code"),a.get("error",""),a.get("stdout_sha256",""),a.get("stderr_sha256",""),a.get("stdout_artifact",""),a.get("stderr_artifact","")))
        return evidence["run_id"]
    def list_runs(self,repository: str|None=None,revision: str|None=None,check: str|None=None,outcome: str|None=None,since: str|None=None,limit: int=50) -> list[dict]:
        clauses=[]; values=[]
        for column,value in [("r.repository",repository),("r.head_commit",revision),("c.check_id",check),("c.outcome",outcome)]:
            if value: clauses.append(column+"=?"); values.append(value)
        if since: clauses.append("r.created_at>=?"); values.append(since)
        sql="SELECT r.* FROM runs r"+(" JOIN checks c ON c.run_id=r.run_id" if check or outcome else "")+(" WHERE "+" AND ".join(clauses) if clauses else "")+" GROUP BY r.run_id ORDER BY r.created_at DESC LIMIT ?"; values.append(limit)
        return [dict(r) for r in self.db.execute(sql,values)]
    def show(self,run_id: str) -> dict:
        row=self.db.execute("SELECT evidence_json FROM runs WHERE run_id=?",(run_id,)).fetchone()
        if not row: raise KeyError(run_id)
        return json.loads(row[0])
    def compare(self,left: str,right: str) -> dict:
        a,b=self.show(left),self.show(right)
        def states(e): return {(c["check_id"],s["subject"]):s["state"] for c in e["checks"] for s in c["states"]}
        x,y=states(a),states(b); keys=set(x)|set(y)
        return {"left":left,"right":right,"changes":[{"check":k[0],"subject":k[1],"from":x.get(k),"to":y.get(k)} for k in sorted(keys) if x.get(k)!=y.get(k)]}
    def recurrent(self,minimum: int=2) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT fingerprint,check_id,subject,outcome,COUNT(*) runs FROM observations WHERE fingerprint!='' GROUP BY fingerprint,check_id,subject,outcome HAVING COUNT(*)>=? ORDER BY runs DESC",(minimum,))]
    def unknown_causes(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT check_id,subject,message,COUNT(*) count FROM observations WHERE outcome IN ('UNKNOWN','INFRA') GROUP BY check_id,subject,message ORDER BY count DESC")]
    def approve_exception(self,repository: str,check_id: str,reason: str,expires: str,requester: str,approver: str,fingerprint: str="*",scope: str="*",max_revisions: int|None=None,exception_id: str|None=None) -> str:
        datetime.fromisoformat(expires.replace("Z","+00:00")); eid=exception_id or uuid.uuid4().hex; created=now()
        with self.db:
            self.db.execute("INSERT INTO exceptions(exception_id,repository,check_id,fingerprint,scope,reason,requester,approver,created_at,expires_at,max_revisions) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(eid,repository,check_id,fingerprint,scope,reason,requester,approver,created,expires,max_revisions))
            self.db.execute("INSERT INTO audit_events(event_type,exception_id,actor,created_at,details_json) VALUES('APPROVED',?,?,?,?)",(eid,approver,created,json.dumps({"reason":reason,"expires_at":expires})))
        return eid
    def revoke_exception(self,eid: str,actor: str,reason: str):
        with self.db:
            cur=self.db.execute("UPDATE exceptions SET revoked_at=? WHERE exception_id=? AND revoked_at IS NULL",(now(),eid))
            if not cur.rowcount: raise KeyError(eid)
            self.db.execute("INSERT INTO audit_events VALUES(NULL,'REVOKED',?,?,?,?)",(eid,actor,now(),json.dumps({"reason":reason})))
    def open_exceptions(self,at: str|None=None) -> list[dict]:
        at=at or now(); return [dict(r) for r in self.db.execute("SELECT * FROM exceptions WHERE revoked_at IS NULL AND expires_at>? AND (max_revisions IS NULL OR revision_count<max_revisions) ORDER BY expires_at",(at,))]
    def audit(self,eid: str) -> list[dict]: return [dict(r) for r in self.db.execute("SELECT * FROM audit_events WHERE exception_id=? ORDER BY id",(eid,))]
    def retention(self,before: str) -> int:
        with self.db:
            rows=self.db.execute("UPDATE runs SET retention_state='expired' WHERE created_at<? AND retention_state='active' RETURNING run_id",(before,)).fetchall()
            self.db.execute("DELETE FROM runs WHERE created_at<?",(before,))
        return len(rows)
