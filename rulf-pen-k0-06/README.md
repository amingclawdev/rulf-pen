# Rulf Pen Lab · K0 contract edition

**Change one rule. Find out which earlier checks still count.** Import the two versions of the rescue controller from round six into a fresh local K0 station. You can inspect the actual method inputs, see which checks K0 ran again, run a separate full comparison and replay the events. All work stays on your machine.

This edition uses recorded predictions as input. The companion **standalone edition** runs the physics. You can connect the editions to compare the decisions made from a fresh simulation.

## Start here

Download `rulf-k0-dp1.zip` alongside this ZIP from the same Pen Lab release. Its SHA-256 digest is `c6b30d9b7af2f86e737d63459f9ec413fd390733308c34d98ccf23d1ae9eecff`. The [same kernel files](https://github.com/amingclawdev/rulf-k0/tree/v0.1.0-dp1.contracts.1-rc.2/kit/package/kernel) also appear in K0 Contracts 1 RC 2. Use CPython 3.14 on a POSIX machine with SQLite and a local writable filesystem. The Pen Lab commands below are separate from DP1’s introductory examples. Only Python standard library modules and the unchanged K0 sources are needed. Allow a few minutes for verification. Use the same Python patch version throughout one station. No model, network access or Docker service is required.

Unpack the K0 preview and this package next to one another. Open a terminal in the folder containing this README and `pen.py`. The path passed to `--kernel` must contain `kit/package/kernel/SOURCE.json`. Point `--site` to a separate **new** folder. K0 files and the example contracts remain untouched.

```sh
python3.14 -IBS pen.py --kernel ../rulf-k0-dp1 --site ../my-pen demo > ../demo-result.json
python3.14 -m json.tool ../demo-result.json
```

The `demo` command authorizes only the bundled versions for this local exercise. Commands run locally as a single owner using separate K0 role names. Check the downloaded package before running it. Keep any private credentials and unrelated work out of your test environment.

### What to look for

1. **Initial installation.** Each rule has a method and cases. K0 attaches them on this machine, verifies the rules, steps and processes, then assembles fresh snapshots. Look for 30 positions and 364 case rows under `initial`. A rule case also runs when its bound step is verified.
2. **One revision.** Version 2 changes which combinations the menu tries, including a switch at 380 ms. Follow the binding from the menu rule to its step, then the process containing that step, then the two processes that call up the chain. Look for the five paths in `rechecked`, 27 case rows under `incremental` and 25 earlier records in `reused`.
3. **Full comparison.** The command forks a copy in memory from the same local publication. It forces all 30 checks and compares each record and its current eligibility. A record's new predecessor must point to its real event. This pointer is excluded from equality only after both predecessors have been checked. Look for `full.equal` and `full.comparisons`. The comparison file lives under the station at `full.file`. It does not advance the station. The `verify_ns` values measure time spent inside verification calls, excluding setup, physics and replay.
4. **Two real decisions.** The controller sees the recorded release forecasts for standard pens 0304 and 0049. Each call executes the four nested rules in K0. The program compares the complete returned report against its recorded digest **after** execution. 0304 chose a second move. Its second field is 15 ticks, or 300 ms. In 0049 the candidates hit too early and the controller kept the original action. That pen fell in the simulation. A correct reproduction includes the failure.
5. **Replay.** Look for `replay.ok`, equal `replay.events` and `replay.replayed`, and the sequence of checked prefixes. The replay checks the event history, receipts and recorded outputs. It does not execute the physics or rerun methods.

### Read the change

- [Original menu](contracts/v1/menu/menu.py) and [revised menu](contracts/v2/menu/menu.py). Read the [rule](contracts/v2/menu/menu.rule.json) and [cases](contracts/v2/menu/cases.json) beside them.
- [Top-level process](processes/relay/relay.process.json). [Preparation](processes/relay/prepare.process.json) calls the screening rule's process and the menu process. [Decision](processes/relay/decide.process.json) calls the recovery check and the selector. Each leaf has a step bound to one rule.
- [0304 input](examples/standard-0304.json) and [0049 input](examples/standard-0049.json). Each contains only the information available to the controller at the release decision. The last stable version had tried 195 single moves before entering this fallback.

## Inspect or repeat a decision

In the same terminal, define a short shell function for your station.

```sh
pen_station() {
  python3.14 -IBS pen.py --kernel ../rulf-k0-dp1 --site ../my-pen "$@"
}
pen_station status
pen_station run relay examples/standard-0304.json > ../decision.json
python3.14 -m json.tool ../decision.json
```

Each run appends a new task and prints a proof. Save that proof outside the station. To check what was recorded, run the following while this is still the latest task.

```sh
proof=$(python3.14 -c 'import json; print(json.load(open("../decision.json"))["proof"])')
pen_station audit "$proof" > ../replay.json
```

To check an earlier proof, add `--generation N`, where N is the generation that emitted the proof. The first generation is 0. This comparison needs a separately retained proof to detect a replacement of the entire history. You can inspect each generation under `../my-pen/history/`. A run has `request.json`, `steps.json`, `receipt.json`, `events.jsonl` and `proof.json`. An installation includes the rules, cases, grants, verification records and snapshot references under `release/`.

For the companion simulator, `demo` leaves version 2 installed. To start with version 1 instead, use `init` on another fresh station. Run `upgrade` there to advance to version 2. Close any simulation bridge before editing or auditing the same station. The bridge accepts only the two frozen releases.

## Try your own change

Here is a separate exercise in changing the selector's limit from three eligible proposals to two. It changes what the caller should request from the simulator. Treat this as an experiment with the interface. Finding out whether it improves the catch would require new forecasts and a new evaluation.

```sh
python3.14 -IBS examples/revise-limit.py ../my-change
diff -ru contracts/v1/choose ../my-change/choose
pen_station request ../my-change > ../my-authorization.json
```

The example copies the original selector, unchanged between v1 and v2. It changes the limit in the rule, method and case expectations. The diff command normally returns 1 when it shows differences. Inspect each change. For your own work you can instead supply a directory containing a complete `screen`, `menu`, `bridge` or `choose` package, or a combination of them. Each package needs its named rule, Python method and cases. Keep the packet and report ports and the shared first example compatible.

If you approve, edit **only** these three fields in `../my-authorization.json`.

| Field | What to enter |
| --- | --- |
| decision | `allow_local` |
| approved_by | A local owner name such as `person:alex` |
| reason | Why you accept the specific change for this local trial |

The request includes the current proof and the exact file hashes. A later station change or a modified input makes it stale. A local authorization records your decision. It does not establish independent authorship or provide identity verification.

```sh
pen_station publish ../my-change ../my-authorization.json > ../changed.json
pen_station full > ../comparison.json
python3.14 -m json.tool ../comparison.json
```

`publish` is local to your isolated station. No file is sent or posted. The list of rechecks follows actual binding and call edges. The independent replay uses a separate reverse walk. After a custom change, provide new input appropriate to that version. A forecast references a specific menu position. An old position can refer to a different move after a revision.

## Limits

- The native workflow covers the four rescue decisions. Five earlier rules are installed and verified separately. The simulator controls when to ask for a rescue and calculates forecasts. A full run is performed by the companion simulator.
- The importer creates a new station. It does not modify an existing K0 database, your preview checkout or a running workbench. K0 checks initial actions one by one. Later changes use the locally installed appointments. No historical permissions, database, API keys or prior verification statuses are shipped.
- A failed command may leave an incomplete generation. Retain it for diagnosis. Use a new station for a clean attempt. The lock prevents concurrent writers on one site. Use this tool only on a local filesystem with exclusive access.
- Local timing varies by host. A smaller verification count alone does not predict the duration of a complete simulation, or whether a different strategy will succeed.
- The package is an offline technical demonstration using trusted, reviewed local code. Its local role labels are for reproducing the execution, not a security boundary for untrusted programs.
