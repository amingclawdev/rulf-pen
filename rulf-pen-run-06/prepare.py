"""Acquire upstream inputs, compare their published SHA-256s and reconstruct the frozen start."""
import argparse
import hashlib
import pathlib
import tempfile
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE = ROOT / "sources"
PIN = "Trinkle23897/beating-neural-nets/bbf62bc062c414a93d293769867ca0a9adfae2ae/unitree/"
FILES = {
    "365b.py":"03f54aafa3c4c2de609832a572a0e46242929403bbbad74af00d6ce09f8cab3b",
    "eval.py":"9130a1f182bdc7e12cc4635c536236ebbe925ad14209e1d6a874ff2af6d86205",
    "scene.npz":"04d32013c179d2f3272e0d4bb07e473465a25f9193ab30be94ae449903fd22cc",
    "start.py":"368f884395b913b64ce7be47b8584a9b9366d20922ba7a3625e54c3f72422f5e",
}

def check(name, content):
    if hashlib.sha256(content).hexdigest() != FILES[name]:
        raise SystemExit(f"{name} differs from the fixed input. Check the source version and Git LFS materialization.")
    return content

def adapt(source):
    # Joint 17, poses six and seven. Each table unit is 0.014 radians.
    head, poses, tail = source.decode("utf-8").split("'")
    chars = list(poses)
    for pose, change in [(5, -1),(6, 3)]:
        pos = 17*8 + pose
        n = (ord(chars[pos])+change) % 226
        if n<=31 or n in (39,92,127):
            n += 226
        chars[pos] = chr(n)
    out = head+"'"+''.join(chars)+"'"+tail.replace('+18.299+i','+17.549+i')
    return check('start.py',out.encode('utf-8'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--fetch',action='store_true',help='download three pinned files from GitHub using curl')
    group.add_argument('--from-dir',type=pathlib.Path,help='offline copy of upstream unitree directory')
    group.add_argument('--check',action='store_true',help='validate the three existing local inputs')
    args=parser.parse_args()
    if SOURCE.is_symlink():
        raise SystemExit("The sources directory must be local.")
    targets = ['eval.py','scene.npz','start.py']
    if args.check:
        for name in targets:
            if (SOURCE/name).is_symlink():
                raise SystemExit("Expected a local file.")
            check(name,(SOURCE/name).read_bytes())
    else:
        copied = {}
        with tempfile.TemporaryDirectory() as tmp:
            for name in ['365b.py', 'eval.py', 'scene.npz']:
                if args.from_dir:
                    source = args.from_dir / name
                else:
                    prefix = 'https://media.githubusercontent.com/media/' if name.endswith('npz') else 'https://raw.githubusercontent.com/'
                    source = pathlib.Path(tmp) / name
                    subprocess.run(['curl','-q','--proto','=https','--proto-redir','=https','--fail','--silent','--show-error','--location','--max-time','120','--max-filesize','6000000','--output',str(source),prefix+PIN+name],check=True)
                copied[name] = check(name,source.read_bytes())
            copied['start.py'] = adapt(copied.pop('365b.py'))
            SOURCE.mkdir(exist_ok=True)
            for name in targets:
                target = SOURCE / name
                if target.is_symlink() or (target.exists() and target.read_bytes()!=copied[name]):
                    raise SystemExit(f"Refusing to replace a different file at {target}")
            for name in targets:
                if not (SOURCE/name).is_file():
                    with (SOURCE/name).open('xb') as out:
                        out.write(copied[name])
    for name in targets:
        print(FILES[name],name)
if __name__=='__main__':
    main()
