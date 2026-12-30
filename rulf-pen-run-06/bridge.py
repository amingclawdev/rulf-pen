"""Optional bridge to a separately imported, frozen, local site."""
from pathlib import Path
import re
import subprocess

from flows import digest, encode, require, strict


class Bridge:
    def __init__(self, site, package, kernel, python314):
        self.command = [python314, "-IBS", str(Path(package).resolve() / "pen.py"),
                        "--kernel", str(Path(kernel).resolve()), "--site", str(Path(site).resolve()),
                        "serve"]
        self.child = None
        self.last = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        if self.child is None:
            return
        try:
            self.child.stdin.close()
            tail = self.child.stdout.read()
        finally:
            self.child.stdout.close()
            code = self.child.wait()
        if exc_type is None:
            require(code == 0 and not tail, "site failed to close cleanly")

    def exchange(self, program, call):
        if self.child is None:
            self.child = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        line = encode({"package": "relay", "packet": call["packet"]}) + b"\n"
        self.child.stdin.write(line)
        self.child.stdin.flush()
        response = self.child.stdout.readline()
        require(response.endswith(b"\n"), "site returned no complete receipt")
        row = strict(response)
        require(row["package"] == "relay" and row["version"] == program.version
                and row["methods"] == program.hashes, "wrong release or method set")
        for key in ("proof", "snapshot"):
            require(re.fullmatch("[0-9a-f]{64}", row[key]), "invalid " + key)
        require(row["last"] == row["tip"][0] == row["first"] + 21, "unexpected relay event span")
        require(re.fullmatch("[0-9a-f]{64}", row["tip"][1]), "invalid tip")
        if self.last is not None:
            require(row["snapshot"] == self.last["snapshot"] and row["first"] == self.last["last"] + 1
                    and int(row["generation"]) == int(self.last["generation"]) + 1
                    and row["task"] != self.last["task"], "site changed or events skipped")
        trace = [{"depth": 2, "leaf": leaf["name"], "method": program.hashes[leaf["name"]],
                  "packet": digest(leaf["inputs"]["packet"]),
                  "report": digest(leaf["outputs"]["report"])} for leaf in call["leaves"]]
        require(encode(trace) == encode(row["trace"]), "site and local step digests disagree")
        require(encode(call["answer"]) == encode(row["report"]), "site and local reports disagree")
        self.last = row
        return row
