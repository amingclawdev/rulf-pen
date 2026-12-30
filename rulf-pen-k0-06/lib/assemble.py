"""Fresh local installation and incremental verification over the unmodified DP1 ports."""
from pathlib import Path
from time import perf_counter_ns
from contextlib import nullcontext
from hashlib import sha256
import sys

from rf_kernel import appointments, executor, install_access, runner
from rf_kernel.canonical import canonical_bytes, digest, loads
from rf_kernel.loader import load_files
from rf_kernel.store import Event, FORMAT

INSTALLER = "agent:pen_local_installer"
WRITER = "agent:pen_local_editor"
ATTACHER = "agent:pen_local_binder"
VERIFIER = "agent:pen_local_verifier"
PUBLISHER = "agent:pen_local_publisher"
LEGACY = ("sense","act","recover","tune","final")
DEVELOP = ("screen","menu","bridge","choose")
PACKAGES = {pkg:f"{pkg}/{pkg}.rule.json" for pkg in LEGACY+DEVELOP}
GROUPS = {"prepare":DEVELOP[:2], "decide":DEVELOP[2:], "relay":("prepare","decide")}
PROCESSES = {pkg: f"{pkg}/evaluate.process.json" for pkg in PACKAGES}
PROCESSES.update({pkg:f"relay/{pkg}.process.json" for pkg in GROUPS})
VERIFY = {}
for pkg, rule in PACKAGES.items():
    process = PROCESSES[pkg]
    VERIFY.update({rule:rule, process+"#judge":rule, process:process})
VERIFY.update({PROCESSES[p]:PROCESSES[p] for p in GROUPS})
legacy_manifest = Path(__file__).with_name("legacy.sha256")
legacy_bytes = legacy_manifest.read_bytes()
if (legacy_manifest.resolve(strict=True) != legacy_manifest or
        sha256(legacy_bytes).hexdigest()!="3f24c1663529145580ecc080d7d6690dc6fcaaddf764678013a5fcc61c0375f3"):
    raise RuntimeError("Unexpected legacy manifest")
PIN = {n:h for h,n in (x.split() for x in legacy_bytes.decode("ascii").splitlines())}
if len(legacy_bytes.splitlines())!=15 or set(PIN)!={f"{p}/{n}" for p in LEGACY for n in
                                                    (p+".rule.json",p+".py","cases.json")}:
    raise RuntimeError("Expected three exact legacy files per package")

def impacted(files, leaves):
    # Only binding and call edges of the actual submitted definitions establish scope.
    dirty = {PACKAGES[p] for p in leaves}
    while True:
        previous = len(dirty)
        for process in PROCESSES.values():
            for st in loads(files[process])["steps"]:
                if st.get("call",st.get("rule")) in dirty:
                    dirty.add(process)
                    if "rule" in st:
                        dirty.add(process+"#"+st["id"])
        if len(dirty) == previous:
            break
    check(dirty<=set(VERIFY),"Unexpected dependency outside the checked graph")
    return {a:b for a,b in VERIFY.items() if a in dirty}


def totals(ns,counts):
    def measure(paths):
        selected=[p for p in paths if p in ns]
        return dict(commands=len(selected),cases=sum(counts[p] for p in selected),ns=sum(ns[p] for p in selected))
    return dict(**measure(VERIFY),per_node_ns=ns)


def check(value, reason):
    if not value:
        raise ValueError(reason)


def raw_hash(raw):
    return sha256(raw).hexdigest()


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)


def save(path, obj):
    put(path, canonical_bytes(obj) + b"\n")


def package(ident, meaning, rules=(), processes=(), protocols=(), public=()):
    return dict(format="rf-kernel/1", kind="protocol", id=ident, version=1,
                name=ident.title(), meaning=meaning, rules=list(rules),
                processes=list(processes), protocols=list(protocols), public=list(public))


def governed(pkg, appointments):
    return dict(format="rf-kernel/1",kind="rule",definition=dict(
        id="holders",name="Appointments",meaning="Local grants for this fresh Pen Lab station.",
        inputs=[],outputs=[],governs=dict(format="rf-appointments/1",package=pkg,appointments=appointments)))


