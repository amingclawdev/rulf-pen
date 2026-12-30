"""Check the published tables without a simulator or network access."""
import csv
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rows(name):
    with (HERE / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, label):
    if not condition:
        raise ValueError(label)


def main():
    scores, costs = rows("results.csv"), rows("costs.csv")
    require(len(scores) == len(costs) == 6, "Expected six comparisons")
    for number, (score, cost) in enumerate(zip(scores, costs), 1):
        require(score["round"] == cost["round"] == str(number), "Round order")
        keep, gain, loss, fail = (
            int(score[key]) for key in ("retained", "gained", "lost", "both_failed")
        )
        require(min(keep, gain, loss, fail) >= 0, "Negative count")
        require(keep + gain + loss + fail == int(score["pairs"]), "Pair count")
        require(keep + loss == int(score["previous_pass"]), "Baseline passes")
        require(keep + gain == int(score["current_pass"]), "Current passes")
        require(cost["held_out_pairs"] == score["pairs"], "Batch mismatch")
        require(cost["passed_pairs"] == score["current_pass"], "Pass mismatch")
    for key, total in (("proposal_calls", 49), ("proposal_tokens", 735583),
                       ("estimated_usd", Decimal("1.5334444"))):
        require(sum(Decimal(r[key]) for r in costs) == total, key)

    pairs, singles, labels = Counter(), Counter(), set()
    for row in rows("round6.csv"):
        label = row.pop("pair")
        require(label and label not in labels, "Missing or repeated row label")
        labels.add(label)
        require(set(row.values()) <= {"0", "1"}, "Invalid outcome flag")
        for size in ("standard", "thick"):
            singles[tuple(row[size + "_" + key] for key in
                          ("previous", "current", "same_history"))] += 1
        pairs[tuple(row["standard_" + key] == row["thick_" + key] == "1"
                    for key in ("previous", "current"))] += 1
    require(singles == {("1", "1", "1"): 2038, ("0", "1", "0"): 4,
                        ("0", "0", "1"): 6}, "Single trials or history flags")
    for flags, key in [((True, True), "retained"), ((False, True), "gained"),
                       ((True, False), "lost"), ((False, False), "both_failed")]:
        require(pairs[flags] == int(scores[-1][key]), "Round six " + key)

    checks = rows("checks.csv")
    menu = json.loads((HERE / "menu-change.json").read_text(encoding="utf-8"))
    redo = [r for r in checks if r["local_action"] == "recheck"]
    require(len(checks) == 30 and len(redo) == len(set(menu["rechecked"])) == 5,
            "Verification scope")
    require(sum(r["local_action"] == "reuse" for r in checks) == 25, "Reuse")
    require(all(r["same_result"] == r["qualified"] == "1" for r in checks),
            "Outcome or eligibility mismatch")
    for group, count in ((checks, 364), (redo, 27)):
        require(sum(int(r["full_case_rows"]) for r in group) == count, "Case rows")
    print("Consistent: six summaries, proposal totals, 1,024 final pairs, 30 checks.")


if __name__ == "__main__":
    main()
