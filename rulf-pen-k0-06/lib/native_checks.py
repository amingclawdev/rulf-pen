"""Local authorization the recorded nested execution without evaluating any submitted Python here."""
from datetime import datetime, timezone
from time import perf_counter_ns
from rf_kernel.projections import event_body
from assemble import (PACKAGES, PROCESSES, GROUPS, DEVELOP, VERIFY, VERIFIER,
                      check, loads, digest, canonical_bytes, examples, totals)

def read(path):
    return loads(path.read_bytes())

def same(x,y,why):
    check(canonical_bytes(x)==canonical_bytes(y),why)

def sample_set(release):
    return examples({addr:read(release/"source"/p/"cases.json")["cases"] for p,addr in PACKAGES.items()})

def verify_path(k, release, info, task, name, packet, expected=None):
    # Read actual event bodies, resolving physical held values as DP1 does.
    rows=[dict(r) for r in k.db.execute("SELECT * FROM event WHERE task_id=? ORDER BY seq",(task,))]
    states=read(release/"verified.json")
    check(rows and all(b["seq"]==a["seq"]+1 for a,b in zip(rows,rows[1:])),"noncontiguous task")
    stream=iter(rows)
    seen=[]
    pins={}
    def take(kind,step,frame,actor="system"):
        r=next(stream)
        check((r["kind"],r["step"],r["actor"],r["by_hand"])==(kind,step,actor,0),("unexpected event",r["seq"]))
        body=event_body(k.db,r["body"]) if kind!="task_ended" else loads(r["body"])
        check(body.get("frame")==frame,"wrong frame")
        return r["execution"],body
    _,birth=take("task_created",None,None,"agent:pen_local_operator")
    check(birth["publication"]==info["publication"] and birth["process"]==PROCESSES[name] and
          birth["snapshot"]==info["snapshots"][name],"version binding")
    same(birth["requirement"]["cited_words"],["Local authorization "+info["review"],"Packet "+digest(packet)],"citations")
    same(birth["inputs"],dict(packet=packet),"request")
    def walk(pkg,frame,depth,current):
        proc=PROCESSES[pkg]
        pins[proc]=states[proc]["record_seq"]
        for index,step in enumerate(GROUPS.get(pkg,("judge",))):
            key,b=take("checkpoint_issued",step,frame)
            same(b["inputs"],dict(packet=current),"child inputs "+step)
            if pkg in GROUPS:
                check(b["holder"]=="call" and b["depth"]==depth+1 and b["call"]==PROCESSES[step],"call binding")
                current=walk(step,key,depth+1,current)
                outkey,out=take("step_output",step,frame)
                same(out["outputs"],dict(exit="done",report=current),"child return "+step)
                target="exit:done" if index==1 else GROUPS[pkg][1]
            else:
                rule=PACKAGES[pkg]
                pins[rule]=states[rule]["record_seq"]
                method=states[rule]["method"]["digest"]
                check(b["holder"]=="system" and b["loads"]["rule"]["path"]==rule and
                      b["loads"]["rule"]["method"]==method and b["loads"]["process"]["path"]==proc,"rule binding")
                outkey,out=take("step_output",step,frame)
                check(out["method"]==method and set(out["outputs"])=={"report"},"method or output")
                if expected is not None:
                    same(b["inputs"],expected[pkg]["inputs"],"case input "+pkg)
                    same(out["outputs"],expected[pkg]["outputs"],"case report "+pkg)
                new=out["outputs"]["report"]
                seen.append(dict(leaf=pkg,depth=depth,method=method,packet=digest(current),report=digest(new)))
                current=new
                target="exit:done"
            check(key==outkey and b["checkpoint"]==out["checkpoint"] and out["to"]==target,"return binding")
        return current
    value=walk(name,None,0,packet)
    _,end=take("task_ended",None,None)
    check(end["exit"]=="done" and next(stream,None) is None,"end of task")
    same({p:s for p,s in birth["verified"].items() if s is not None},pins,"verification pins")
    out=k.outputs(task)
    check(out["state"]=="ended" and out["exit"]=="done" and out["process"]==PROCESSES[name],"incomplete task")
    same(out["outputs"],dict(exit="done",report=value),"actual readback")
    return dict(task=task,package=name,snapshot=info["snapshots"][name],report=value,trace=seen,
                first=rows[0]["seq"],last=rows[-1]["seq"])

def invoke(k,release,info,name,packet,expected=None):
    check(type(packet) is dict and k.published()["commit_oid"]==info["publication"],"invalid run or publication")
    snapshot=info["snapshots"][name]
    req=dict(snapshot=snapshot,requirement="Evaluate the submitted "+name+" packet.",
             acceptance=["Run all bound steps of "+name+" and return the report."],
             cited_words=["Local authorization "+info["review"],"Packet "+digest(packet)],
             confirmation=dict(words="Local invocation of approved isolated methods only.",
                               at=datetime.now(timezone.utc).isoformat()))
    batch=k.start(snapshot=snapshot,publication=info["publication"],actor="agent:pen_local_operator",
                  inputs=dict(packet=packet),requirement=req)
    return verify_path(k,release,info,batch.task,name,packet,expected)

def integration(k,release,info):
    cases=sample_set(release)
    tick=perf_counter_ns()
    receipt=invoke(k,release,info,"relay",cases["relay"]["inputs"]["packet"],cases)
    return dict(receipt=receipt,ns=perf_counter_ns()-tick)

def force(k,release,info):
    # Independent in-memory candidate based on the exact publication, without publish or reattach.
    pub=info["publication"]
    states=read(release/"verified.json")
    start=k.start("Force all checks "+info["review"],publication=pub,actor="agent:pen_local_publisher")
    task=start.task
    elapsed={}
    rows={}
    for path in VERIFY:
        same(k.verification(None,path),states[path],"published verification")
        head=k.candidate_head(task)[0]
        check(k.candidate_base(task)==pub,"candidate moved")
        tick=perf_counter_ns()
        ev=k.verify(task,path,actor=VERIFIER,head=head)
        elapsed[path]=perf_counter_ns()-tick
        fresh=k.verification(task,path)
        before=states[path]
        check(fresh["counts"] and fresh["record_seq"]==ev["seq"] and ev["body"]["passed"],"fresh verification "+path)
        # Only the verification's historical predecessor is necessarily different.
        def normalized(item):
            prev=item["record_seq"]-1
            parent=k.db.execute("SELECT hash FROM event WHERE seq=?",(prev,)).fetchone()[0]
            same(item["record"]["tip"],[prev,parent],"predecessor of "+path)
            return {key:v for key,v in item["record"].items() if key!="tip"}
        same(normalized(fresh),normalized(before),"record changed "+path)
        rows[path]=dict(previous=before["record_seq"],fresh=ev["seq"],record=digest(normalized(fresh)),
                        qualified=fresh["counts"],previous_results=digest(before["record"]["results"]),
                        cases=len(fresh["record"]["results"]),results=digest(ev["body"]["results"]),equal=True)
    for path in VERIFY:
        check(k.verification(task,path)["counts"],"final eligibility "+path)
    extra=integration(k,release,info)
    same(extra["receipt"]["trace"],info["integration"]["receipt"]["trace"],"native control comparison")
    check(k.published()["commit_oid"]==pub,"publication moved")
    return dict(publication=pub,revision=info["revision"],task=task,comparison=rows,equal=True,
                verification=totals(elapsed,info["counts"]),integration=extra)
