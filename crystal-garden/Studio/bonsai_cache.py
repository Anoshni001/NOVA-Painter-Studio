"""Local Windows Triton recovery. Only verified donor bytes enter a fresh job."""
from pathlib import Path
import json, hashlib, shutil

ROOT = Path(__file__).resolve().parent
PIN = '1b8e0e0e094bc20c38ec01be15e4da9712fc5beb256d80f4cc08a5ac00b65d65'

def configure(env):
    # Scope the tested Windows compiler to the Bonsai subprocess only.
    if env.get('CC'):
        return
    vc = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC')
    sdk = Path(r'C:\Program Files (x86)\Windows Kits\10')
    version, kit = '14.44.35207', '10.0.28000.0'
    cl = vc/'Tools/MSVC'/version/'bin/Hostx64/x64/cl.exe'
    if cl.is_file() and (sdk/'Include'/kit/'ucrt/corecrt.h').is_file():
        env.update(CC=str(cl), VCINSTALLDIR=str(vc), VCToolsVersion=version,
                   WindowsSdkDir=str(sdk), WindowsSDKVersion=kit)

def prepare(cache, override=None):
    source = Path(override) if override is not None else ROOT/'BonsaiSeed'
    if not source.is_absolute() or source.drive.startswith('\\') or not source.is_dir():
        raise ValueError('Bonsai cache requires a local absolute directory')
    data = (ROOT/'cache_pins.json').read_bytes()
    if hashlib.sha256(data).hexdigest() != PIN:
        raise ValueError('Bonsai pin manifest mismatch')
    pins = json.loads(data)
    cold = override is None and not (source/'.triton_cache').exists()
    out = Path(cache).resolve()/'outputs'
    out.mkdir(parents=True, exist_ok=False)
    groups = []
    verified = 0
    for name, digest in pins.items():
        if cold and name.startswith('.triton_cache/'):
            continue
        src, dst = source/name, out/name
        if not src.resolve().is_relative_to(source.resolve()) or not dst.resolve().is_relative_to(out):
            raise ValueError('Unexpected cache path')
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if hashlib.sha256(dst.read_bytes()).hexdigest() != digest:
            raise ValueError('Bonsai cache fingerprint changed')
        verified += 1
        if dst.name.startswith('__grp__'):
            groups.append(dst)
    for group in groups:
        paths = json.loads(group.read_bytes())['child_paths']
        for key in paths:
            child = group.parent/key
            if Path(key).name != key or child.relative_to(out).as_posix() not in pins or not child.is_file():
                raise ValueError('Invalid Triton group member')
            paths[key] = str(child)
        group.write_text(json.dumps(dict(child_paths=paths)), encoding='utf8')
    return dict(verified=verified, groups=len(groups), cold_triton=cold)

