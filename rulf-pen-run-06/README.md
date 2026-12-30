# Rulf Pen Lab · Run without K0

Drop a simulated pen into a fixed wrist hand. The program computes two trajectories from the same release. First it runs the previous controller. If that controller's release forecasts leave no workable move, the Round 6 controller can try a two-part catch.

Start with pair **0304**. Then try **0049** and **0000**. These are disclosed reproduction examples chosen after evaluation. They cannot estimate a new success rate. The runner starts with the three seeds in [drops.json](drops.json) and computes the physical states, decisions and scores locally. It needs no K0 installation, historical results, videos, model calls or account.

## Prepare once

Use a little-endian CPython 3.12 environment. Run the following from the folder containing this README. The original reference machine used CPython 3.12.7 on macOS arm64 with NumPy 2.2.6 and MuJoCo 3.15.0. Platform and math-library differences can change contact dynamics, including which action is selected. Compare exact trajectory hashes on a matching build.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python -IBS prepare.py --fetch
python -IBS prepare.py --check
```

The fetch step uses curl to retrieve three pinned files from the [upstream Unitree directory](https://github.com/Trinkle23897/beating-neural-nets/tree/bbf62bc062c414a93d293769867ca0a9adfae2ae/unitree). It checks their SHA-256 hashes and rebuilds the 365-byte starting program with the frozen adjustments. If the upstream files are already available, replace the fetch step with the following command. Supply a directory containing `365b.py`, `eval.py` and the complete `scene.npz` with Git LFS data materialized.

```sh
python -IBS prepare.py --from-dir /path/to/unitree
```

For a fully offline setup, use a prepared environment or install from a matching wheel directory with `python -m pip install --no-index --find-links /path/to/wheels -r requirements.lock`. The simulation itself makes no network requests. Leave Python assertions enabled.

## Run a drop

```sh
python -IB run.py --pair 0304 --scene standard > drop.json
python -c 'import json; r=json.load(open("drop.json"))["runs"][0]; print({k:{s:r[k][s] for s in ("touch","floor","turns","passed","actions","history")} for k in ("base","final")})'
```

One run writes one JSON document to standard output. On a failed check the program exits nonzero with diagnostics on standard error. A simulated failure to catch the pen is a valid observation and has `passed=false`.

Run all three pairs on both diameters and save raw coordinates in a **new** directory. You can also run the earlier menu on the same releases.

```sh
python -IB run.py --version v2 --pair all --scene both --output-dir traces-v2 > v2.json
python -IB run.py --version v1 --pair all --scene both > v1.json
```

- `--pair` accepts `0304`, `0049`, `0000` or `all`. The default is `0304`.
- `--scene` accepts `standard` (16 mm), `thick` (17.6 mm) or `both` (default).
- `--version` chooses the Round 6 menu, with `v2` selected by default. Both versions share the previous Round 5 controller, reported as `base`. For each version, `final` is the result with that version's rescue path available. Compare `base` to `final` to study the rescue. Compare matched `final` records to study the menu change.
- `--output-dir` saves a pair of NumPy files for each run. For example, `v2-standard-0304-final.npy` contains 12,001 rows of 29 little-endian float64 coordinates. The first 22 are hand joint positions, followed by the pen center and its quaternion in w, x, y, z order. Initial state is row zero.

## Read a result

Use the entries in `runs`. Each contains the pair label, seed, scene and initial noisy camera reading. The simulation uses the current integration state, known pen geometry and a deterministic forward model in addition to this camera reading. This is the known-dynamics extension of the one-look challenge. The physical horizon is 60 seconds.

| Field | Meaning |
| --- | --- |
| `base.checks`, `final.checks` | Decisions in chronological order. Tick duration is 20 ms. A committed rescue has two initial actions and resumes ordinary checks at tick 48. |
| `actions` within either result | Control ticks at which interventions began. Multiply by 20 for milliseconds. |
| `touch`, `floor` within either result | First detected hand contact and first floor contact in 5 ms physics steps. Missing contact is null and missing floor contact is −1. |
| `turns` | Absolute net horizontal rotation up to the first floor contact, or to the end of the run. Reversals cancel. |
| `safe`, `passed`, `sustain.sustained` | Safety requires hand contact and no floor contact. Passing also requires at least ten net turns. Sustained spin additionally requires three net turns in the last ten seconds. |
| `history` | SHA-256 of all 12,001 × 29 coordinate values in C order, excluding the NumPy file header. |
| `decisions_sha256` | Hashes of the two complete check lists, using compact UTF-8 JSON with sorted keys. |
| `relay` | Null if the rescue trigger never fired. Otherwise it holds the computed forecast packet, decision and projection details. An answer index of −1 means keep the previous action. |
| `relay_calls` | Empty if untriggered. Otherwise the first call plans with empty tests and the second decides with the measured forecast prefix. Each records the packet, answer and the four actual leaf inputs and outputs. |
| `policy`, `source_policy` | Identity of the original controller from which the selected release was exported. The new runner's file manifest is identified by the top-level `release_sha256`. |

To check the coordinate digest, compare this output with the corresponding `final.history` field.

```sh
python -c 'import hashlib,numpy as np; q=np.load("traces-v2/v2-standard-0304-final.npy",allow_pickle=False); print(hashlib.sha256(q.tobytes()).hexdigest())'
```

## What is generated

[release.json](release.json) identifies the original contracts, methods and case suites, the included process declarations, and the derived execution order. The loader validates unconditional system calls, their packet and report connections, and the final exit. Missing, branching, cyclic or unsupported steps stop compilation. The included methods are the original Python files. Only the menu differs between the two versions. Case suites and old station permissions are excluded from this runner.

[physics.py](physics.py) is generated from the Round 6 simulation functions with the prior-run lookup paths removed. The physical model, contact detection, scoring and limited projections run outside the rule graph. The rescue considers only predictions made from release. It first asks [relay](definitions/relay/relay.process.json) for a menu, then forecasts combinations in order. It checks each forecast locally against the frozen bridge rule to know when to stop, and submits the tested prefix to the complete relay for selection. If no action is chosen, both outputs share the computed trajectory.

For a single rule or process, pass the **packet object itself** on standard input. Packet mode needs only Python's standard library and the shipped program files. Use the exact record formats in the definitions.

```sh
printf '%s\n' '{"tick":0,"floor":100,"turns":0,"changes":0}' | python -IB run.py --packet sense
```

The ninth rule, `final`, counts two complete sets of 1,024 paired observations. It is available via `--packet final` with a complete [input record](definitions/final/final.rule.json). The three disclosed examples do not satisfy that rule's sample-size requirement. Their individual outcomes come from the physical scoring functions.

## Optional comparison with a local K0 site

For the same forecasts to drive a K0 decision, put `rulf-pen-run-06`, `rulf-pen-k0-06` and `rulf-k0-dp1` side by side. Use the contract edition's README to initialize a separate site. Its `demo` leaves v2 installed. Run the following inside `rulf-pen-run-06` with the CPython 3.12 environment active and CPython 3.14 available for the separate site process.

```sh
python -IB run.py --version v2 --pair all --scene both \
  --k0-package ../rulf-pen-k0-06 --kernel ../rulf-k0-dp1 \
  --k0-site ../my-pen --python314 python3.14 > joined.json
