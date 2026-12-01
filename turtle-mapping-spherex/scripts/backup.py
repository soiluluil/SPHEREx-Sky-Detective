"""Create a dated backup of PostgreSQL plus local admin/job/cache storage."""
from __future__ import annotations
import argparse, os, shutil, sqlite3, subprocess, tarfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--output",required=True,type=Path); args=parser.parse_args()
    root=Path(os.getenv("TURTLE_DATA_DIR",Path(__file__).resolve().parents[1]/"apps"/"api"/"data"))
    target=args.output.expanduser().resolve(); target.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"); stage=target/f"turtle-backup-{stamp}"; stage.mkdir()
    url=os.getenv("DATABASE_URL","")
    if url.startswith(("postgres://","postgresql://")):
        u=urlsplit(url); env=os.environ.copy(); env.update({"PGHOST":u.hostname or "localhost","PGPORT":str(u.port or 5432),"PGUSER":u.username or "","PGDATABASE":u.path.lstrip("/"),"PGPASSWORD":u.password or ""})
        subprocess.run(["pg_dump","--format=custom","--file",str(stage/"postgres.dump")],env=env,check=True)
    for name in ("admin.sqlite3","jobs.sqlite3","public.sqlite3"):
        source=root/name
        if source.exists():
            dest=stage/name
            with sqlite3.connect(source) as src,sqlite3.connect(dest) as dst:src.backup(dst)
    uploads=root/"uploads"
    if uploads.exists():shutil.copytree(uploads,stage/"uploads",dirs_exist_ok=True)
    archive=target/f"turtle-backup-{stamp}.tar.gz"
    with tarfile.open(archive,"w:gz") as tar:tar.add(stage,arcname=stage.name)
    shutil.rmtree(stage)
    print(f"Backup written: {archive}")
if __name__=="__main__":main()
