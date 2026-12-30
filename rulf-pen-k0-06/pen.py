"""Local K0 import, replay and incremental verification for the Rulf pen experiment."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
PINS = "4eb02fbaa4066a7acae27be1f58aa4637f35d5c2debc21de84fe28969c175e78"


def options():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--kernel", required=True, type=Path,
                     help="Fresh K0 DP1 directory containing kit/package/kernel")
    cli.add_argument("--site", required=True, type=Path, help="Your separate local station directory")
    actions = cli.add_subparsers(dest="op", required=True)
    actions.add_parser("demo", help="Authorize the two bundled versions, compare and replay")
    actions.add_parser("init", help="Authorize v1 for a new station")
    actions.add_parser("upgrade", help="Apply the bundled v2 menu change to a v1 station")
    req = actions.add_parser("request", help="Print a proposal for a local change")
    req.add_argument("directory", type=Path)
    change = actions.add_parser("publish", help="Apply a locally authorized revision")
    change.add_argument("directory", type=Path)
    change.add_argument("authorization", type=Path)
    run = actions.add_parser("run", help="Execute a published workflow")
    run.add_argument("package", help="relay, prepare, decide or one of the nine leaves")
    run.add_argument("packet", type=str, help="Raw JSON object file or - for stdin")
    actions.add_parser("serve", help="One JSON {package, packet} per line on stdin")
    actions.add_parser("full", help="Force all checks on an independent memory copy")
    audit = actions.add_parser("audit", help="Replay every retained generation without re-running methods")
    audit.add_argument("proof", help="SHA256 of the last proof kept by the caller")
    audit.add_argument("--generation", type=int, help="Check only the prefix ending here")
    actions.add_parser("status", help="Report the local version, latest proof and checks")
    return cli.parse_args()


def emit(value):
    sys.stdout.buffer.write(canonical_bytes(value) + b"\n")
    sys.stdout.buffer.flush()


def submission(folder, previous, *, bundled=False):
    names = {p.name for p in folder.iterdir()}
    check(names == set(PACKAGES) if previous is None else names and names <= set(DEVELOP),
          "Choose a directory containing only rule packages eligible for editing")
    files = {}
    for leaf in sorted(names):
        paths = {leaf + ".py", leaf + ".rule.json", "cases.json"}
        check({p.name for p in (folder/leaf).iterdir()} == paths, "Expected one complete leaf")
        for name in sorted(paths):
            rel = leaf + "/" + name
            files[rel] = hashed(folder/rel)
            if bundled:
                check(files[rel] == pins[str(folder.relative_to(ROOT)) + "/" + rel], "Changed baseline")
    return dict(files=files, previous=previous,
                approved_by="person:pen_local_owner" if bundled else "",
                decision="allow_local" if bundled else "pending",
                reason="Local command selected the pinned example in this disposable station."
                if bundled else "")


def release_at(site, entries):
    return site / "history" / entries[-1][1]["release"] / "release"


def identify(release):
    files = {}
    methods = {}
    for leaf in PACKAGES:
        for name in (leaf+".py", leaf+".rule.json", "cases.json"):
            rel = leaf + "/" + name
            files[rel] = hashed(release/"source"/rel)
        methods[leaf] = files[leaf + "/" + leaf + ".py"]
    for tag in ("v2", "v1"):
        if all(value == pins.get("contracts/"+tag+"/"+rel, pins["contracts/v1/"+rel])
               for rel, value in files.items()):
            return {"version": tag, "methods": methods}
    return {"version": "custom", "methods": methods}


def previous_state(site):
    entries = history(site)
    release = release_at(site, entries)
    return entries[-1][-1], identify(release), read(release/"installation.json")


def measures(report):
    data = report["verification"]
    return dict(positions=data["commands"], case_rows=data["cases"], verify_ns=data["ns"])


def status(site):
    previous, version, report = previous_state(site)
    return dict(**version, proof=previous, publication=report["publication"],
                revision=report["revision"], relay=report["snapshots"]["relay"],
                verification=measures(report), rechecked=report["reverified"],
                reused=report["inherited"])


def install(site, *, upgrade=False, custom=None):
    if upgrade or custom:
        previous, version, _ = previous_state(site)
    else:
        previous = None
    if custom:
        material = custom.directory.resolve(strict=True)
        ticket = custom.authorization.read_bytes()
        approval = loads(ticket)
        check(approval.get("decision") == "allow_local"
              and approval.get("approved_by", "").startswith("person:")
              and approval["approved_by"][7:].strip(), "A named local owner must authorize")
    else:
        if upgrade:
            check(version["version"] == "v1", "Bundled v2 needs v1")
        material = ROOT/"contracts"/("v2" if upgrade else "v1")
        ticket = canonical_bytes(submission(material, previous, bundled=True))
    result = locked(site, SimpleNamespace(op="init" if previous is None else "publish",
                                         directory=material, ticket=ticket))
    actual = status(site)
    check(actual["proof"] == result["proof"], "Installation receipt changed")
    return actual


def run(site, name, packet, version):
    check(type(name) is str and name in PROCESSES and type(packet) is dict, "Expected package and packet")
    result = locked(site, SimpleNamespace(op="run", package=name, packet=canonical_bytes(packet)))
    for row in result["trace"]:
        check(row["method"] == version["methods"][row["leaf"]], "Published method differs")
    result.update(version=version["version"], methods=version["methods"])
    return result


def control(site, proof):
    # Archive this independent validation beside the chain. It never publishes or advances the chain.
    actual = locked(site, SimpleNamespace(op="full", proof=proof))
    raw = canonical_bytes(actual) + b"\n"
    receipt = hashlib.sha256(raw).hexdigest()
    name = "controls/" + receipt + ".json"
    put(site / name, raw)
    return dict(proof=proof, publication=actual["publication"], file=name,
                sha256=receipt, verification=measures(actual), equal=actual["equal"],
                comparisons=len(actual["comparison"]), replay=actual["detached_audit"]["replayed"])


def replay(site, proof, generation=None):
    from replay import inspect
    if generation is None:
        generation = len(history(site))-1
    return inspect(site, generation, proof)


def demo(site):
    initial = install(site)
    revised = install(site, upgrade=True)
    check(initial["version"] == "v1" and revised["version"] == "v2", "Version drift")
    full = control(site, revised["proof"])
    decisions = {}
    for name in ("standard-0304", "standard-0049"):
        packet = read(ROOT/"examples"/(name+".json"))
        chosen = run(site, "relay", packet, revised)
        answer = chosen["report"]
        expected = read(ROOT/"examples"/(name+".expected-sha256.json"))
        check(digest(answer) == expected["report_sha256"], "Recorded release decision differs")
        selected = answer["index"]
        decisions[name] = dict(index=selected, matches=True, proof=chosen["proof"],
                               selection=answer["plan"][selected] if selected >= 0 else None,
                               report_sha256=digest(answer), task=chosen["task"],
                               snapshot=chosen["snapshot"], events=[chosen["first"], chosen["last"]])
    proof = chosen["proof"]
    verified = replay(site, proof)
    return dict(initial=initial["verification"], incremental=revised["verification"],
                rechecked=revised["rechecked"], reused=revised["reused"],
                full=full, decisions=decisions, proof=proof,
                replay=verified["audit"], prefixes=verified["verified_prefixes"])


def dispatch(site, args):
    if args.op == "demo":
        return demo(site)
    if args.op == "init":
        return install(site)
    if args.op == "upgrade":
        return install(site, upgrade=True)
    if args.op == "request":
        return submission(args.directory.resolve(strict=True), history(site)[-1][-1])
    if args.op == "publish":
        return install(site, custom=args)
    if args.op == "status":
        return status(site)
    if args.op == "full":
        return control(site, history(site)[-1][-1])
    if args.op == "audit":
        return replay(site, args.proof, args.generation)
    _, version, _ = previous_state(site)
    if args.op == "run":
        raw = sys.stdin.buffer.read() if args.packet == "-" else Path(args.packet).read_bytes()
        return run(site, args.package, loads(raw), version)
    if args.op == "serve":
        # Keep both inputs and outputs in the station. The caller owns any simulator.
        check(version["version"] in ("v1", "v2"), "The joint simulation needs a pinned version")
        for line in sys.stdin.buffer:
            request = loads(line)
            check(type(request) is dict and set(request) == {"package", "packet"}, "Unexpected request")
            emit(run(site, request["package"], request["packet"], version))
        return
    raise ValueError("Unknown command")


if __name__ == "__main__":
    args = options()
    os.umask(0o077)
    dp1 = args.kernel.resolve(strict=True)
    site = args.site.resolve()
    for home in (dp1, ROOT):
        if site.is_relative_to(home) or home.is_relative_to(site):
            raise ValueError("Use a site separate from the K0 and contract packages")
    os.environ["PEN_LOCAL_DP1"] = str(dp1)
    sys.path.insert(0, str(ROOT/"lib"))
    from runtime import hashed
    from assemble import canonical_bytes, check, PACKAGES, DEVELOP, PROCESSES, put, loads, digest
    from storehouse import locked, history, read
    check(read(ROOT/"lib/meta.json") == {"manifest": PINS}, "Build manifest mismatch")
    check(hashed(ROOT/"inputs.json") == PINS, "Unrecognized input manifest")
    pins = read(ROOT/"inputs.json")
    for rel, expected in pins.items():
        check(hashed(ROOT/rel) == expected, "Changed input " + rel)
    if args.op in ("init", "demo"):
        site.mkdir(parents=True, exist_ok=False)
        (site/"owner.lock").write_bytes(b"Local Pen Lab DP1\n")
    marker = site/"owner.lock"
    check(marker.resolve(strict=True) == marker and marker.read_bytes() == b"Local Pen Lab DP1\n",
          "Expected a fresh Pen Lab station")
    with marker.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = dispatch(site, args)
        if result is not None:
            emit(result)
