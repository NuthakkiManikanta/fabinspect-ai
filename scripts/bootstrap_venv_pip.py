"""Restore pip from this Python interpreter's bundled wheel inside a venv."""

import ensurepip
from pathlib import Path
import subprocess
import sys
import sysconfig
from zipfile import ZipFile


def main():
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Run this script using the target virtual environment's interpreter.")
    if subprocess.run([sys.executable, "-m", "pip", "--version"]).returncode == 0:
        return
    bundled = Path(ensurepip.__file__).with_name("_bundled")
    wheels = sorted(bundled.glob("pip-*.whl"))
    if len(wheels) != 1:
        raise SystemExit("Expected one bundled pip wheel in the installed Python.")
    site_packages = Path(sysconfig.get_path("purelib")).resolve()
    if not site_packages.is_relative_to(Path(sys.prefix).resolve()):
        raise SystemExit("Refusing to write outside the virtual environment.")
    with ZipFile(wheels[0]) as wheel:
        wheel.extractall(site_packages)
    subprocess.run([sys.executable, "-m", "pip", "--version"], check=True)


if __name__ == "__main__":
    main()

