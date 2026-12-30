#!/usr/bin/env python3
"""Run one or more known-dynamics pen simulations or call a frozen process on a JSON record."""
import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from flows import Program, digest, encode, require, sha, strict


def release_data(physics):
    data = (ROOT / "release.json").read_bytes()
    release = strict(data)
    require(release["format"] == "pen-lab-offline/1", "unrecognized release")
    files = dict(release["files"])
    if physics:
        files.update(release["inputs"])
    for name, expected in files.items():
        path = ROOT / name
        require(path.resolve() == path and path.is_relative_to(ROOT), "invalid path " + name)
        if not path.is_file():
            raise ValueError("missing " + name + " (run prepare.py first)")
        require(sha(path.read_bytes()) == expected, "file differs from release: " + name)
    return release, sha(data)


def engine():
    require(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12)
            and sys.byteorder == "little", "use a little-endian CPython 3.12 interpreter")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    import numpy as np
    import mujoco as mj
    require(np.__version__ == "2.2.6" and mj.__version__ == "3.15.0",
            "install numpy 2.2.6 and mujoco 3.15.0 from requirements.lock")
    import physics
    return physics, {"system": platform.system(), "machine": platform.machine(),
                     "python": platform.python_version(), "numpy": np.__version__,
                     "mujoco": mj.__version__}


def trial(sim, program, label, scene, seed, destination):
    program.relay_calls.clear()
    world = sim.Guard(scene)
    eye, target = world.start(seed)
    initial = world.snapshot(world.data)
    base, q = sim.control(world, program, eye)
    require(base["checks"][0]["state"] == sha(initial), "start state mismatch")
    final, z, relay, mid, _ = sim.improve(world, program, target, initial, base, q)
    reports = list(program.relay_calls)
    require((relay is None) == (sim.request(base["checks"][0]) is None), "rescue trigger mismatch")
    require(len(reports) == (0 if relay is None else 2), "unexpected relay count")
    if relay is not None:
        require(reports[0]["packet"] == dict(relay["packet"], tests=[]) and
                reports[-1]["packet"] == relay["packet"] and
                reports[-1]["answer"] == relay["answer"], "rescue record mismatch")
    if mid is None:
        require(final is base and z is q, "unselected action changed the trajectory")
    else:
        answer = relay["answer"]
        selected = answer["index"]
        require(selected >= 0 and relay["forecasts"][selected]["at_cut"] == sha(mid),
                "changeover state mismatch")
        require(final["actions"][:2] == [0, answer["plan"][selected][1]],
                "changeover tick mismatch")
        require(not base["safe"] and base["floor"] == base["checks"][0]["passive"]["floor"],
                "unexpected release condition")
    for which, stats, coords in (("base", base, q), ("final", final, z)):
        require(coords.shape == (12001, 29) and coords.dtype == sim.np.dtype("<f8") and
                sim.np.isfinite(coords).all(), "invalid coordinates")
        scored = world.score(coords, stats["touch"])
        require(all(scored[k] == stats[k] for k in scored) and
                stats["sustain"] == sim.sustain(coords, stats["touch"], stats["floor"], stats["actions"]),
                "score does not match coordinates")
        if destination is not None:
            with (destination / f"{program.version}-{scene}-{label}-{which}.npy").open("xb") as fp:
                sim.np.save(fp, coords, allow_pickle=False)
    policy = program.metadata["policy"]
    return dict(pair=label, i=int(label), scene=scene, seed=seed, eye=eye,
                policy=policy, source_policy=policy, base=base, final=final, relay=relay,
                relay_calls=reports,
                decisions_sha256={"base": digest(base["checks"]), "final": digest(final["checks"])},
                logical_steps_plus_uncached=(base["forecast_steps"] + (relay["spent"] if relay else 0)
                                             + (final["forecast_steps"] if mid is not None else 0)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=["v1", "v2"], default="v2")
    parser.add_argument("--pair", choices=["0304", "0049", "0000", "all"],
                        help="published pair number (default 0304)")
    parser.add_argument("--scene", choices=["standard", "thick", "both"],
                        help="pen diameter (default both)")
    parser.add_argument("--output-dir", type=Path, metavar="DIR",
                        help="also save uncompressed base and final coordinates in a new directory")
    parser.add_argument("--packet", metavar="PROCESS", help="read a single packet from stdin instead of simulating")
    parser.add_argument("--k0-site", type=Path)
    parser.add_argument("--k0-package", type=Path)
    parser.add_argument("--kernel", type=Path)
    parser.add_argument("--python314", metavar="PATH", help="interpreter for the optional site process")
    args = parser.parse_args()
    require(not sys.flags.optimize, "assertions must be enabled")
    if args.packet is not None and any((args.pair, args.scene, args.output_dir)):
        parser.error("--packet cannot be combined with simulation options")
    site = (args.k0_site, args.k0_package, args.kernel)
    session = nullcontext()
    if any(site) or args.python314:
        if not all(site) or args.packet is not None:
            parser.error("site simulations require --k0-site, --k0-package and --kernel together")
        from bridge import Bridge
        session = Bridge(*site, args.python314 or "python3.14")
    release, release_hash = release_data(args.packet is None)
    with session as connector:
        program = Program(ROOT, release, args.version, connector)
        out = {"format": "pen-lab-result/1", "version": args.version, "release_sha256": release_hash}
        if args.packet is not None:
            require(args.packet in program.plan, "available processes: " + ", ".join(sorted(program.plan)))
            packet = strict(sys.stdin.buffer.read())
            call = program.evaluate(args.packet, packet)
            out.update(package=args.packet, report=call["answer"], leaves=call["leaves"])
        else:
            sim, environment = engine()
            seeds = strict((ROOT / "drops.json").read_bytes())
            pairs = ["0304", "0049", "0000"] if args.pair == "all" else [args.pair or "0304"]
            scenes = ["standard", "thick"] if args.scene in (None, "both") else [args.scene]
            if args.output_dir:
                args.output_dir.mkdir(parents=True, exist_ok=False)
            runs = [trial(sim, program, pair, scene, seeds[pair], args.output_dir)
                    for pair in pairs for scene in scenes]
            out.update(environment=environment, runs=runs,
                       relay_backend=("k0-and-local" if connector else "local"),
                       relay_invocations=sum(len(r["relay_calls"]) for r in runs))
    sys.stdout.buffer.write(encode(out) + b"\n")


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, KeyError, ValueError, AssertionError, TypeError, RuntimeError) as exc:
        print(f"Cannot complete the run: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