def examples(samples):
    # DP1 verify judges each caller on declared child exits. Separately run the actual stack.
    cases={pkg:dict(id="report",inputs=samples[addr][0]["inputs"],
                    outputs=samples[addr][0]["outputs"],exit="done") for pkg,addr in PACKAGES.items()}
    for group,(a,b) in GROUPS.items():
        x,y=cases[a],cases[b]
        check(canonical_bytes(x["outputs"]["report"])==canonical_bytes(y["inputs"]["packet"]),
              "first examples must connect at "+b)
        cases[group]=dict(id="chain",inputs=x["inputs"],outputs=y["outputs"],exit="done",
                          steps={c:dict(cases[c]["outputs"],exit="done") for c in (a,b)})
    return cases

def roles():
    grants={}
    for pkg,addr in PACKAGES.items():
        process=PROCESSES[pkg]
        grants[pkg]=dict(verify={p:VERIFIER for p in (addr,process+"#judge",process)})
        if pkg in DEVELOP:
            grants[pkg].update(write={addr:WRITER},attach={addr:ATTACHER, process:ATTACHER},
                               publish={pkg:PUBLISHER})
    nodes=[PROCESSES[p] for p in GROUPS]
    grants["relay"]=dict(attach={p:ATTACHER for p in nodes},verify={p:VERIFIER for p in nodes},
                         publish={"relay":PUBLISHER})
    return grants

def authorized_materials(root, approval, previous, prior=None):
    initial = prior is None
    check(root.resolve(strict=True)==root and root.is_dir(),"physical release directory required")
    review=loads(approval)
    check(set(review)=={"decision","approved_by","reason","previous","files"} and
          review["decision"]=="allow_local" and review["previous"]==previous and
          all(type(review[k]) is str and review[k].strip() for k in ("approved_by","reason")) and
          review["approved_by"] not in {VERIFIER,"agent:pen_local_operator",WRITER,ATTACHER,PUBLISHER,INSTALLER},
          "missing, conflicted or stale authorization")
    present={p.name for p in root.iterdir()}
    check(present==set(PACKAGES) if initial else bool(present) and present<=set(DEVELOP),
          "initial nine packages or a nonempty subset of four development packages")
    names=lambda x:[f"{x}/{x}.rule.json",f"{x}/{x}.py",f"{x}/cases.json"]
    submitted={}
    for pkg in sorted(present):
        check((root/pkg).resolve()==root/pkg and {p.name for p in (root/pkg).iterdir()}==
              {n.split("/")[1] for n in names(pkg)}, "unexpected package content")
        for name in names(pkg):
            check((root/name).resolve(strict=True)==root/name and (root/name).is_file(),"physical file required")
            submitted[name]=(root/name).read_bytes()
    check(review["files"]=={key:raw_hash(raw) for key,raw in submitted.items()},"approved bytes differ")
    materials=dict(submitted)
    if prior:
        check(any(raw!=(prior/"source"/name).read_bytes() for name,raw in submitted.items()),
              "empty revision")
        for pkg in PACKAGES:
            for name in names(pkg):
                if name not in materials:
                    materials[name]=(prior/"source"/name).read_bytes()
    check(all(raw_hash(materials[n])==h for n,h in PIN.items()),"legacy bytes changed")
    return materials,review


def preflight(sources):
    inputs,outputs={"packet":"record"},{"report":"record"}
    for addr in PACKAGES.values():
        spec=sources[addr]
        check("governs" not in spec and "members" not in spec,"system rule cannot add authority or members")
        for side,ports in (("inputs",inputs),("outputs",outputs)):
            check({p["name"]:p["type"] for p in spec[side]}==ports and len(spec[side])==len(ports) and
                  all(p.get("required",True) is True for p in spec[side]), f"unexpected {addr} {side}")


