"""Recompute one catch decision, optionally including a fresh physics run."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BUNDLED = (HERE / "runner").is_dir()
RUNNER = HERE / "runner" if BUNDLED else HERE.parents[1] / "rulf-pen-run-06"
EXAMPLES = HERE / "forecasts" if BUNDLED else HERE.parents[1] / "rulf-pen-k0-06/examples"
sys.path.insert(0, str(RUNNER))
import run


def program(release, local):
    model = run.Program(RUNNER, release, "v2")
    if local:
        path = HERE / "strategy.py"
        source = path.read_bytes()
        sys.path.insert(0, str(HERE))
        from strategy import rank
        original = model.methods["choose"]

        def choose(inputs, materials):
            result = original(inputs, materials)
            eligible = inputs["packet"]["eligible"]
            if eligible:
                best = min(eligible, key=lambda row: (rank(*row), row[0]))
                result["report"]["index"] = best[0]
            return result

        model.methods["choose"] = choose
        print("Local strategy · SHA-256", sha256(source).hexdigest())
    return model


def describe(call):
    packet, report = call["packet"], call["answer"]
    available = call["leaves"][-1]["inputs"]["packet"]["eligible"]
    chosen = report["index"]
    print(f"Opening moves previewed {packet['attempts']} | valid {packet['valid']}")
    print(f"Two-part plans {len(report['plan'])} | previewed {len(packet['tests'])}"
          f" | eligible {[row[0] for row in available]}")
    if chosen == -1:
        print("No rescue qualifies. Keep the original motion.")
    else:
        move, cut, shift, pulse = report["plan"][chosen]
        print(f"Choose #{chosen} | opening #{move} | switch at {cut * 20} ms"
              f" | phase shift {shift:+} | thumb pulse {pulse:+}")


def recorded(args, release):
    name = "standard-" + args.pair
    packet = run.strict((EXAMPLES / (name + ".json")).read_bytes())
    reference = run.strict((EXAMPLES / (name + ".expected-sha256.json")).read_bytes())
    frozen = program(release, False).evaluate("relay", packet)
    run.require(run.digest(frozen["answer"]) == reference["report_sha256"],
                "Decision differs from the frozen record")
    print("Recomputed decision on recorded forecasts. No physics was run.")
    describe(frozen)
    if args.try_rule:
        local = program(release, True).evaluate("relay", packet)
        run.require(local["leaves"][:-1] == frozen["leaves"][:-1], "Forecast inputs changed")
        describe(local)


def score(label, state):
    floor = "clear" if state["floor"] == -1 else f"{state['floor'] * 5} ms"
    print(f"{label:<12} floor {floor:<8} | turns {state['turns']:.2f} | passed {state['passed']}")
    print(" " * 13 + "trajectory SHA-256", state["history"])


def simulate(args, release):
    sim, env = run.engine()
    print("Fresh physics", env)
    seed = run.strict((RUNNER / "drops.json").read_bytes())[args.pair]

    def execute(local):
        item = run.trial(sim, program(release, local), args.pair, "standard", seed, None)
        # A local ranking is a separate experiment. Never export it as a frozen result.
        return item["base"], item["relay_calls"], item["final"]

    base, calls, final = execute(False)
    score("Previous", base)
    if calls:
        describe(calls[-1])
    score("Round 6", final)
    if args.try_rule:
        other, new_calls, candidate = execute(True)
        run.require(base == other and len(calls) == len(new_calls), "Start or trigger changed")
        for before, after in zip(calls, new_calls):
            run.require(before["packet"] == after["packet"]
                        and before["leaves"][:-1] == after["leaves"][:-1], "Earlier steps changed")
        if new_calls:
            describe(new_calls[-1])
        score("Local rule", candidate)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pair", choices=["0304", "0049"], default="0304")
    parser.add_argument("--simulate", action="store_true", help="Use prepared CPython 3.12 and MuJoCo")
    parser.add_argument("--try-rule", action="store_true", help="Also use the local strategy.py")
    args = parser.parse_args()
    run.require(not sys.flags.optimize, "Run with assertions enabled")
    release, _ = run.release_data(args.simulate)
    print("Standard pen ·", args.pair)
    (simulate if args.simulate else recorded)(args, release)


if __name__ == "__main__":
    main()
