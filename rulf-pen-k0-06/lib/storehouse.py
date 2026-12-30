"""Exclusive local custodian. The original DP1 kernel issues the work and makes all rule decisions."""
from datetime import datetime, timezone
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime import HERE, K_PIN, site_kernel, archive, restore, audit, hashed
from assemble import (PROCESSES, check, save, put, raw_hash, release_into,
                      authorized_materials, canonical_bytes, loads)
from rf_kernel import runner
from native_checks import invoke, integration, force


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return loads(path.read_bytes())


def hexid(x):
    return type(x) is str and bool(re.fullmatch("[0-9a-f]{64}",x))


def eq(a,b):
    return canonical_bytes(a)==canonical_bytes(b)


def active(k):
    return [r[0] for r in k.db.execute("SELECT id FROM task WHERE process IS NOT NULL AND state!='ended'")]


def history(site,upto=None):
    folders=sorted((site/"history").iterdir())
    if upto is not None:
        check(0<=upto<len(folders),"generation out of range")
        folders=folders[:upto+1]
    previous=None
    entries=[]
    for i,folder in enumerate(folders):
        check(folder.resolve(strict=True)==folder and folder.name==f"{i:04d}","generation gap")
        proof=read(folder/"proof.json")
        check(proof["previous"]==previous and proof["runtime"]==K_PIN and
              hashed(folder/"site.sqlite3")==proof["database"],"evidence chain")
        actual={p.relative_to(site).as_posix() for p in folder.rglob("*") if p.is_file()
                and p not in (folder/"site.sqlite3",folder/"proof.json")}
        check(actual==set(proof["exports"]),"unaccounted evidence")
        for name,expected in proof["exports"].items():
            check(not Path(name).is_absolute() and ".." not in Path(name).parts and
                  hashed(site/name)==expected,"changed evidence "+name)
        previous=hashed(folder/"proof.json")
        entries.append((folder,proof,previous))
    return entries


def reopen(k,entries):
    folder,proof,_=entries[-1]
    restore(k,folder/"site.sqlite3",proof["database"])
    observed=audit(k)
    check(eq(proof["audit"],observed),"cold replay differs")
    return observed


def locked(site,args):
    op=args.op
    init=op=="init"
    genbase=site/"history"
    entries=[] if init else history(site)
    previous=None if init else entries[-1][-1]
    release_id=None if init else entries[-1][1]["release"]
    prior=None if init else genbase/release_id/"release"
    generation=f"{len(entries):04d}"
    check(len(entries)<10000,"Site generation limit reached")
    gen=genbase/generation
    release=gen/"release" if op in ("init","publish") else prior
    if op=="audit":
        from replay import inspect
        return inspect(site,len(entries)-1,args.proof or previous)
    if prior:
        last=read(prior/"installation.json")
        check(read(prior/"mandate.json")["interpreter"]==runner.INTERPRETER,
              "Use the same Python patch version throughout one station.")
    if op=="full":
        check(previous==args.proof,"expected independent latest proof")
        with site_kernel(release,testing=True) as k:
            before=reopen(k,entries)
            result=force(k,release,last)
            detached=audit(k)
        check(history(site)==entries,"site changed during control")
        return dict(**result,generation=entries[-1][0].name,proof=previous,
                    published_tip=before["tip"],detached_audit=detached)
    if op in ("init","publish"):
        check(init or last["revision"]>=1,"invalid revision")
        ticket=args.ticket
        materials,review=authorized_materials(Path(args.directory).absolute(),ticket,previous,prior)
        policy={name:raw_hash(raw) for name,raw in materials.items() if name.startswith("final/")}
        check(init or eq(last["policy"],policy),"final source drift")
    else:
        data=args.packet
        obj=loads(data)
        check(type(obj) is dict,"packet object required")
    gen.mkdir(parents=True)
    start_time=now()
    if op in ("init","publish"):
        release.mkdir()
    with site_kernel(release) as k:
        first=0 if init else reopen(k,entries)["events"]
        check(not active(k),"unfinished process")
        exports=[]
        if op in ("init","publish"):
            release_id=generation
            save(gen/"request.json",review)
            put(gen/"authorization.raw",ticket)
            result=release_into(k,release,materials,review,policy,prior,1 if init else last["revision"]+1)
            result["integration"]=integration(k,release,result)
            save(release/"installation.json",result)
        else:
            put(gen/"request.json",data)
            result=invoke(k,release,last,args.package,obj)
            save(gen/"steps.json",k.outputs(result["task"]))
            save(gen/"receipt.json",result)
        check(not active(k),"unreturned process")
        report=audit(k)
        sha=archive(k,gen/"site.sqlite3")
        events=[dict(r) for r in k.db.execute("SELECT * FROM event WHERE seq>=? ORDER BY seq",(first,))]
        put(gen/"events.jsonl",b"".join(canonical_bytes(row)+b"\n" for row in events))
        exports.extend(p for p in gen.rglob("*") if p.is_file() and p!=gen/"site.sqlite3")
        proof=dict(op=op,runtime=K_PIN,previous=previous,database=sha,release=release_id,
                   exports={p.relative_to(site).as_posix():hashed(p) for p in sorted(exports)},
                   audit=report,start=start_time,end=now(),result=result)
        save(gen/"proof.json",proof)
        return dict(**result,tip=report["tip"],generation=generation,proof=hashed(gen/"proof.json"))


