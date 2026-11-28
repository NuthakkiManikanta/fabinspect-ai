"""Measure bounded production sessions with the actual local inference service."""
import csv
import json
from time import monotonic, sleep
from uuid import uuid4

from fastapi.testclient import TestClient
import psutil

from backend.config import PROJECT, Settings
from backend.main import create_app
from backend.security import add_user


def run(client, token, rows, rate, demonstration=False):
    headers={"Authorization":"Bearer "+token}
    base = "/api/v1/production"
    def post(path, **kwargs):
        response=client.post(base+path,headers=headers,**kwargs)
        response.raise_for_status()
        return response.json()
    key=post("",json={"rate":rate})["id"]
    if demonstration:
        post(f"/{key}/demo")
    for index in range(0,len(rows),8):
        post(f"/{key}/inputs",files=[("images",(name,content,"image/jpeg")) for name,content in rows[index:index+8]])
    process=psutil.Process()
    process.cpu_percent()
    post(f"/{key}/control/start")
    samples=[]
    deadline=monotonic()+220
    while monotonic()<deadline:
        response=client.get(f"{base}/{key}",headers=headers)
        response.raise_for_status()
        result=response.json()
        samples.append({"cpu_percent":process.cpu_percent(),"rss_mib":process.memory_info().rss/1024**2})
        if result["status"] in ("COMPLETED","FAILED","INTERRUPTED"):
            break
        sleep(.5)
    assert result["status"]=="COMPLETED", result["status"]
    assert result["processed"]==result["planned"]==len(result["items"])
    assert len({r["id"] for r in result["items"]})==result["processed"]
    assert sum(result["counts"].values())==result["processed"]
    result["resources"]={"peak_cpu_percent":max(s["cpu_percent"] for s in samples[1:]),
                         "peak_rss_mib":max(s["rss_mib"] for s in samples),"observations":len(samples)}
    return result


def main():
    with (PROJECT/"dataset/manifests/validation.csv").open(newline="",encoding="utf-8-sig") as handle:
        manifest=list(csv.DictReader(handle))
    assert all(item["partition"]=="validation" for item in manifest)
    def upload(row):
        path=PROJECT/row["image_path"]
        return path.name,path.read_bytes()
    unsupported=next(row for row in manifest if row["caption_defect_name"]=="line")
    runtime=PROJECT/"runtime"/("production-experiment-"+uuid4().hex)
    with TestClient(create_app(Settings(runtime=runtime,login_attempts=20))) as client:
        secret=uuid4().hex
        with client.app.state.db.transaction() as session:
            add_user(session,"experiment-operator",secret,"OPERATOR")
        token=client.post("/api/v1/auth/login",json={"username":"experiment-operator","password":secret}).json()["access_token"]
        reports={}
        for tag, rows, rate, demo in [
            ("mixed_demo",[upload(unsupported),("corrupt.jpg",b"damaged")],120,True),
            ("sustained_60",[upload(row) for row in manifest[::31][:30]],60,False),
            ("sustained_120",[upload(row) for row in manifest[::9][:100]],120,False),
        ]:
            result=run(client,token,rows,rate,demo)
            reports[tag]=result
            print(tag,{k:result[k] for k in ("processed","counts","rate","actual_ipm","elapsed_seconds","median_seconds","p95_seconds","resources")},flush=True)
    path=PROJECT/"results/evidence/phase11-experiments.json"
    path.write_text(json.dumps(reports,indent=2),encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(11,5))
    for key,row in reports.items():
        ax.plot([r["processing_seconds"]*1000 for r in row["items"]],label=key)
    ax.set(xlabel="Completed inspection index",ylabel="Latency through persistence (ms)", title="Local production simulation")
    ax.legend()
    fig.tight_layout()
    fig.savefig(PROJECT/"results/graphs/phase11_latency.png",dpi=150)


if __name__=="__main__":
    main()

