"""Make an editable proposal. This helper cannot approve it or access K0."""
import json
from pathlib import Path
import sys


def save(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, separators=(",", ":"), ensure_ascii=False)
        handle.write("\n")


if len(sys.argv) != 2:
    raise SystemExit("Usage: python3.14 -IBS examples/revise-limit.py NEW_DIRECTORY")
package = Path(__file__).resolve().parents[1]
src = package/"contracts/v1/choose"
out = Path(sys.argv[1]).resolve()
if out.is_relative_to(package):
    raise SystemExit("Choose a working directory outside the package.")
out.mkdir(exist_ok=False)
leaf = out/"choose"
leaf.mkdir()
doc = json.loads((src/"choose.rule.json").read_bytes())
text = doc["definition"]["meaning"]
method = (src/"choose.py").read_text(encoding="utf-8")
if text.count('"limit":3') != 1 or method.count("'limit': 3") != 1:
    raise ValueError("Expected the shipped selection rule and method.")
doc["definition"]["meaning"] = text.replace('"limit":3', '"limit":2')
save(leaf/"choose.rule.json", doc)
(leaf/"choose.py").write_text(method.replace("'limit': 3", "'limit': 2"), encoding="utf-8")

# This is an explicit change to the limit requested at the interface. Keep every
# independently recorded selection and plan. Derive no answer from method execution.
suite = json.loads((src/"cases.json").read_bytes())
for case in suite["cases"]:
    record = case["outputs"]["report"]
    if record["limit"] != 3:
        raise ValueError("Unexpected prior limit.")
    record["limit"] = 2
save(leaf/"cases.json", suite)
print("Draft only. Inspect the rule, method and case changes in", leaf)
