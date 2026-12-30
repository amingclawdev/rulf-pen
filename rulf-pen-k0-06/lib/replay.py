"""Audit each generation from an independently supplied proof hash. No rule, model or physics execution."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime import hashed, site_kernel, restore, audit
from assemble import (PROCESSES,VERIFY,DEVELOP,PACKAGES,roles,
                      check,raw_hash,digest,canonical_bytes,loads)
from storehouse import read, history, eq, hexid
from rf_kernel.projections import event_body
from assemble import totals, PIN, INSTALLER, VERIFIER, PUBLISHER, WRITER, ATTACHER
from native_checks import verify_path, sample_set


def same(a,b,message):
    check(eq(a,b),message)


def reverse_dependencies(loc,affected):
    # Independent of the installer's selection. Follow the sealed actual definitions.
    required={PACKAGES[p] for p in affected}
    edges={}
    for proc in PROCESSES.values():
        steps=read(loc/"definitions"/proc)["steps"]
        for st in steps:
            target=st.get("call",st.get("rule"))
            edges.setdefault(target,set()).add(proc)
            if "rule" in st:
                edges[target].add(proc+"#"+st["id"])
    pending=list(required)
    while pending:
        for parent in edges.get(pending.pop(),set())-required:
            required.add(parent)
            pending.append(parent)
    check(required<=set(VERIFY),"expected targets outside verification set")
    return [a for a in VERIFY if a in required]


def verify_release(k, folder, proof, steps, prior):
    loc=folder/"release"
    info=read(loc/"installation.json")
    review=read(folder/"authorization.raw")
    same(review,read(folder/"request.json"),"receipt mismatch")
    same(info,proof["result"],"installation mismatch")
    check(review["decision"]=="allow_local" and review["previous"]==proof["previous"] and
          info["review"]==digest(review) and info["revision"]==
          (read(prior/"installation.json")["revision"]+1 if prior else 1),"review not for this version")
    check(set(review)=={"decision","approved_by","reason","previous","files"} and
          all(type(review[k]) is str and review[k].strip() for k in ("approved_by","reason")) and
          review["approved_by"] not in {VERIFIER,"agent:pen_local_operator",WRITER,ATTACHER,PUBLISHER,INSTALLER},"authorization identity or rationale")
    check(all(hashed(loc/"source"/n)==h for n,h in PIN.items()),"legacy drift")
    cases=sample_set(loc)
    check(type(info["integration"]["ns"]) is int and info["integration"]["ns"]>0,"integration timing")
    native=info["integration"]["receipt"]
    same(native,verify_path(k,loc,info,native["task"],"relay",cases["relay"]["inputs"]["packet"],cases),
         "actual end-to-end receipt")
    check(native["last"]==steps[-1]["seq"] and
          [r["seq"] for r in steps if r["task_id"]==native["task"]]==list(range(native["first"],native["last"]+1)),
          "integration segment")
    steps=[r for r in steps if r["seq"]<native["first"]]
    material=read(loc/"mandate.json")
    check(digest(material)==info["mandate"] and material["review"]==info["review"],"mandate")
    same(material["grants"],roles(),"grants")
    policy=info["policy"]
    same(policy,material["policy"],"final policy")
    final={f"final/{name}":hashed(loc/"source/final"/name) for name in ("final.rule.json","final.py","cases.json")}
    same(policy,final,"final sources")
    check(info["snapshots"]["final"]==info["final_snapshot"],"final pin")
    project=read(loc/"project/index.json")
    same({item.get("rule",item.get("process")):item for item in project["entries"]},
         material["entries"],"attached index")
    submitted=review["files"]
    docs=lambda pkg:{f"{pkg}/{pkg}.rule.json",f"{pkg}/{pkg}.py",f"{pkg}/cases.json"}
    packages={path.partition("/")[0] for path in submitted}
    check(packages and set(submitted)==set.union(*(docs(pkg) for pkg in packages)) and
          (packages<=set(DEVELOP) if prior else packages==set(PACKAGES)),"release scope")
    for pkg,address in PACKAGES.items():
        for name in docs(pkg):
            expected=submitted[name] if name in submitted else hashed(prior/"source"/name)
            check(hashed(loc/"source"/name)==expected,"source drift")
        check(hashed(loc/"definitions"/address)==hashed(loc/"source"/address),"changed attached declaration")
        att=material["entries"][address]
        for kind,rel in [("method",pkg+"/"+pkg+".py"),("cases",pkg+"/cases.json")]:
            check(att[kind]["digest"]==hashed(loc/"source"/rel)==hashed(loc/"project"/att[kind]["location"]),
                  "attachment mismatch")
    for pkg,case in cases.items():
        procedure=material["entries"][PROCESSES[pkg]]["cases"]
        check(procedure["digest"]==hashed(loc/"project"/procedure["location"]),"process case digest")
        same(read(loc/"project"/procedure["location"]),dict(cases=[case]),"process case projection")
    same(material["definitions"],{f.relative_to(loc/"definitions").as_posix():hashed(f)
                                  for f in (loc/"definitions").rglob("*.json")},"declaration archive")
    expected_tests=list(VERIFY)
    if prior:
        old=read(prior/"installation.json")
        same(old["policy"],policy,"commitment change")
        before=read(prior/"mandate.json")
        check(set(before["definitions"])==set(material["definitions"]),"declaration set changed")
        for name,sha in before["definitions"].items():
            if name not in {PACKAGES[p] for p in DEVELOP}:
                check(material["definitions"][name]==sha,"unauthorized change "+name)
        affected={pkg for pkg in DEVELOP if any(hashed(loc/"source"/name)!=hashed(prior/"source"/name)
                                               for name in docs(pkg))}
        check(affected,"empty revision")
        expected_tests=reverse_dependencies(loc,affected)
        previous=read(prior/"verified.json")
        for p,proc in PROCESSES.items():
            if proc not in expected_tests:
                same(old["snapshots"][p],info["snapshots"][p],"reused snapshot "+p)
    same(info["inherited"],[p for p in VERIFY if p not in expected_tests],"inheritance list")
    elapsed=info["verification"]["per_node_ns"]
    check(set(elapsed)==set(expected_tests) and all(type(t) is int and t>0 for t in elapsed.values()),"timing")
    same(totals(elapsed,info["counts"]),info["verification"],"verification metrics")
    # Reconstruct freshness from actual verification events, never run the methods here.
    states=read(loc/"verified.json")
    same(states,{p:k.verification(None,p) for p in VERIFY},"verified binding")
    for addr,ref in VERIFY.items():
        state=states[addr]
        record=state["record"]
        check(state["counts"] and record["passed"] and
              record["cases"]==material["entries"][ref]["cases"]["digest"] and
              info["counts"][addr]==len(record["results"]) and
              all(x["passed"] for x in record["results"]),addr)
        suite=read(loc/"project"/material["entries"][ref]["cases"]["location"])
        same([r["case"] for r in record["results"]],[c["id"] for c in suite["cases"]],"cases run")
        if addr not in expected_tests:
            same(previous[addr],state,"inherited record "+addr)
    attached=[]; carriers=[]
    changed=[]; verified=[]; pubs=[]; snapshots=[]
    for row in steps:
        body=row["body"]
        kind=row["kind"]
        if prior:
            check("install_approval" not in body,"temporary authority in an update")
            expected={"node_written":"agent:pen_local_editor","node_attached":"agent:pen_local_binder",
                      "verification_recorded":"agent:pen_local_verifier","snapshot_assembled":"agent:pen_local_publisher",
                      "task_created":"agent:pen_local_publisher","assembly_recorded":"agent:pen_local_publisher"}
            check(row["actor"]==expected[kind],"revision actor")
        elif kind in ("node_written","node_attached","verification_recorded","snapshot_assembled"):
            check(body["install_approval"]["purpose"]=="initial" and
                  body["install_approval"]["mandate"]==info["mandate"],"initial issuance")
        if kind=="task_created":
            check(body["label"].endswith(info["review"]),"missing authorization citation")
            carriers.append(dict(id=row["task_id"],created_seq=row["seq"],hash=row["hash"]))
        if kind=="node_attached":
            path=body["path"]
            attached.append(path)
            entry=material["entries"][path]
            check(body["cases"]==entry["cases"]["digest"] and
                  body.get("method",{}).get("digest")==entry.get("method",{}).get("digest"),"attachment events")
        if kind=="node_written":
            path=body["path"]
            check(raw_hash(body["text"].encode())==material["definitions"][path],"write content")
            changed.append(path)
        if kind=="snapshot_assembled":
            pubs.append(row["seq"])
        if kind=="verification_recorded":
            check(states[body["path"]]["record_seq"]==row["seq"],"stale verification")
            verified.append(body["path"])
        if kind=="assembly_recorded":
            snapshots.append([body["process"],body["snapshot"]])
    same(carriers,info["carriers"],"actual grants")
    expected_write={path for path,h in material["definitions"].items() if not prior or h!=before["definitions"][path]}
    check(len(changed)==len(expected_write) and set(changed)==expected_write,"write scope")
    same(attached,[a for a in expected_tests if a==VERIFY[a]],"binding scope")
    same(snapshots,[[p,info["snapshots"][pkg]] for pkg,p in PROCESSES.items()],"assembly pins")
    same(verified,info["reverified"],"verification coverage")
    same(verified,expected_tests,"verification scope")
    check(len(pubs)==(2 if changed else 1) and k.published()["commit_oid"]==info["publication"],"publication")
    return dict(revision=info["revision"],review=info["review"],approved_by=review["approved_by"],
                publication=info["publication"],published=pubs,writes=changed,reverified=verified,
                verification=info["verification"],integration=info["integration"],inherited=info["inherited"],
                snapshots=info["snapshots"],final_snapshot=info["final_snapshot"],counts=info["counts"])


def inspect(site,n,anchor):
    entries=history(site,n)
    check(entries[-1][-1]==anchor,"independent proof does not match this generation")
    release=None
    runs=[]; versions=[]; physical=[]; verified_prefixes=[]
    for g,proof,root in entries:
        op=proof["op"]
        prior=release
        if op in ("init","publish"):
            check((op=="init" and prior is None) or (op=="publish" and len(versions)>=1),"revision timing")
            release=g/"release"
        check(proof["release"]==release.parent.name,"wrong release")
        incoming=read(g/"request.json")
        batch=[loads(raw) for raw in (g/"events.jsonl").read_bytes().splitlines()]
        check(batch and batch[0]["seq"]==len(physical),"gap")
        physical.extend(batch)
        with site_kernel(release,testing=True) as k:
            restore(k,g/"site.sqlite3",proof["database"])
            checked=audit(k)
            same(checked,proof["audit"],"full replay")
            same([dict(r) for r in k.db.execute("SELECT * FROM event ORDER BY seq")],
                 physical,"exported physical events")
            verified_prefixes.append(checked["events"])
            rows=[]
            for item in batch:
                e=dict(item,body=loads(item["body"]))
                check(e["hash"]==digest({a:b for a,b in e.items() if a!="hash"}),"event hash")
                if e["kind"] in ("task_created","checkpoint_issued","step_output"):
                    e["body"]=event_body(k.db,item["body"])
                rows.append(e)
            if op in ("init","publish"):
                versions.append(verify_release(k,g,proof,rows,prior))
                info=proof["result"]
                continue
            task=proof["result"]["task"]
            check(all(e["task_id"]==task for e in rows),"task mismatch")
            check(op=="run","unknown command")
            result_row=proof["result"]
            pkg=result_row["package"]
            same(verify_path(k,release,info,task,pkg,incoming),result_row,"native stack")
            same(k.outputs(task),read(g/"steps.json"),"task readback")
            same(k.outputs(task)["outputs"],dict(report=result_row["report"],exit="done"),"process output")
            same(result_row,read(g/"receipt.json"),"run receipt")
            runs.append(dict(task=task,package=pkg,generation=g.name,packet=digest(incoming),
                             report=digest(result_row["report"]),snapshot=result_row["snapshot"]))
    return dict(proof=anchor,generation=f"{n:04d}",audit=checked,verified_prefixes=verified_prefixes,
                releases=versions,runs=runs,scope="K0 replay and evidence bindings, without rerunning methods.")


