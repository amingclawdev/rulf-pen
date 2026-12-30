# Rulf Pen Lab

**Can a controller rescue a falling pen without losing a single earlier win?**

On one simulated release, the round-five controller tried 195 moves in preview. Every one predicted a drop. The pen hit the floor at **355 ms**. In round six the controller could switch moves mid-catch. On the same start it switched at **300 ms** and finished a minute with **30.41 net turns**.

[Download the preview](https://github.com/amingclawdev/rulf-pen/releases/tag/v0.6.1-preview.2) · [Run the physics](rulf-pen-run-06/README.md) · [Change a rule](rulf-pen-k0-06/README.md) · [Inspect six rounds](experiments/README.md)

This is a CPU MuJoCo extension of [Jiayi Weng’s pen experiment](https://trinkle23897.github.io/beating-neural-nets/). It uses simulated state, forecasts and known pen geometry. The original challenge supplied one noisy observation. The results here apply to this extension only. There was no physical robot test.

[Rulf website](https://rulf.dev/) · [Watch the catch](https://rulf.dev/lab/) · [K0 kernel](https://github.com/amingclawdev/rulf-k0/tree/v0.1.0-dp1.contracts.1-rc.2) · [Dana case and data](https://github.com/amingclawdev/rulf-dana/tree/main) · [Protocol draft](https://rulf.dev/lab/protocol) · [Roadmap](https://rulf.dev/#roadmap)

## Start with a single catch

[Download Catch](https://github.com/amingclawdev/rulf-pen/releases/download/v0.6.1-preview.2/rulf-pen-catch-06.zip) or use the [example](examples/catch/README.md) in this checkout. With Python 3.10+ and no other packages, recompute the choice on saved forecasts. Try an editable ranking against the original.

```sh
# From the source checkout
python3 -IBS examples/catch/catch.py --try-rule
```

Inside the Catch ZIP, run `python3 -IBS catch.py --try-rule` instead. To simulate the motion from scratch, run `bash simulate.sh --try-rule` in the folder containing the example. Review the [setup and prerequisites](examples/catch/README.md) before the first download.

## Try the full project

Download the ZIPs below from **Assets** on [the tagged release](https://github.com/amingclawdev/rulf-pen/releases/tag/v0.6.1-preview.2). Check their SHA-256 digests against `SHA256SUMS` and unzip them side by side. If you cloned this tag, the two Pen Lab folders are already present. Keep the K0 runtime next to them. Both paths work without model calls.

| Goal | What to get | Result |
| --- | --- | --- |
| Simulate without K0 | [Python runner](https://github.com/amingclawdev/rulf-pen/releases/download/v0.6.1-preview.2/rulf-pen-run-06.zip) | Three starts, two pen sizes each, with earlier and revised motion |
| Inspect a rule edit | [Contract edition](https://github.com/amingclawdev/rulf-pen/releases/download/v0.6.1-preview.2/rulf-pen-k0-06.zip) and [matching K0 DP1](https://github.com/amingclawdev/rulf-pen/releases/download/v0.6.1-preview.2/rulf-k0-dp1.zip) | Local verification, scope of the change and replay |
| Recompute the tables | [Six-round records](https://github.com/amingclawdev/rulf-pen/releases/download/v0.6.1-preview.2/rulf-pen-records-06.zip) | Run `python3 -IBS check.py` inside the records folder |

**Reproducing the experiment.** The [kernel source used in this experiment](https://github.com/amingclawdev/rulf-k0/tree/v0.1.0-dp1.contracts.1-rc.2/kit/package/kernel) also ships with the newer K0 developer preview. For these exercises, use the matching DP1 archive in the table above.

### 1. Watch the decisions in the runner output

Use CPython 3.12 and curl. Run these commands from the parent directory.

```sh
cd rulf-pen-run-06
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -IBS prepare.py --fetch
.venv/bin/python -IB run.py --version v2 --pair all --scene both > local.json
.venv/bin/python -IBS see.py local.json
cd ..
```

Setup retrieves three [upstream inputs](rulf-pen-run-06/UPSTREAM.md) at a pinned revision. Review the sources before running them. An offline option is documented in the [runner guide](rulf-pen-run-06/README.md). Our reference environment was macOS arm64, CPython 3.12.7, MuJoCo 3.15.0 and NumPy 2.2.6. Different builds can change simulated contacts.

| Example | Standard pen | Thick pen |
| --- | --- | --- |
| 0304 | Saved with a switch at 300 ms | Saved with a switch at 240 ms |
| 0049 | Still falls | Still falls |
| 0000 | Prior success preserved | Prior success preserved |

These examples were selected after evaluation. Their purpose is to reproduce a save, a loss and an unchanged success. Use the full paired records to assess performance.

### 2. Find out which checks still apply

Use CPython 3.14 with SQLite on a POSIX host and a new writable station directory. The demo reads two sets of recorded forecasts. It has no physics dependency.

```sh
cd rulf-pen-k0-06
python3.14 -IBS pen.py --kernel ../rulf-k0-dp1 --site ../my-pen demo > demo.json
python3.14 -m json.tool demo.json
cd ..
```

The demo installs nine rules and twelve processes. A [menu edit](experiments/menu-change.json) changes one rule, the step bound to it, its containing process and two callers. Five locations run again. The other 25 retain their evidence. A separate full check compares results and eligibility at all 30 locations. The [individual records](experiments/checks.csv) show the difference.

### 3. Compare both paths, then try a different change

Run this from the parent directory after steps 1 and 2, before editing the station. The commands here use the Python environment created in step 1. This guide calls the standalone file `local.json`. The [runner guide](rulf-pen-run-06/README.md#optional-comparison-with-a-local-k0-site) calls it `v2.json`.

```sh
cd rulf-pen-run-06
.venv/bin/python -IB run.py --version v2 --pair all --scene both \
  --k0-package ../rulf-pen-k0-06 --kernel ../rulf-k0-dp1 \
  --k0-site ../my-pen --python314 python3.14 > joined.json
.venv/bin/python -IBS see.py local.json joined.json > comparison.txt
cat comparison.txt
proof=$(awk '/Latest K0 proof for audit/{print $NF}' comparison.txt)
python3.14 -IBS ../rulf-pen-k0-06/pen.py --kernel ../rulf-k0-dp1 --site ../my-pen audit "$proof" > replay.json
python3.14 -m json.tool replay.json
cd ..
```

Look for all six comparisons to match, then check that `audit` reports `ok` with an empty `differences` list. Both paths compute the rescue decision from fresh forecasts. The simulator uses K0’s result after checking agreement. The four rescue rules execute in K0. The physics remains in the runner.

### 4. Try an edit on your own station

The [selector exercise](rulf-pen-k0-06/README.md#try-your-own-change) changes a reported limit from three to two. This checks how a rule change propagates. It does not assign the edit a new success rate. The joint runner accepts only frozen versions, so finish step 3 first.

From the parent directory, enter the contract folder and define the helper in the same terminal.

```sh
cd rulf-pen-k0-06
pen_station() {
  python3.14 -IBS pen.py --kernel ../rulf-k0-dp1 --site ../my-pen "$@"
}
```

Continue at [Try your own change](rulf-pen-k0-06/README.md#try-your-own-change) in the contract guide. The `diff` command should show three changed files and return status 1. Review the definition, method and cases before approving anything. Only grant the stated local change if it matches your intent.

After the guide's local `publish` and `full` commands, keep your original `changed.json`. Use its proof to replay the history in the same terminal.

```sh
proof=$(python3.14 -IBS -c 'import json; print(json.load(open("../changed.json"))["proof"])')
pen_station audit "$proof" > ../changed-audit.json
python3.14 -m json.tool ../changed-audit.json
```

## What the experiment measured

Each round compared two controllers on the same starts. A pair passed only when both pen sizes passed. Round six finished **1,020/1,024** against 1,017/1,024 on that batch, gaining three pairs and losing none. Four pairs still failed. Earlier rounds include regressions.

The menu edit above was a separate comparison inside round six. Both drafts already allowed the 300 ms switch. Both passed 58 of 60 development pairs. The recorded K0 verification calls took 1.266 seconds for the local checks and 18.083 seconds for the full check. Those measurements concern this one edit. They exclude development, physical simulation and replay.

- [Six-round outcomes and limitations](experiments/README.md)
- [Proposal tokens, cost estimates and elapsed time](experiments/costs.csv)
- [All 1,024 paired outcomes from round six](experiments/round6.csv)
- [Clean installation comparison](experiments/acceptance.json)

## Another kind of rule change

Who can add a new requirement? [Dana’s case](https://rulf.dev/dana#why-stop) follows a reviewer who turned a question into an extra assignment. The [recorded comparisons](https://github.com/amingclawdev/rulf-dana/tree/main) come from a separate script experiment outside K0.

## Rebuild the archives

The [shared identity](identity.json) pins the controller, method and process digests to round six, revision v2. The release tag versions the distribution. To rebuild the four Pen Lab archives, run `python3 -IBS tools/package.py ../pen-dist` from this repository with CPython 3.12 or newer. Choose a new output directory. The tool checks source manifests and prints the file digests. The companion K0 runtime and protocol draft are distributed separately in the same release.

## License

Original Pen Lab material is available under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) and [third-party credits](THIRD_PARTY.md). Runtime, protocol draft and upstream inputs retain their respective terms.
