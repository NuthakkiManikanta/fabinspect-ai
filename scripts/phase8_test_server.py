"""Run the Phase 8 browser fixture with a fresh, local runtime."""
import os

from PIL import Image
import uvicorn

from ai_engine.inference.inspection import validation_samples
from backend.config import PROJECT, Settings
from backend.database import Database
from backend.security import add_user


def main():
    settings = Settings.from_env()
    fixture_root = PROJECT / "runtime" / "phase8-browser"
    if not settings.runtime.resolve().is_relative_to(fixture_root.resolve()) or settings.runtime == fixture_root:
        raise RuntimeError("Expected an isolated Phase 8 browser runtime")
    restarting = os.environ.get("FABINSPECT_TEST_RESTART") == "1"
    if restarting:
        if not (settings.runtime / "fabinspect.sqlite3").is_file():
            raise RuntimeError("Missing isolated test database")
    else:
        settings.runtime.mkdir(parents=True, exist_ok=False)
    (settings.runtime / 'api.pid').write_text(str(os.getpid()), encoding='ascii')
    if not restarting:
        (settings.runtime / 'corrupt.jpg').write_bytes(b'invalid image')
        rows = validation_samples(PROJECT)
        normal = next(row for row in rows if row["binary_label"] == "normal")
        defective = next(row for row in rows if row["binary_label"] == "defective")
        (settings.runtime / "normal.jpg").write_bytes((PROJECT / normal["image_path"]).read_bytes())
        with Image.open(PROJECT / defective["image_path"]) as source:
            source.save(settings.runtime / "defective.png", format="PNG")
        database = Database(settings.runtime / 'fabinspect.sqlite3')
        database.initialize()
        with database.transaction() as session:
            add_user(session, "phase8-admin", os.environ["P8_TEST_PASSWORD"], "ADMIN")
    if os.environ.get("FABINSPECT_TEST_FAULTS") == "1":
        import backend.services as services
        original_type = services.defect_predictor
        original_load = services.Registry.load
        fault = settings.runtime / "phase10-fault.txt"

        def active_fault():
            return fault.read_text(encoding="ascii").strip() if fault.exists() else ""

        def test_type():
            return None if active_fault() == "classification" else original_type()

        def test_load(registry, model):
            if active_fault() == "localisation" and model in ("patchcore", "enhanced_patchcore"):
                raise RuntimeError("Isolated browser localisation fault")
            return original_load(registry, model)

        services.defect_predictor = test_type
        services.Registry.load = test_load
    uvicorn.run("backend.main:app", host="127.0.0.1", port=int(os.environ.get("P8_API_PORT", "8018")), access_log=False)


if __name__ == "__main__":
    main()




