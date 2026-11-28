"""Inventory local dependencies and query release-level public PyPI advisories."""
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import distributions
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results/evidence"


def python_inventory():
    return sorted([{"name":d.metadata["Name"],"version":d.version,
                    "licence":d.metadata.get("License-Expression") or
                    next((c.split(" :: ")[-1] for c in d.metadata.get_all("Classifier",[]) if c.startswith("License ::")),None)
                    or (d.metadata.get("License") or "").strip().splitlines()[0:1]}
                  for d in distributions() if d.metadata.get("Name")],key=lambda row:row["name"].lower())


def npm_inventory():
    root=ROOT/"frontend"
    lock=json.loads((root/"package-lock.json").read_text(encoding="utf-8-sig"))
    packages=[]
    for path,data in lock["packages"].items():
        if not path:
            continue
        installed=root/path/"package.json"
        metadata=json.loads(installed.read_text(encoding="utf-8-sig")) if installed.is_file() else {}
        packages.append({"name":metadata.get("name",path.rsplit("node_modules/",1)[-1]),"version":data["version"],
                         "licence":metadata.get("license") or data.get("license"),"installed":installed.is_file(),
                         "development":bool(data.get("dev"))})
    return packages


def scan(row):
    version=row["version"].split("+",1)[0]
    url=f"https://pypi.org/pypi/{quote(row['name'],safe='')}/{quote(version,safe='')}/json"
    report={"name":row["name"],"installed":row["version"],"queried_release":version,"url":url}
    try:
        with urlopen(url,timeout=10) as response:
            payload=json.load(response)
        report.update(status=("upstream_base_release_only" if version!=row["version"] else "checked"),
                      advisories=[{k:v.get(k) for k in ("id","aliases","fixed_in","link")}
                                  for v in payload.get("vulnerabilities",[]) if not v.get("withdrawn")])
    except OSError as error:
        report.update(status="unverified",reason=type(error).__name__,advisories=[])
    return report


def main():
    py,npm=python_inventory(),npm_inventory()
    (OUT/"phase12-dependency-inventory.json").write_text(json.dumps({"python":py,"npm_lock":npm},indent=2),encoding="utf-8")
    components={}
    for ecosystem,rows in (("pypi",py),("npm",[r for r in npm if r["installed"]])):
        for row in rows:
            purl=f"pkg:{ecosystem}/{quote(row['name'],safe='/')}@{quote(row['version'],safe='.+-')}"
            component={"type":"library","name":row["name"],"version":row["version"],"purl":purl,"bom-ref":purl}
            licence=row["licence"]
            if isinstance(licence,str) and licence and len(licence)<120:
                component["licenses"]=[{"license":{"name":licence}}]
            components[purl]=component
    (OUT/"phase12-sbom.cdx.json").write_text(json.dumps({"bomFormat":"CycloneDX","specVersion":"1.5",
        "version":1,"components":list(components.values())},indent=2),encoding="utf-8")
    with ThreadPoolExecutor(max_workers=6) as pool:
        output=list(pool.map(scan,py))
    (OUT/"phase12-python-advisories.json").write_text(json.dumps(output,indent=2),encoding="utf-8")
    print("Packages",len(output),"unverified",sum(row["status"]=="unverified" for row in output))
    for row in output:
        if row["advisories"] or row["name"] in ("torch","torchvision","setuptools"):
            print(row["name"],row["installed"],row["status"],[a["id"] for a in row["advisories"]])


if __name__=="__main__":
    main()
