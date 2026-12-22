from pathlib import Path
import os,json
root=Path(__file__).resolve().parent.parent
paths=json.loads((root/'Face/LOCAL_PATHS.json').read_text('utf-8-sig'))
def local(key,default):
 p=Path(os.environ.get(key,default))
 if not p.is_absolute() or p.drive.startswith('\\') or '..' in p.parts:raise ValueError('Invalid local location '+key)
 return p
CPU=local('NOVA_CPU',Path(paths['face'])/'Scripts/python.exe')
IND=local('NOVA_INDREMA',paths['indrema'])
MODELS=local('NOVA_MODELS',paths['models'])
BUFFALO=local('NOVA_BUFFALO',paths['buffalo'])
BONSAI=local('NOVA_BONSAI',Path(paths['lab'])/'.venv/Scripts/python.exe')
