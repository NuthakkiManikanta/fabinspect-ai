from dataclasses import dataclass, field
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    runtime: Path = field(default_factory=lambda: Path(os.getenv("FABINSPECT_RUNTIME", PROJECT / "runtime")))
    origins: tuple = ("http://localhost:5173", "http://127.0.0.1:5173")
    session_seconds: int = 8 * 3600
    login_attempts: int = 5
    login_window_seconds: int = 60
    upload_bytes: int = 10 * 1024 * 1024
    request_bytes: int = 42 * 1024 * 1024
    batch_limit: int = 8
    concurrency: int = 2
    queue_timeout: float = 5.0
    request_read_timeout: float = 15.0
    retention_days: int = 7
    retain_original: bool = False

    @classmethod
    def from_env(cls):
        defaults = cls()
        values = {key: int(os.getenv("FABINSPECT_" + key.upper(), getattr(defaults, key)))
                  for key in ("session_seconds", "upload_bytes", "request_bytes", "batch_limit",
                              "concurrency", "retention_days", "login_attempts", "login_window_seconds")}
        values.update({key: float(os.getenv("FABINSPECT_" + key.upper(), getattr(defaults, key)))
                       for key in ("queue_timeout", "request_read_timeout")})
        if min(values.values()) <= 0 or values["upload_bytes"] > defaults.upload_bytes:
            raise ValueError("Invalid backend limits")
        return cls(**values, retain_original=os.getenv("FABINSPECT_RETAIN_ORIGINAL") == "1")
