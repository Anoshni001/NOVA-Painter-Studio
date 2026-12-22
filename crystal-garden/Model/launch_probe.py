"""Local runtime observers. No changes to tensor operations or weights."""
import os,sys,json,time
from pathlib import Path
sys.path.insert(0,os.getcwd())
sys.argv[0]=str(Path.cwd()/'launch.py')
import launch,webui
base=webui.initialize.initialize
def event(**row):
    with (Path(os.environ['NOVA_PRE_DIR'])/'activation.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(row)+'\n')
def observe():
    base()
    import networks as n,torch
    event(device=torch.cuda.get_device_name(0),torch=torch.__version__)
    orig=n.load_networks
    cls=n.network_lora.NetworkModuleLora
    calc=cls.calc_updown
    seen={}
    def load(*args,**kw):
        t=time.perf_counter()
        out=orig(*args,**kw)
        event(load_s=time.perf_counter()-t,active=[dict(name=x.name,path=str(x.network_on_disk.filename),te=x.te_multiplier,unet=x.unet_multiplier,modules=list(x.modules)) for x in n.loaded_networks])
        return out
    def apply(self,*args,**kw):
        out=calc(self,*args,**kw)
        seen.setdefault(self.network.name,set()).add(self.sd_key)
        return out
    import extra_networks_lora
    typ=extra_networks_lora.ExtraNetworkLora
    off=typ.deactivate
    def audit(self,*args,**kw):
        event(applied={k:sorted(v) for k,v in seen.items()},errors=dict(self.errors))
        seen.clear()
        return off(self,*args,**kw)
    n.load_networks=load
    cls.calc_updown=apply
    typ.deactivate=audit
webui.initialize.initialize=observe
launch.main()