def stage(release, materials):
    project=release/"project"
    files,methods,suites={},{},{}
    for name,raw in materials.items():
        put(release/"source"/name,raw)
    for pkg,addr in PACKAGES.items():
        files[addr],methods[addr],suites[addr]=(materials[n] for n in (addr,pkg+"/"+pkg+".py",pkg+"/cases.json"))
    sources={addr:loads(raw)["definition"] for addr,raw in files.items()}
    preflight(sources)
    grants=roles()
    declarations={}
    for pkg in PACKAGES:
        rules=[pkg]
        if pkg in grants:
            rules.append("holders")
            declarations[pkg+"/holders.rule.json"]=governed(pkg,grants[pkg])
        declarations[pkg+"/protocol.json"]=package(pkg,"Isolated "+pkg+" evaluation.",
             rules=rules,processes=["evaluate"],public=["evaluate"])

    declarations["relay/protocol.json"]=package("relay","Native two-level composition.",
        rules=["holders"],processes=GROUPS,public=GROUPS)
    declarations["relay/holders.rule.json"]=governed("relay",grants["relay"])
    for address in PROCESSES.values():
        files[address]=(Path(__file__).resolve().parent.parent/"processes"/address).read_bytes()
    files.update({k:canonical_bytes(v) for k,v in declarations.items()})
    tree=load_files(files,strict=True)
    check(not tree.errors,tree.errors)
    for pkg in grants:
        rel=pkg+"/protocol.json"
        requires=[pkg+"/holders.rule.json"]
        if pkg=="relay":
            requires.extend(PROCESSES[p] for p in DEVELOP)
        protocol=dict(declarations[rel],format="rf-protocol/2",requires={a:tree.node(a).interface_digest for a in requires})
        files[rel]=canonical_bytes(protocol)
    tree=load_files(files,strict=True)
    check(not tree.errors,tree.errors)
    check({p:a["appointments"] for p,a in appointments.policies(tree).items()}==grants,"permissions")
    for name,raw in files.items():
        put(release/"definitions"/name,raw)
    samples={p:loads(raw)["cases"] for p,raw in suites.items()}
    for pkg,case in examples(samples).items():
        suites[PROCESSES[pkg]]=canonical_bytes(dict(cases=[case]))+b"\n"
    entries,case_ids={},{}
    for path, raw in suites.items():
        cases = executor.read_cases(raw.decode(), path)
        executor.check_case_shapes(cases, tree, path)
        case_ids[path] = [c["id"] for c in cases]
        def artifact(where, data):
            put(project / where, data)
            return dict(location=where, digest=raw_hash(data))
        entry = dict(cases=artifact("cases/" + path, raw))
        if path in methods:
            source = methods[path]
            runner.check(source.decode())
            method = artifact("methods/" + path.removesuffix(".rule.json") + ".py", source)
            method.update(language="python", entry="run", interpreter=runner.INTERPRETER)
            entry.update(rule=path, interface_digest=tree.rules[path].interface_digest, method=method)
        else:
            entry.update(process=path, subtree_digest=tree.subtree[path])
        entries[path] = entry
    save(project / "index.json", dict(format=1, project="pen-lab", entries=list(entries.values())))
    return files, entries, case_ids


