import subprocess,sys,json,base64,hashlib
from pathlib import Path
p=subprocess.Popen([sys.executable,'-IB','-u','editing_session.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
def call(op,fail=False,**kw):
 p.stdin.write(json.dumps(dict(id=1,op=op,**kw))+'\n');p.stdin.flush()
 r=json.loads(p.stdout.readline())
 assert r['event']==('mask_error' if fail else 'mask_result'),str(r)[:140]
 return r
def data(path):return base64.b64encode(path.read_bytes()).decode()
try:
 ref=next(Path('../outputs').glob('P17C1E*'))
 src=data(ref/'original.png')
 a=call('load',data=src)
 s=a['session']
 call('prepare',True,session=s,operation='inpainting',digest=a['mask_digest'])
 call('import',True,session=s,data=src)
 b=call('import',session=s,data=data(ref/'smart-mask.png'))
 assert b['png_base64']==data(Path(call('export',session=s)['path']))
 call('prepare',True,session=s,operation='inpainting',digest='stale')
 c=call('prepare',session=s,operation='inpainting',digest=b['mask_digest'])
 assert data(Path(c['mask_path']))==b['png_base64'] and data(Path(c['input_image']))==src
 call('load',True,key='0_../jobs')
 call('load',data=src)
 call('clear',True,session=s)
 call('shutdown')
 assert p.wait(8)==0
 print('PASS preview, grayscale import, protected source, staging, errors, stale session, shutdown')
finally:p.stdin.close();p.wait(10)
