"""Rebuild the original binary files from Git parts, verify every archived source."""
from pathlib import Path
import csv, json, zipfile, hashlib, shutil, tempfile, argparse, os
R = Path(__file__).resolve().parents[1]
def check(data, expected, label):
    if data != expected: raise ValueError(f"{label}: expected {expected}, got {data}")
def digest(f):
    h = hashlib.sha256()
    for chunk in iter(lambda: f.read(1024*1024), b""): h.update(chunk)
    return h.hexdigest()
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", nargs="*", help="one or more groups from catalog/media.json, default all")
    parser.add_argument("--out", type=Path, default=R/"restored")
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    spec = json.loads((R/"catalog/media.json").read_text())
    with (R/"catalog/source.tsv").open(encoding="utf-8") as file:
        rows=list(csv.DictReader(file,delimiter="\t"))
    count=0
    for row in rows:
        if row["location"].startswith("archive/"):
            with (R/row["location"]).open("rb") as file: check(digest(file),row["sha256"],row["path"])
            count+=1
    for key in args.groups or spec:
        data=spec[key]
        dest=args.out/data["file"]
        if not dest.exists():
            with tempfile.NamedTemporaryFile(dir=args.out,delete=False) as temp:
                tmp=Path(temp.name)
                try:
                    for part in range(1,data["parts"]+1):
                        f=R/"media"/key/(dest.name+f".part{part:03d}")
                        with f.open("rb") as chunk: shutil.copyfileobj(chunk,temp)
                    temp.flush()
                    with tmp.open("rb") as f:check(digest(f),data["sha256"],key)
                    os.link(tmp,dest)
                finally:tmp.unlink(missing_ok=True)
        with dest.open("rb") as f:check(digest(f),data["sha256"],dest)
        selected=[r for r in rows if r["location"]=="media/"+key]
        if key in ("tanki-frames","working-files"):
            with zipfile.ZipFile(dest) as z:
                check(sorted(z.namelist()),sorted(r["path"] for r in selected),key)
                for r in selected:
                    with z.open(r["path"]) as f:check(digest(f),r["sha256"],r["path"])
        else:
            check(len(selected),1,key)
            check(data["sha256"],selected[0]["sha256"],key)
        count+=len(selected)
        print("Verified",dest)
    if not args.groups:check(count,len(rows),"total")
    print("Verified source files:",count)
if __name__=="__main__":main()