def release_into(k, release, materials, review, policy, prior=None, revision=1):
    files,entries,ids=stage(release,materials)
    initial=prior is None
    if initial:
        changed=list(files)
        tests=dict(VERIFY)
    else:
        changed=[a for a,v in files.items() if v!=(prior/"definitions"/a).read_bytes()]
        check(set(changed)<={PACKAGES[p] for p in DEVELOP},"immutable declarations or interfaces changed")
        old=loads((prior/"mandate.json").read_bytes())
        touched=[p for p in DEVELOP if PACKAGES[p] in changed or entries[PACKAGES[p]]!=old["entries"][PACKAGES[p]]]
        check(touched,"empty revision")
        tests=impacted(files,touched)
        check(all(entries[a]==old["entries"][a] for a in entries if a not in tests),"closed dependency changed")
    mandate=dict(purpose="New local installation" if initial else "Local revision",
        definitions={p:raw_hash(v) for p,v in files.items()},entries=entries,review=digest(review),
        interpreter=runner.INTERPRETER,grants=roles(),policy=policy)
    save(release/"mandate.json",mandate)
    carriers=[]
    if initial:
        k.store.append(Event("bootstrap","bootstrap",None,{"format":FORMAT}))
    def carrier(label,pub):
        b=k.start(label+" "+digest(review),publication=pub,actor=INSTALLER if initial else PUBLISHER)
        birth=dict(id=b.task,created_seq=b[0]["seq"],hash=b[0]["hash"])
        carriers.append(birth)
        return birth
    def grant(act,targets,**intent):
        if not initial:
            return nullcontext()
        return install_access.permit(k,purpose="initial",mandate=digest(mandate),task=t,
                                     actor=INSTALLER,act=act,targets=targets,intent=intent)
    def head():
        return k.candidate_head(t["id"])[0]
    def promote(targets):
        intent=dict(head=head(),base=k.candidate_base(t["id"]))
        with grant("publish",targets,**intent):
            k.publish(t["id"],actor=INSTALLER if initial else PUBLISHER,**intent)
        return k.published()["commit_oid"]
    pub=None if initial else k.published()["commit_oid"]
    if changed:
        t=carrier("Issue reviewed interfaces",pub)
        for a in changed:
            h=head()
            with grant("write",[a],head=h,text=raw_hash(files[a]),**{"for":None}):
                k.write(t["id"],a,files[a].decode(),actor=INSTALLER if initial else WRITER,head=h)
            check(k.read_candidate(t["id"],a)[0]==files[a],a)
        pub=promote(sorted({appointments.package_of(a) for a in changed}))
    t=carrier("Bind and verify approved material",pub)
    elapsed={}
    for addr,target in tests.items():
        if addr==target:
            entry=entries[addr]
            h=head()
            with grant("attach",[addr],head=h,cases=entry["cases"]["digest"],
                       method=entry.get("method",{}).get("digest")):
                k.attach(t["id"],addr,actor=INSTALLER if initial else ATTACHER,head=h)
        h=head()
        with grant("verify",[addr],head=h):
            tick=perf_counter_ns()
            ev=k.verify(t["id"],addr,actor=INSTALLER if initial else VERIFIER,head=h)
            elapsed[addr]=perf_counter_ns()-tick
        rows=ev["body"]["results"]
        check([r["case"] for r in rows]==ids[target],(addr,"case set"))
        if not ev["body"]["passed"] or not all(r["passed"] for r in rows):
            save(release/"failed.json",ev)
            raise ValueError((addr,[(r["case"],r.get("failure")) for r in rows if not r["passed"]]))
        print("Verified",addr,len(rows),file=sys.stderr,flush=True)
    publication=promote(sorted({appointments.package_of(a) for a in tests}))
    states={a:k.verification(None,a) for a in VERIFY}
    for a,target in VERIFY.items():
        st=states[a]
        check(st["counts"] and st["record"]["cases"]==entries[target]["cases"]["digest"] and
              [r["case"] for r in st["record"]["results"]]==ids[target],(a,st["reason"]))
    save(release/"verified.json",states)
    snapshots={pkg:k.assemble(proc,publication=publication,actor=PUBLISHER)
               for pkg,proc in PROCESSES.items()}
    if prior:
        old=loads((prior/"installation.json").read_bytes())
        previous=loads((prior/"verified.json").read_bytes())
        for addr in VERIFY:
            if addr not in tests:
                check(canonical_bytes(previous[addr])==canonical_bytes(states[addr]),"reused verification "+addr)
        for pkg,proc in PROCESSES.items():
            if proc not in tests:
                check(old["snapshots"][pkg]==snapshots[pkg],"unchanged snapshot "+pkg)
    counts={p:len(ids[a]) for p,a in VERIFY.items()}
    info=dict(snapshots=snapshots,final_snapshot=snapshots["final"],publication=publication,
              counts=counts,reverified=list(tests),inherited=[a for a in VERIFY if a not in tests],
              verification=totals(elapsed,counts),mandate=digest(mandate),review=digest(review),
              carriers=carriers,policy=policy,revision=revision)
    return info
