"""Production scheduler, actual model execution and restart/migration regressions."""
from contextlib import closing
from io import BytesIO
import sqlite3
from shutil import rmtree
from time import monotonic, sleep
from threading import Event
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image

from backend.config import PROJECT, Settings
from backend.database import Database, copy_database
from backend.main import create_app
from backend.production import validation_demo
from backend.security import add_user
from backend.services import inspect

ROOT = "/api/v1/production"


class ProductionTests(unittest.TestCase):
    def runtime(self):
        path=PROJECT/"runtime"/("production-test-"+uuid4().hex)
        path.mkdir()
        self.addCleanup(rmtree,path)
        return path

    def test_migration_rollback_restore_and_idempotence(self):
        directory=self.runtime()
        db=Database(directory/"test.sqlite3")
        self.addCleanup(db.engine.dispose)
        with patch.object(Database,"apply_production_schema",side_effect=RuntimeError("migration rollback")):
            with self.assertRaisesRegex(RuntimeError,"migration rollback"):
                db.initialize()
        with closing(sqlite3.connect(db.path)) as conn:
            self.assertEqual(conn.execute("SELECT version FROM schema_extensions").fetchall(),[(2,)])
        pre=next(directory.glob("*.pre-phase11-*.sqlite3"))
        restored=directory/"restore.sqlite3"
        copy_database(pre,restored)
        with closing(sqlite3.connect(restored)) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone(),("ok",))
        db.initialize()
        db.initialize()
        self.assertEqual(len(list(directory.glob("*.pre-phase11-*.sqlite3"))),2)
        with closing(sqlite3.connect(db.path)) as conn:
            self.assertEqual(conn.execute("SELECT version FROM schema_extensions ORDER BY version").fetchall(),[(2,),(3,)])

    def auth(self, client, name, role):
        secret=uuid4().hex
        with client.app.state.db.transaction() as session:
            add_user(session,name,secret,role)
        return {"Authorization":"Bearer "+client.post("/api/v1/auth/login",
                    json={"username":name,"password":secret}).json()["access_token"]}

    def wait(self,client,key,headers,status,timeout=20):
        deadline=monotonic()+timeout
        while monotonic()<deadline:
            row=client.get(ROOT+"/"+key,headers=headers).json()
            if row["status"]==status:
                return row
            sleep(.15)
        self.fail(f"Expected {status}, observed {row['status']}")

    def test_actual_queue_controls_stats_exports_and_authorisation(self):
        runtime=self.runtime()
        with TestClient(create_app(Settings(runtime=runtime))) as client:
            operator=self.auth(client,"line-operator","OPERATOR")
            viewer=self.auth(client,"line-viewer","VIEWER")
            other=self.auth(client,"other-operator","OPERATOR")
            self.assertEqual(client.post(ROOT,json={"rate":120}).status_code,401)
            self.assertEqual(client.post(ROOT,json={"rate":120},headers=viewer).status_code,403)
            self.assertEqual(client.post(ROOT,json={"rate":121},headers=operator).status_code,422)
            identifier=client.post(ROOT,json={"rate":120},headers=operator).json()["id"]
            base=ROOT+"/"+identifier
            self.assertEqual(client.get(base,headers=other).status_code,404)
            self.assertEqual(client.post(base+"/control/start",headers=operator).status_code,409)
            self.assertEqual(client.post(base+"/control/resume",headers=operator).status_code,409)
            oversized=[("images",("many.jpg",b"x","image/jpeg"))]*9
            self.assertEqual(client.post(base+"/inputs",headers=operator,files=oversized).status_code,422)
            names=validation_demo()
            sample=next(row for row in names if row[0]=="T1-D12-032.jpg")
            with Image.open(BytesIO(sample[1])) as source:
                png=BytesIO()
                source.save(png,format="PNG")
            batch=[("images",("broken.jpg",b"bad","image/jpeg")),
                   ("images",("fabric.png",png.getvalue(),"image/png"))]
            self.assertEqual(client.post(base+"/inputs",headers=operator,files=batch).json()["queued"],2)
            self.assertEqual(client.get(base+"/preview/2",headers=operator).headers["content-type"],"image/png")
            self.assertEqual(client.get(base+"/preview/2",headers=other).status_code,404)
            self.assertEqual(client.post(base+"/control/start",headers=operator).status_code,200)
            self.assertEqual(client.post(base+"/control/start",headers=operator).status_code,409)
            result=self.wait(client,identifier,operator,"COMPLETED")
            self.assertEqual(result["counts"],{"PASS":0,"REJECT":1,"HOLD":1})
            self.assertEqual((result["processed"],result["remaining"],result["review"]),(2,0,2))
            self.assertEqual(len({row["id"] for row in result["items"]}),2)
            self.assertIn("INSPECTED",{row["kind"] for row in result["events"]})
            rejected=result["items"][1]
            self.assertTrue(rejected["localisation_available"])
            self.assertEqual(client.get(rejected["overlay"],headers=operator).status_code,200)
            self.assertEqual(client.get(rejected["overlay"],headers=viewer).status_code,404)
            self.assertIn(rejected["id"],client.get(base+"/export",headers=operator).text)
            self.assertIn("actual_ipm",client.get(base+"/export?kind=summary",headers=operator).text)
            self.assertEqual(client.get(base+"/preview/2",headers=operator).status_code,404)

    def test_stop_finishes_claimed_item_only(self):
        runtime=self.runtime()
        began, release=Event(), Event()

        def delay(*args, **kwargs):
            began.set()
            if not release.wait(15):
                raise RuntimeError("Test inspection gate did not open")
            return inspect(*args, **kwargs)

        with TestClient(create_app(Settings(runtime=runtime))) as client:
            headers=self.auth(client,"stop-operator","OPERATOR")
            key=client.post(ROOT,json={"rate":120},headers=headers).json()["id"]
            base=ROOT+"/"+key
            files=[("images",(name,b"corrupt","image/jpeg")) for name in ("a.jpg","b.jpg")]
            client.post(base+"/inputs",headers=headers,files=files).raise_for_status()
            with patch("backend.production.inspect",side_effect=delay):
                try:
                    client.post(base+"/control/start",headers=headers).raise_for_status()
                    self.assertTrue(began.wait(15))
                    self.assertEqual(client.post(base+"/control/stop",headers=headers).json()["status"],"STOPPING")
                    self.assertEqual(client.get(base,headers=headers).json()["processed"],0)
                finally:
                    release.set()
                row=self.wait(client,key,headers,"COMPLETED")
            self.assertEqual((row["processed"],row["skipped"],row["counts"]["HOLD"]),(1,1,1))

    def test_claim_restart_preserves_linked_results_and_marks_remaining(self):
        runtime=self.runtime()
        with TestClient(create_app(Settings(runtime=runtime))) as client:
            headers=self.auth(client,"recover-op","OPERATOR")
            key=client.post(ROOT,json={"rate":1,"repeat":True},headers=headers).json()["id"]
            base=ROOT+"/"+key
            images=[("images",("one.jpg",b"corrupt","image/jpeg")),("images",("two.jpg",b"corrupt","image/jpeg"))]
            client.post(base+"/inputs",headers=headers,files=images).raise_for_status()
            client.post(base+"/control/start",headers=headers).raise_for_status()
            deadline=monotonic()+15
            while monotonic()<deadline and not client.get(base,headers=headers).json()["processed"]:
                sleep(.12)
            client.post(base+"/control/pause",headers=headers).raise_for_status()
            paused=self.wait(client,key,headers,"PAUSED")
            self.assertEqual((paused["planned"],paused["processed"]),(6,1))
            client.post(base+"/control/resume",headers=headers).raise_for_status()
            linked=paused["items"][0]["id"]
        with TestClient(create_app(Settings(runtime=runtime))) as client:
            result=client.get(base,headers=headers).json()
            self.assertEqual((result["status"],result["processed"],result["skipped"]),("INTERRUPTED",1,5))
            self.assertEqual(result["items"][0]["id"],linked)
            self.assertEqual(client.post(base+"/control/resume",headers=headers).status_code,409)
            self.assertIsNotNone(result["failure"])


