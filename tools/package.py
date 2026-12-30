"""Build the four original Pen Lab archives from a clean source tree."""
import argparse
import hashlib
from pathlib import Path
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NOTICE = ("LICENSE", "NOTICE", "THIRD_PARTY.md")
RUNNER = "rulf-pen-run-06"
NATIVE = "rulf-pen-k0-06"
RECORDS = "rulf-pen-records-06"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(data):
    return "".join(f"{digest(data[k])}  {k}\n" for k in sorted(data)).encode()


def load_tree(folder):
    base = ROOT / folder
    sums = base / "SHA256SUMS"
    files = {}
    for row in sums.read_text(encoding="utf-8").splitlines():
        expected, rel = row.split("  ", 1)
        path = base / rel
        if (rel in files or rel == "SHA256SUMS" or not path.resolve().is_relative_to(base)
                or path.resolve() != path or path.relative_to(base).as_posix() != rel):
            raise ValueError(f"Invalid path in {sums.name}: {rel}")
        data = path.read_bytes()
        if digest(data) != expected:
            raise ValueError(f"Digest mismatch for {folder}/{rel}")
        files[rel] = data
    if manifest(files) != sums.read_bytes():
        raise ValueError(f"Invalid manifest for {folder}")
    if folder in (RUNNER, NATIVE) and files["BASELINE.json"] != (ROOT / "identity.json").read_bytes():
        raise ValueError(f"Wrong edition for {folder}")
    for name in NOTICE:
        if name in files:
            raise ValueError(f"Duplicate notice in {folder}")
        files[name] = (ROOT / name).read_bytes()
    files["SHA256SUMS"] = manifest(files)
    return files


def package(dest, name, files):
    # Fixed dates, sorted names and stored bytes keep results independent of zlib.
    with zipfile.ZipFile(dest / (name + ".zip"), "x") as z:
        for key in sorted(files):
            entry = zipfile.ZipInfo(name + "/" + key, (2026, 12, 30, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, files[key])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="A new directory for release files")
    args = parser.parse_args()
    runner = load_tree(RUNNER)
    native = load_tree(NATIVE)
    records = load_tree("experiments")
    if json.loads(runner["BASELINE.json"])["selected"] != "v2":
        raise ValueError("Expected the frozen v2 selection")
    catch = load_tree("examples/catch")
    catch.update({"runner/" + k: v for k, v in runner.items()})
    for label in ("0304", "0049"):
        for suffix in (".json", ".expected-sha256.json"):
            name = "standard-" + label + suffix
            catch["forecasts/" + name] = native["examples/" + name]
    del catch["SHA256SUMS"]
    catch["SHA256SUMS"] = manifest(catch)
    dest = args.destination
    dest.mkdir(exist_ok=False, parents=True)
    for name, files in ((RUNNER, runner), (NATIVE, native), (RECORDS, records)):
        package(dest, name, files)
    package(dest, "rulf-pen-catch-06", catch)
    (dest / "identity.json").write_bytes(runner["BASELINE.json"])
    print(manifest({p.name: p.read_bytes() for p in dest.iterdir()}).decode(), end="")


if __name__ == "__main__":
    main()
