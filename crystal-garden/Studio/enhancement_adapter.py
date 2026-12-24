"""P18 offline image enhancement; no diffusion or network dependency."""
import hashlib
import json
import os
import sys
import time
import shutil
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from PIL import Image, ImageEnhance, ImageFilter

OP = "enhancement"
MODES = ("quick", "ai", "enhance", "quick_enhance", "ai_enhance")
AI = ("ai", "ai_enhance")
FILTER = ("enhance", "quick_enhance", "ai_enhance")
NEUTRAL = dict(denoise=0, detail=0, sharpen=0, contrast=0, color=0)
BALANCED = dict(denoise=20, detail=20, sharpen=15, contrast=5, color=5)
MAX_PIXELS = 25_000_000
TILE, HALO = 192, 16
PINS = {
    "General_x4v3": ("realesr-general-x4v3.pth", 4, "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292"),
    "RealESRGAN_x2plus": ("RealESRGAN_x2plus.pth", 2, "49fafd45f8fd7aa8d31ab2a22d14d91b536c34494a5cfe31eb5d89c2fa266abb"),
    "RealESRGAN_x4plus": ("RealESRGAN_x4plus.pth", 4, "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1"),
}
DEFAULT_MODEL = "General_x4v3"

def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest().upper()

def model_dir():
    override = os.environ.get("NOVA_UPSCALE_MODELS")
    if override:
        return Path(override)
    # The GPU worker runs this file directly in isolated mode.
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from runtime_paths import MODELS
    return MODELS/"Upscale/Real-ESRGAN"

def gpu_python():
    override = os.environ.get("NOVA_UPSCALE_PYTHON")
    if override:
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA", ".")) / "Comfy-Desktop/ComfyUI-Installs/ComfyUI/ComfyUI/.venv/Scripts/python.exe"

def checked_model(name):
    filename, scale, sha = PINS[name]
    path = model_dir() / filename
    if not path.is_file() or digest(path).lower() != sha:
        raise ValueError("Upscale model missing or hash mismatch: " + name)
    return path

def advertise(caps):
    caps["enhancement"] = dict(operation=OP, engine=OP, modes=list(MODES),
        scales=[2,3,4], default_model=DEFAULT_MODEL, max_pixels=MAX_PIXELS,
        settings=NEUTRAL, balanced=BALANCED, stop="before_start_only",
        models={k:dict(native_scale=v[1], present=(model_dir()/v[0]).is_file())
                for k,v in PINS.items()},
        gpu_runtime_present=gpu_python().is_file(), hash_verified_at_run=True)

def settings(value):
    if not isinstance(value, dict) or set(value)-set(NEUTRAL):
        raise ValueError("Invalid enhancement settings")
    out = dict(NEUTRAL, **value)
    for k,v in out.items():
        minimum = -100 if k in ("contrast","color") else 0
        if type(v) is not int or not minimum <= v <= 100:
            raise ValueError("Invalid filter value: " + k)
    return out

def validate(data):
    if not isinstance(data, dict) or data.get("engine") != OP or data.get("operation") != OP:
        raise ValueError("Expected enhancement operation and engine")
    mode = data.get("mode")
    if mode not in MODES:
        raise ValueError("Unsupported enhancement mode")
    allowed = {"operation","engine","mode","input_image","scale","model","enhancement",
               "width","height","source_width","source_height","seed","steps","prompt","negative_prompt"}
    if set(data)-allowed:
        raise ValueError("Unexpected enhancement fields")
    scale = data.get("scale",1 if mode=="enhance" else 2)
    if type(scale) is not int or scale not in ((1,) if mode=="enhance" else (2,3,4)):
        raise ValueError("Unsupported scale")
    model = data.get("model",DEFAULT_MODEL if mode in AI else None)
    if (mode in AI and model not in PINS) or (mode not in AI and model is not None):
        raise ValueError("Invalid upscale model")
    filt = settings(data.get("enhancement",{}))
    if mode not in FILTER and any(filt.values()):
        raise ValueError("Filters require enhancement mode")
    path = data.get("input_image")
    if not isinstance(path,str) or not Path(path).is_absolute() or not Path(path).is_file():
        raise ValueError("Absolute input image required")
    path = Path(path).resolve()
    with Image.open(path) as im:
        if im.format not in ("PNG","JPEG") or im.width*im.height>MAX_PIXELS:
            raise ValueError("Expected PNG/JPEG up to 25 MP")
        if "A" in im.getbands() or "transparency" in im.info:
            raise ValueError("Transparent inputs not supported")
        w,h = im.size
        im.verify()
    native = PINS[model][1] if model else scale
    if w*h*max(scale,native)**2>MAX_PIXELS:
        raise ValueError("Output or native intermediate exceeds 25 MP")
    for key,val in dict(width=w*scale,height=h*scale,source_width=w,source_height=h).items():
        if key in data and (type(data[key]) is not int or data[key]!=val):
            raise ValueError("Dimension mismatch: "+key)
    if data.get("seed") is not None or data.get("steps") is not None:
        raise ValueError("Enhancement has no diffusion seed or steps")
    return dict(operation=OP,engine=OP,mode=mode,input_image=str(path),scale=scale,model=model,
        enhancement=filt,width=w*scale,height=h*scale,source_width=w,source_height=h,
        seed=None,steps=None,prompt="Enhancement: "+mode,negative_prompt="")