```

This option appends tasks to the local site. Use an exclusive local site and keep its proofs. The bridge starts only on a real rescue trigger and holds the site for the remaining calls. Each planning or selection call executes the relay on both sides. The bridge checks the installed version and all nine method digests, the relay event span, per-leaf inputs and outputs, and the complete report. It uses the K0 report after these checks. A mismatch stops the run. The bridge does not automatically retry. Each `relay_calls` entry includes the returned `k0` receipt. A zero `relay_invocations` count means no K0 comparison took place.

Use `--version v1` only with a frozen v1 site. For changed rules, follow the contract edition's local verification workflow. The joint runner accepts only the two frozen releases.

## Read and compare the records

For a compact table, run `python -IBS see.py v2.json`. A time in the table means the pen reached the floor. The switch marks the start of the second move. The last column abbreviates the digest of the raw final trajectory.

To compare all three pairs, use `--pair all` for **both** runs, one standalone and one with the site flags above. Keep the full version and the two scenes identical. Then run `python -IBS see.py v2.json joined.json`. It checks the per-leaf record digests in the K0 receipts and compares the complete simulated results after separating the extra receipts. Keep the terminal proof for an independent K0 replay. The file comparison and the event replay are separate checks. Before changing the station again, replay from the runner folder using the last proof printed by the comparison.

```sh
python -IBS see.py v2.json joined.json > comparison.txt
proof=$(awk '/Latest K0 proof for audit/{print $NF}' comparison.txt)
python3.14 -IBS ../rulf-pen-k0-06/pen.py --kernel ../rulf-k0-dp1 --site ../my-pen audit "$proof" > replay.json
python3.14 -m json.tool replay.json
```

Look for `ok` and an empty `differences` list under `audit`. A station with no real rescue call has no new joint proof.

For the source of each external input see [Upstream](UPSTREAM.md). The two downloads share [a release identity](BASELINE.json).
