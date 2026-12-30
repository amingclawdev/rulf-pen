"""Display local runs and optionally compare the original and K0-backed result files."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys


def canonical(item):
    return json.dumps(item, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(item):
    return sha256(canonical(item)).hexdigest()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    record = dict(pairs)
    need(len(record) == len(pairs), "Duplicate field")
    return record


def load(path):
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    need(data['format'] == 'pen-lab-result/1' and data['runs'], 'Expected a simulation result')
    release = Path(__file__).with_name('release.json').read_bytes()
    need(data['release_sha256'] == sha256(release).hexdigest(), "Use the release that produced this result")
    bridged = data['relay_backend'] == 'k0-and-local'
    need(bridged or data['relay_backend'] == 'local', 'Unknown backend')
    calls = 0
    last = None
    print(f"{path.name}    {data['version']}    {data['relay_backend']}")
    print('Drop   Pen        Before      After       Turns   Switch    Trajectory')
    for item in data['runs']:
        base, final = item['base'], item['final']
        def state(record):
            if record['floor'] >= 0:
                return f"{record['floor'] * 5} ms"
            return 'pass' if record['passed'] else 'short'
        switch = '-'
        if item['relay']:
            plan = item['relay']['answer']
            if plan['index'] >= 0:
                switch = f"{plan['plan'][plan['index']][1]*20} ms"
        print(f"{item['pair']:<6} {item['scene']:<10} {state(base):<11} {state(final):<10} {final['turns']:>7.2f}   {switch:<9} {final['history'][:12]}")
        for key in ('base', 'final'):
            need(digest(item[key]['checks']) == item['decisions_sha256'][key], "Check record changed")
        need(len(item['relay_calls']) == (2 if item['relay'] else 0), 'Missing or extra relay')
        for call in item['relay_calls']:
            calls += 1
            row = call.pop('k0', None)
            need(bridged == (row is not None), 'Backend does not match receipts')
            current = call['packet']
            for step in call['leaves']:
                need(current == step['inputs']['packet'], 'Process input differs')
                current = step['outputs']['report']
            need(call['answer'] == current, 'Decision differs')
            if row is not None:
                trace = [(a['leaf'], a['packet'], a['report']) for a in row['trace']]
                need(trace == [(a['name'], digest(a['inputs']['packet']),digest(a['outputs']['report'])) for a in call['leaves']], 'K0 trace differs')
                if last:
                    need(row['snapshot']==last['snapshot'] and row['first']==last['last']+1, 'Station changed between calls')
                last = row
    need(data['relay_invocations'] == calls, 'Invocation count mismatch')
    print(f"{calls} relay calls. Times in Before / After indicate floor contact.")
    if last:
        print("Latest K0 proof for audit:",last['proof'])
    return data


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('first',type=Path)
    p.add_argument('second',nargs='?',type=Path)
    a=p.parse_args()
    first=load(a.first)
    if a.second:
        second=load(a.second)
        need({first['relay_backend'],second['relay_backend']} == {'local','k0-and-local'},'Compare one plain run and one K0 run')
        need(first['relay_invocations']>0, 'No K0 relay was needed. Include a drop such as 0304.')
        need(first['version']==second['version'], 'Versions differ')
        need(canonical(first['runs'])==canonical(second['runs']),'Decisions, scores or trajectory records differ. Compare the same releases and cases on the same machine.')
        print(f"Matched all {len(first['runs'])} trials, including decisions, scores and trajectory hashes.")


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
        sys.exit(f"Unable to verify: {exc}")
