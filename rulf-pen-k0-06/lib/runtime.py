"""Check the unmodified DP1 release before importing any K0 code."""
from hashlib import sha256
import json
from importlib.util import find_spec
import os
from pathlib import Path
import sys
import tempfile
from contextlib import closing
import sqlite3

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
KERNEL = Path(os.environ["PEN_LOCAL_DP1"]) / "kit/package/kernel"
K_PIN = "382680a097354d3cc412f69402b960b7392cfc7ee7304ca5963c2c4e5b88e25c"
if not (sys.flags.isolated and sys.dont_write_bytecode and sys.flags.no_site and
        not sys.flags.optimize and sys.version_info[:2] == (3,14)):
    raise RuntimeError("Use python3.14 -IBS")

os.umask(0o077)
def hashed(p):
    if p.resolve(strict=True) != p or not p.is_file():
        raise ValueError(str(p))
    return sha256(p.read_bytes()).hexdigest()

if hashed(KERNEL / "SOURCE.json") != K_PIN:
    raise RuntimeError("Unexpected release")
files = json.loads((KERNEL / "SOURCE.json").read_bytes())["files"]
if {p.relative_to(KERNEL).as_posix(): hashed(p) for p in (KERNEL/"src").rglob("*") if p.is_file()} != files:
    raise RuntimeError("DP1 sources differ from SOURCE.json")
sys.path.insert(0, str(KERNEL / "src"))
if Path(find_spec("rf_kernel").origin).resolve() != KERNEL / "src/rf_kernel/__init__.py":
    raise RuntimeError("Unexpected K0 source location")
from rf_kernel.kernel import Kernel
from rf_kernel.canonical import canonical_bytes, loads
from assemble import check, save

def site_kernel(site, *, testing=False):
    if not testing:
        tmp = site / "tmp"
        tmp.mkdir(exist_ok=True)
        tempfile.tempdir = str(tmp)
    return Kernel(":memory:", host_dir=site/"project", owner=True, permission_contracts=True)


def archive(k, dest):
    check(not dest.exists(), dest)
    with closing(sqlite3.connect(dest)) as d:
        k.db.backup(d)
    return hashed(dest)


def restore(k, path, sha):
    check(hashed(path) == sha, "snapshot checksum")
    with closing(sqlite3.connect(path.as_uri() + "?immutable=1&mode=ro", uri=True)) as s:
        s.backup(k.db)


def audit(k):
    report = k.audit()
    check(report["ok"] and report["replayed"] == report["events"] == k.tip()[0] + 1, report)
    return dict(report, tip=list(k.tip()))
