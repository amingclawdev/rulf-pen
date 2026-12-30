"""Compile the frozen, linear record-to-record process subset into leaf calls."""
import copy
import hashlib
import json
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(encode(value))


def strict(data):
    def obj(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result
    def invalid(value):
        raise ValueError("nonfinite value " + value)
    return json.loads(data, object_pairs_hook=obj, parse_constant=invalid)


def ports(items, expected):
    for item in items:
        require(set(item) in ({"name", "meaning", "type"}, {"name", "meaning", "type", "required"}),
                "unsupported port attributes")
    actual = [(p["name"], p["type"], p.get("required", True)) for p in items]
    require(encode(actual) == encode(expected), "unsupported port: " + str(actual))


IN = [("packet", "record", True)]
OUT = [("report", "record", True)]
RETURN = [("exit", "text", True), ("report", "record", False)]


def compile_plan(rules, processes):
    """Validate the whole graph before executing any rule. Reject branching or implicit routing."""
    symbols = {}
    for address, doc in rules.items():
        d = doc["definition"]
        require(set(doc) == {"definition", "format", "kind"} and doc["kind"] == "rule"
                and doc["format"] == "rf-kernel/1" and
                set(d) in ({"id", "name", "meaning", "inputs", "outputs", "version"},
                           {"id", "name", "meaning", "inputs", "outputs"})
                and type(d.get("version", 1)) is int
                and d.get("version", 1) in ((1, 2) if d["id"] == "menu" else (1,)),
                "unsupported rule " + address)
        ports(d["inputs"], IN)
        ports(d["outputs"], OUT)
        symbols[address] = d["id"]

    expanded = {}
    def walk(address, parents=()):
        require(address in processes and address not in parents, "missing or cyclic call " + address)
        if address in expanded:
            return expanded[address]
        doc = processes[address]
        d = doc["definition"]
        require(set(doc) == {"definition", "steps", "format", "kind"} and
                doc["format"] == "rf-kernel/1" and doc["kind"] == "process" and
                set(d) == {"id", "entry", "exits", "routes", "output_sources", "name",
                           "meaning", "inputs", "outputs", "version"} and
                d["exits"] == ["done"] and d["version"] == 1, "unsupported process " + address)
        ports(d["inputs"], IN)
        ports(d["outputs"], OUT)
        steps = {s["id"]: s for s in doc["steps"]}
        require(len(steps) == len(doc["steps"]) == len(d["routes"]) > 0 and
                d["id"] not in steps, "ambiguous slots " + address)
        targets = {r["from"]: r["to"] for r in d["routes"]}
        require(set(targets) == set(steps) and all(set(r) == {"from", "to"} for r in d["routes"]),
                "only unconditional routes are supported")
        origin = d["id"] + ".inputs.packet"
        at = d["entry"]
        leaves = []
        while at != "exit:done":
            require(at in steps, "missing or repeated step in " + address)
            step = steps.pop(at)
            kind = step["expansion"]
            require(kind in ("rule", "call") and step["role"] == "system" and
                    set(step) == {"id", "name", "meaning", "expansion", "role", "inputs",
                                  "outputs", "sources", kind}, "unsupported step " + at)
            ports(step["inputs"], IN)
            ports(step["outputs"], RETURN if kind == "call" else OUT)
            require(step["sources"] == {"packet": {"ref": origin}}, "nonlinear source " + at)
            if kind == "call":
                leaves.extend(walk(step["call"], parents + (address,)))
            else:
                leaves.append(symbols[step["rule"]])
            origin = at + ".outputs.report"
            at = targets[at]
        require(not steps and d["output_sources"] == {"report": {"ref": origin}},
                "unreachable steps or invalid output " + address)
        expanded[address] = leaves
        return leaves

    # Names are taken from the published leaf package or the composite's declared id.
    plans = {}
    for address, process in processes.items():
        d = process["definition"]
        name = address.split("/")[0] if d["id"] == "evaluate" else d["id"]
        require(name not in plans, "duplicate exported name " + name)
        plans[name] = walk(address)
    require(len(set(symbols.values())) == len(symbols) and
            all(plans.get(name) == [name] for name in symbols.values()), "invalid leaf process binding")
    return plans


class Program:
    def __init__(self, root: Path, release, version, bridge=None):
        self.version = version
        self.bridge = bridge
        self.relay_calls = []
        self.metadata = release["versions"][version]
        self.hashes = self.metadata["methods"]
        rules, sources = {}, {}
        for key, item in self.metadata["bindings"].items():
            raw = (root / item["definition"]).read_bytes()
            source = (root / item["file"]).read_bytes()
            require(sha(raw) == item["definition_sha256"] and sha(source) == self.hashes[key],
                    "changed leaf " + key)
            rules[item["address"]] = strict(raw)
            require(rules[item["address"]]["definition"]["id"] == key, "wrong leaf " + key)
            if key == "menu":
                require(rules[item["address"]]["definition"]["version"] == int(version[1:]),
                        "menu revision does not match the selected version")
            sources[key] = (source, item["file"], item["entry"])
        processes = {address: strict((root / path).read_bytes())
                     for address, path in release["processes"].items()}
        self.plan = compile_plan(rules, processes)
        require(self.plan == release["plan"], "unexpected flow graph")
        self.methods = {}
        for name, (source, label, entry) in sources.items():
            env = {"__name__": "frozen_" + name}
            exec(compile(source, label, "exec"), env)
            self.methods[name] = env[entry]

    def evaluate(self, process, packet):
        require(type(packet) is dict, "expected one record")
        current = packet
        leaves = []
        for name in self.plan[process]:
            inputs = {"packet": current}
            outputs = self.methods[name](inputs, {})
            require(type(outputs) is dict and set(outputs) == {"report"} and
                    type(outputs["report"]) is dict, "invalid report from " + name)
            leaves.append({"name": name, "inputs": inputs, "outputs": outputs})
            current = outputs["report"]
        return {"packet": packet, "leaves": leaves, "answer": current}

    def rule(self, name, packet):
        return self.evaluate(name, packet)["answer"]

    def relay(self, packet):
        # The simulator appends forecasts to its copy after the planning call.
        call = self.evaluate("relay", copy.deepcopy(packet))
        if self.bridge is not None:
            received = self.bridge.exchange(self, call)
            call["k0"] = {k: v for k, v in received.items() if k != "report"}
            call["answer"] = received["report"]
        self.relay_calls.append(call)
        reports = [leaf["outputs"]["report"] for leaf in call["leaves"]]
        reports[-1] = call["answer"]
        return reports
