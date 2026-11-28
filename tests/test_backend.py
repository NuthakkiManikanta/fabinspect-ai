"""Isolated backend acceptance and defensive regression tests."""
from concurrent.futures import ThreadPoolExecutor
import csv
from io import BytesIO, StringIO
from pathlib import Path
from shutil import rmtree
from time import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from ai_engine.inference.inspection import AVAILABLE_MODELS, validation_samples
from backend.config import PROJECT, Settings
from backend.database import Audit, Batch, Database, Inspection, Token, User, copy_database
from backend.main import create_app
from backend.security import add_user, digest

V1 = "/api/v1"
PASSWORD = "Isolated-test-password-7"


class BackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = PROJECT / "runtime" / ("test-" + uuid4().hex)
        cls.root.mkdir(parents=True)
        cls.addClassCleanup(rmtree, cls.root)
        cls.settings = Settings(runtime=cls.root, login_attempts=30, upload_bytes=2_500_000,
                                request_bytes=4_000_000, batch_limit=4)
        cls.app = create_app(cls.settings)
        cls.client = cls.enterClassContext(TestClient(cls.app, raise_server_exceptions=False))
        cls.db = cls.app.state.db
        cls.accounts = {}
        with cls.db.transaction() as session:
            for role in ("ADMIN", "VIEWER", "OPERATOR", "OTHER"):
                account = add_user(session, role.lower(), PASSWORD, "OPERATOR" if role == "OTHER" else role)
                cls.accounts[role] = account.id
        cls.headers = {role: cls.authenticate(role) for role in cls.accounts}
        samples = validation_samples(PROJECT)
        cls.images = {}
        for label in ("normal", "defective"):
            row = next(row for row in samples if row["binary_label"] == label)
            jpg = (PROJECT / row["image_path"]).read_bytes()
            with Image.open(BytesIO(jpg)) as image:
                png = BytesIO()
                image.save(png, format="PNG")
            cls.images[label] = {"jpg": jpg, "png": png.getvalue()}

    @classmethod
    def authenticate(cls, role):
        result = cls.client.post(V1 + "/auth/login", json={"username": role.lower(), "password": PASSWORD})
        assert result.status_code == 200, result.text
        return {"Authorization": "Bearer " + result.json()["access_token"]}

    def upload(self, model="resnet18", fmt="jpg", data=None, role="OPERATOR", name=None):
        if data is None:
            data = self.images["normal"][fmt]
        return self.client.post(V1 + "/inspections", headers=self.headers[role], data={"model": model},
                                files={"image": (name or f"fabric.{fmt}", data, "image/jpeg" if fmt == "jpg" else "image/png")})

    def test_research_assets_and_limits_require_authentication(self):
        for endpoint in ("/limits", "/research", "/research/figures/roc"):
            self.assertEqual(self.client.get(V1 + endpoint).status_code, 401)
        headers = self.headers["VIEWER"]
        limits = self.client.get(V1 + "/limits", headers=headers)
        self.assertEqual(limits.json()["upload_bytes"], self.settings.upload_bytes)
        evidence = self.client.get(V1 + "/research", headers=headers).json()
        self.assertEqual(set(evidence["partitions"]), {"train", "validation"})
        self.assertEqual(set(evidence["models"]), set(AVAILABLE_MODELS))
        self.assertNotIn("test", evidence["partitions"])
        figure = self.client.get(V1 + "/research/figures/roc", headers=headers)
        self.assertEqual(figure.status_code, 200)
        self.assertEqual(figure.headers["Content-Type"], "image/png")

    def test_experimental_defect_classification_roles_and_filename_independence(self):
        path = V1 + "/defect-types"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.post(path, headers=self.headers["VIEWER"],
                                         files={"image": ("fabric.jpg", b"bad", "image/jpeg")}).status_code, 403)
        metadata = self.client.get(path, headers=self.headers["ADMIN"]).json()
        self.assertTrue(metadata["available"])
        self.assertEqual(len(metadata["classes"]), 8)
        content = self.images["defective"]["jpg"]
        first, second = [self.client.post(path, headers=self.headers["OPERATOR"],
                                         files={"image": (name, content, "image/jpeg")}) for name in ("fabric.jpg", "renamed.jpg")]
        self.assertEqual((first.status_code, second.status_code), (200, 200))
        self.assertEqual(first.json()["scores"], second.json()["scores"])
        self.assertNotIn("decision", first.json())
        invalid = self.client.post(path, headers=self.headers["OPERATOR"],
                                   files={"image": ("invalid.jpg", b"bad", "image/jpeg")})
        self.assertEqual(invalid.json()["status"], "INVALID_IMAGE")

    def test_complete_pipeline_persistence_batch_filters_and_protected_artifacts(self):
        path = V1 + "/inspections"
        admin, operator = self.headers["ADMIN"], self.headers["OPERATOR"]
        normal = ("normal.jpg", self.images["normal"]["jpg"], "image/jpeg")
        defect = ("defect.png", self.images["defective"]["png"], "image/png")
        invalid = ("corrupt.jpg", b"damaged", "image/jpeg")
        options = {"mode": "complete"}
        with patch("backend.services.defect_predictor", side_effect=AssertionError("PASS must bypass defect typing")) as model:
            passed = self.client.post(path, headers=operator, data=options, files={"image": normal}).json()
            model.assert_not_called()
        self.assertEqual((passed["decision"], passed["classification_status"], passed["localisation_status"]),
                         ("PASS", "NOT_APPLICABLE", "NOT_REQUIRED"))
        self.assertEqual(self.client.post(path, data=options, files={"image": defect}).status_code, 401)
        self.assertEqual(self.client.post(path, headers=self.headers["VIEWER"], data=options,
                                          files={"image": defect}).status_code, 403)
        batch = self.client.post(path + "/batch", headers=operator, data=options,
                                 files=[("images", row) for row in (normal, defect, invalid)]).json()
        self.assertEqual(batch["counts"], {"PASS": 1, "REJECT": 1, "HOLD": 1})
        self.assertEqual(batch["manual_review"], 2)
        rejected = batch["items"][1]
        self.assertEqual(rejected["localisation_status"], "AVAILABLE")
        self.assertEqual(rejected["classification_model"], "Multiclass ResNet18")
        self.assertEqual(rejected["annotation_provenance"].split(",")[0], "Provisional LangFabric captions")
        self.assertEqual(batch["items"][2]["error_code"], "invalid_image")
        for kind in ("heatmap", "overlay", "raw_map"):
            self.assertEqual(self.client.get(rejected[kind], headers=operator).status_code, 200)
            self.assertEqual(self.client.get(rejected[kind], headers=self.headers["OTHER"]).status_code, 404)
        detail = self.client.get(path + "/" + rejected["id"], headers=operator).json()
        self.assertEqual(detail["processing_seconds"], rejected["processing_seconds"])
        self.assertEqual(detail["classification_status"], rejected["classification_status"])
        filters = {"mode": "complete", "manual_review_required": "true", "classification_status": rejected["classification_status"]}
        if rejected["defect_type"]:
            filters["defect_type"] = rejected["defect_type"]
        history = self.client.get(path, headers=admin, params=filters).json()
        self.assertIn(rejected["id"], {row["id"] for row in history})
        report = self.client.get(V1 + "/exports/inspections.csv", headers=admin, params=filters)
        self.assertIn("classification_status", report.text)
        self.assertIn(rejected["id"], report.text)
        stats = self.client.get(V1 + "/analytics/summary", headers=operator).json()
        self.assertGreaterEqual(stats["manual_review"], 2)
        self.assertIsInstance(stats["average_processing_seconds"], float)
        self.assertIs(self.app.state.registry.load("patchcore")[0], self.app.state.registry.load("patchcore")[0])

    def test_complete_secondary_failure_and_primary_hold(self):
        path = V1 + "/inspections"
        headers = self.headers["OPERATOR"]
        defect = ("defect.jpg", self.images["defective"]["jpg"], "image/jpeg")
        original = self.app.state.registry.load

        def load(model):
            if model == "patchcore":
                raise ValueError("missing localisation")
            return original(model)

        for target, failure in (("backend.services.defect_predictor", None), ("registry", None)):
            context = (patch(target, return_value=failure) if target != "registry" else
                       patch.object(self.app.state.registry, "load", side_effect=load))
            with context:
                row = self.client.post(path, headers=headers, data={"mode": "complete"}, files={"image": defect}).json()
                self.assertEqual(row["decision"], "REJECT")
                self.assertTrue(row["secondary_errors"])
                self.assertTrue(row["manual_review_required"])
        with patch.object(self.app.state.registry, "load", side_effect=ValueError("detection unavailable")):
            row = self.client.post(path, headers=headers, data={"mode": "complete"}, files={"image": defect}).json()
            self.assertEqual((row["decision"], row["error_code"]), ("HOLD", "detection_failed"))

    def test_defensive_api_headers_on_authenticated_and_denied_responses(self):
        for headers in ({}, self.headers["ADMIN"]):
            response = self.client.get(V1 + "/models", headers=headers)
            self.assertIn(response.status_code, (200, 401))
            self.assertEqual(response.headers["X-Frame-Options"], "DENY")
            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_startup_and_readiness(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/ready").status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)
        self.assertEqual(self.client.get("/openapi.json").json()["info"]["version"], "1.0.0")
        with self.db.engine.connect() as conn:
            self.assertEqual(conn.exec_driver_sql("PRAGMA foreign_keys").scalar(), 1)
            self.assertEqual(conn.exec_driver_sql("PRAGMA user_version").scalar(), 1)

    def test_security_password_roles_expiration_logout(self):
        with self.db.sessions() as session:
            user = session.get(User, self.accounts["ADMIN"])
            self.assertTrue(user.password_hash.startswith("$argon2id$"))
            self.assertNotIn(PASSWORD, user.password_hash)
        self.assertEqual(self.client.get(V1 + "/inspections").status_code, 401)
        self.assertEqual(self.upload(role="VIEWER").status_code, 403)
        self.assertEqual(self.client.get(V1 + "/users", headers=self.headers["OPERATOR"]).status_code, 403)
        self.assertEqual(self.client.get(V1 + "/users", headers=self.headers["ADMIN"]).status_code, 200)
        create = {"username": "audit-reader", "password": PASSWORD, "role": "VIEWER"}
        self.assertEqual(self.client.post(V1 + "/users", headers=self.headers["ADMIN"], json=create).status_code, 201)
        self.assertEqual(self.client.post(V1 + "/users", headers=self.headers["ADMIN"], json=create).status_code, 409)
        expired = self.authenticate("OPERATOR")
        with self.db.transaction() as session:
            session.get(Token, digest(expired["Authorization"].split()[1])).expires = time() - 1
        self.assertEqual(self.client.get(V1 + "/auth/me", headers=expired).status_code, 401)
        active = self.authenticate("OPERATOR")
        self.assertEqual(self.client.post(V1 + "/auth/logout", headers=active).status_code, 204)
        self.assertEqual(self.client.get(V1 + "/auth/me", headers=active).status_code, 401)

    def test_rate_limit_and_local_cors(self):
        isolated = create_app(Settings(runtime=self.root / "abuse", login_attempts=2))
        with TestClient(isolated) as client:
            for expected in (401, 401, 429):
                response = client.post(V1 + "/auth/login", json={"username": "missing", "password": "wrong"})
                self.assertEqual(response.status_code, expected)
            response = client.options(V1 + "/models", headers={"Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "Authorization"})
            self.assertEqual(response.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_five_models_scores_and_artifact_access(self):
        listing = self.client.get(V1 + "/models", headers=self.headers["VIEWER"]).json()
        self.assertEqual({row["id"] for row in listing if row["available"]}, set(AVAILABLE_MODELS))
        self.assertEqual(self.client.get(V1 + "/models/comparison", headers=self.headers["VIEWER"]).status_code, 200)
        for config in listing:
            for label, fmt in (("normal", "jpg"), ("defective", "png")):
                with self.subTest(model=config["id"], label=label):
                    result = self.upload(config["id"], fmt, self.images[label][fmt])
                    self.assertEqual(result.status_code, 201, result.text)
                    row = result.json()
                    self.assertEqual(row["threshold"], config["threshold"])
                    self.assertEqual(row["decision"], "REJECT" if row["score"] >= row["threshold"] else "PASS")
                    self.assertEqual(self.client.get(V1 + "/inspections/" + row["id"], headers=self.headers["OTHER"]).status_code, 404)
                    self.assertEqual(self.client.get(V1 + "/inspections/" + row["id"], headers=self.headers["VIEWER"]).status_code, 200)
                    if config["localisation"]:
                        self.assertIsNone(row["defective_probability"])
                        for kind in ("heatmap", "overlay", "raw_map"):
                            self.assertEqual(self.client.get(row[kind], headers=self.headers["VIEWER"]).status_code, 200)
                            self.assertEqual(self.client.get(row[kind]).status_code, 401)
                    else:
                        self.assertIsNotNone(row["defective_probability"])
                        self.assertIsNone(row["heatmap"])

    def test_batch_history_analytics_and_csv(self):
        files = [("images", ("=test.jpg", self.images["normal"]["jpg"], "image/jpeg")),
                 ("images", ("corrupt.png", b"corrupt", "image/png"))]
        headers = self.headers["OPERATOR"]
        result = self.client.post(V1 + "/inspections/batch", files=files, headers=headers)
        self.assertEqual(result.status_code, 201, result.text)
        batch = result.json()
        self.assertEqual((batch["total"], batch["successful"], batch["counts"]["HOLD"]), (2, 1, 1))
        self.assertEqual(self.client.get(V1 + "/batches/" + batch["id"], headers=headers).json()["items"][1]["decision"], "HOLD")
        self.assertEqual(len(self.client.get(V1 + "/batches", headers=headers, params={"model": "resnet18", "limit": 1}).json()), 1)
        records = self.client.get(V1 + "/inspections", headers=headers, params={"search": "corrupt", "decision": "HOLD", "limit": 1}).json()
        self.assertEqual(records[0]["filename"], "corrupt.png")
        export = self.client.get(V1 + f"/exports/batches/{batch['id']}.csv", headers=headers)
        rows = list(csv.DictReader(StringIO(export.text)))
        self.assertEqual(rows[0]["filename"], "'=test.jpg")
        self.assertEqual(rows[1]["decision"], "HOLD")
        self.assertTrue(self.client.get(V1 + "/analytics/summary", headers=headers).json()["total"] >= 2)
        for endpoint in ("analytics/decisions", "analytics/latency", "analytics/models", "exports/inspections.csv"):
            self.assertEqual(self.client.get(V1 + "/" + endpoint, headers=headers).status_code, 200)
        self.assertEqual(self.client.get(V1 + "/system/status", headers=self.headers["ADMIN"]).status_code, 200)

    def test_invalid_inputs_and_fail_closed_dependencies(self):
        bmp, large = BytesIO(), BytesIO()
        Image.new("L", (5, 5)).save(bmp, "BMP")
        Image.new("1", (4001, 3001)).save(large, "PNG")
        for data, code in ((b"", "invalid_size"), (b"broken", "invalid_image"), (bmp.getvalue(), "invalid_image"),
                           (large.getvalue(), "invalid_image"), (b"x" * 2_500_001, "invalid_size")):
            row = self.upload(data=data).json()
            self.assertEqual((row["decision"], row["error_code"]), ("HOLD", code))
        self.assertEqual(self.upload(data=b"x"*4_000_001).status_code, 413)
        self.assertEqual(self.upload(model="unknown").status_code, 422)
        self.assertEqual(self.client.get(V1 + "/inspections/not-an-id", headers=self.headers["VIEWER"]).status_code, 422)
        with patch.object(self.app.state.registry, "load", side_effect=FileNotFoundError):
            self.assertEqual(self.upload().json()["error_code"], "model_unavailable")
            self.assertEqual(self.client.get("/ready").status_code, 503)
        predictor, version, config = self.app.state.registry.load("resnet18")
        with patch.object(predictor, "predict", return_value={"model": "resnet18", "defective_probability": .1}):
            self.assertEqual(self.upload().json()["error_code"], "inference_failed")
        with patch.object(self.db, "transaction", side_effect=OperationalError("test", {}, Exception("unavailable"))):
            self.assertEqual(self.upload().status_code, 503)
        with self.db.sessions() as session:
            before = session.scalar(select(func.count()).select_from(Inspection))
        folders = set(self.app.state.artifacts.iterdir())
        with patch("backend.services.audit", side_effect=OperationalError("test", {}, Exception("rollback"))):
            self.assertEqual(self.upload(model="patchcore").status_code, 503)
        with self.db.sessions() as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(Inspection)), before)
        self.assertEqual(set(self.app.state.artifacts.iterdir()), folders)
        with patch("backend.services.store_visuals", side_effect=OSError("artifacts unavailable")):
            row = self.upload(model="patchcore").json()
            self.assertEqual((row["decision"], row["error_code"]), ("HOLD", "artifact_storage_failed"))
        sampled = self.upload().json()
        self.assertEqual(self.client.get(V1 + f"/inspections/{sampled['id']}/artifacts/heatmap",
                                        headers=self.headers["VIEWER"]).status_code, 404)

    def test_concurrent_inspection_and_audit(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda _: self.upload(), range(2)))
        self.assertEqual([response.status_code for response in replies], [201, 201])
        self.assertEqual(len({response.json()["id"] for response in replies}), 2)
        with self.db.sessions() as session:
            self.assertGreaterEqual(session.scalar(select(func.count()).select_from(Audit).where(Audit.action == "inspect")), 2)

    def test_persistence_backup_restore_and_interrupted_recovery(self):
        upload = self.upload().json()
        identifier = str(uuid4())
        with self.db.transaction() as session:
            session.add(Batch(id=identifier, operator=self.accounts["OPERATOR"], submitted=2))
        original = self.root / "fabinspect.sqlite3"
        backup, restored = self.root / "backup.sqlite3", self.root / "restored.sqlite3"
        copy_database(original, backup)
        copy_database(backup, restored)
        with self.assertRaises(ValueError):
            copy_database(backup, restored)
        reopened = Database(restored)
        try:
            with reopened.sessions() as session:
                self.assertEqual(session.get(Inspection, upload["id"]).decision, upload["decision"])
        finally:
            reopened.engine.dispose()
        with TestClient(create_app(self.settings)) as client:
            response = client.get(V1 + "/batches/" + identifier, headers=self.headers["OPERATOR"])
            self.assertEqual(response.json()["status"], "INTERRUPTED")
            self.assertEqual(client.get(V1 + "/inspections/" + upload["id"], headers=self.headers["OPERATOR"]).status_code, 200)