def enhance(image, f):
    f=settings(f)
    im=image.copy()
    if f["denoise"]:
        im=Image.blend(im,im.filter(ImageFilter.MedianFilter(3)),f["denoise"]/100)
    if f["detail"]:
        im=im.filter(ImageFilter.UnsharpMask(radius=.7,percent=round(f["detail"]*1.5),threshold=1))
    if f["sharpen"]:
        im=im.filter(ImageFilter.UnsharpMask(radius=1.6,percent=f["sharpen"]*2,threshold=2))
    if f["contrast"]:
        im=ImageEnhance.Contrast(im).enhance(1+f["contrast"]/100)
    if f["color"]:
        im=ImageEnhance.Color(im).enhance(1+f["color"]/100)
    return im

def gpu_upscale(image,name):
    import numpy as np
    import torch
    from spandrel import ModelLoader, ImageModelDescriptor
    from importlib.metadata import version
    # Only the tested runtime family; no automatic fallback or arbitrary pickle.
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    free,_=torch.cuda.mem_get_info()
    if free<2600*1048576: raise RuntimeError("Insufficient free VRAM")
    path=checked_model(name)
    state=torch.load(path,map_location="cpu",weights_only=True)
    for key in ("params_ema","params","state_dict"):
        if isinstance(state,dict) and key in state:
            state=state[key]; break
    if not isinstance(state,dict): raise ValueError("Invalid state dict")
    model=ModelLoader().load_from_state_dict(state)
    native=PINS[name][1]
    if not isinstance(model,ImageModelDescriptor) or model.scale!=native:
        raise ValueError("Unexpected model architecture")
    model.cuda().eval()
    half=bool(getattr(model,"supports_half",False))
    if half: model.half()
    dtype=torch.float16 if half else torch.float32
    del state
    arr=np.asarray(image)
    h,w=arr.shape[:2]
    output=np.empty((h*native,w*native,3),dtype=np.uint8)
    torch.backends.cudnn.benchmark=False
    torch.cuda.reset_peak_memory_stats()
    tiles=0
    total=((h+TILE-1)//TILE)*((w+TILE-1)//TILE)
    with torch.inference_mode():
        for y in range(0,h,TILE):
            for x in range(0,w,TILE):
                x1,y1=min(x+TILE,w),min(y+TILE,h)
                ax,ay=max(x-HALO,0),max(y-HALO,0)
                bx,by=min(w,x1+HALO),min(h,y1+HALO)
                t=torch.from_numpy(arr[ay:by,ax:bx].copy()).permute(2,0,1).unsqueeze(0).to(device="cuda",dtype=dtype).div_(255)
                r=model(t)
                if tuple(r.shape)!=(1,3,(by-ay)*native,(bx-ax)*native) or not torch.isfinite(r).all().item():
                    raise RuntimeError("Invalid tile output")
                sy,sx=(y-ay)*native,(x-ax)*native
                ph,pw=(y1-y)*native,(x1-x)*native
                output[y*native:y1*native,x*native:x1*native]=r[0,:,sy:sy+ph,sx:sx+pw].clamp(0,1).mul(255).round().to(torch.uint8).permute(1,2,0).cpu().numpy()
                tiles+=1
                print(f"Tile {tiles}/{total}",flush=True)
                del t,r
    torch.cuda.synchronize()
    info=dict(native_scale=native,precision=str(dtype),tile=TILE,halo=HALO,tiles=tiles,
              peak_allocated_mib=round(torch.cuda.max_memory_allocated()/1048576,2),
              peak_reserved_mib=round(torch.cuda.max_memory_reserved()/1048576,2),
              model_sha256=digest(path),torch=torch.__version__,spandrel=version("spandrel"))
    return Image.fromarray(output),info

def worker(folder):
    folder=Path(folder)
    job=json.loads((folder/"request.json").read_text("utf-8"))
    # Work only on staged immutable RGB input, never an external output path.
    with Image.open(folder/"input.png") as source: image=source.convert("RGB")
    if image.size!=(job["source_width"],job["source_height"]):raise ValueError("Staged dimensions changed")
    mode=job["mode"]
    target=(job["width"],job["height"])
    start=time.perf_counter()
    if mode in AI:
        raw,info=gpu_upscale(image,job["model"])
    else:
        raw=image
        info=dict(native_scale=1,precision="CPU",tile=None,halo=None)
    if raw.size!=target:
        raw=raw.resize(target,Image.Resampling.LANCZOS)
    upscale_seconds=time.perf_counter()-start
    raw.save(folder/"raw.png",compress_level=3)
    start=time.perf_counter()
    final=enhance(raw,job["enhancement"]) if mode in FILTER else raw
    filter_seconds=time.perf_counter()-start
    final.save(folder/"final.png",compress_level=3)
    (folder/"enhancement_info.json").write_text(json.dumps(dict(info,upscale_seconds=upscale_seconds,filter_seconds=filter_seconds),indent=2),encoding="utf-8")

def execute(job,api):
    if job["mode"] in AI:
        checked_model(job["model"])
        if not gpu_python().is_file(): raise ValueError("AI runtime unavailable")
    if any(api.port_open(p) for p in (7860,7861,8188)):
        raise RuntimeError("Close active engine servers before enhancement")
    job_id=datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:8]
    folder=api.JOB_ROOT/job_id
    folder.mkdir(parents=True,exist_ok=False)
    api.save_json(folder/"request.json",job)
    api.emit("job_started",job_id=job_id,engine=OP,mode=job["mode"],folder=str(folder))
    start=time.perf_counter()
    try:
        source=Path(job["input_image"])
        before=digest(source)
        with Image.open(source) as im: im.convert("RGB").save(folder/"input.png",compress_level=3)
        staged=digest(folder/"input.png")
        python=gpu_python() if job["mode"] in AI else sys.executable
        seconds=api.run_worker(python,Path(__file__).resolve(),["worker",folder],folder/"enhancement.log","enhancement")
        api.emit("phase",phase="saving",status="running")
        for name in ("raw.png","final.png"):
            api.verify_image(folder/name,job)
            with Image.open(folder/name) as im: im.load()
        if digest(source)!=before or digest(folder/"input.png")!=staged:raise RuntimeError("Input changed")
        info=api.read_json(folder/"enhancement_info.json")
        result=dict(status="completed",job_id=job_id,engine=OP,operation=OP,mode=job["mode"],
            width=job["width"],height=job["height"],seed=None,steps=None,
            scale=job["scale"],model=job["model"],enhancement=job["enhancement"],
            source_width=job["source_width"],source_height=job["source_height"],
            input_image=str(folder/"input.png"),input_sha256=before,staged_input_sha256=staged,
            raw_image=str(folder/"raw.png"),final_image=str(folder/"final.png"),
            raw_sha256=digest(folder/"raw.png"),sha256=digest(folder/"final.png"),
            generation_seconds=seconds,face_worker_seconds=0,wall_seconds=round(time.perf_counter()-start,2),
            enhancement_info=info)
        api.save_json(folder/"result.json",result)
        api.emit("job_completed",**result)
    except BaseException as exc:
        api.save_json(folder/"result.json",dict(status="failed",job_id=job_id,error=str(exc)))
        raise

if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1]!="worker":
        raise SystemExit("Invalid enhancement worker command")
    worker(sys.argv[2])
