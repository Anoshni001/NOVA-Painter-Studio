"""P17 editing profiles for the existing Universal Painter API."""
import ast
import base64
import hashlib
from pathlib import Path
from PIL import Image, ImageDraw

MODELS = Path(r'C:\NOVA\MODELS\SmartMask\MobileSAM')
PINS = {
    'mobile_sam_image_encoder.onnx':'580F5FB648EA1062C0AABC26217AED56921985F03F0CBBD852BBA81D760CC749',
    'sam_mask_decoder_single.onnx':'93915FC7C993AB9D59AB8C9CCD3BCE37F7509C81AB4150A74ABD4D2ABBD8570D'
}
SCRIPT = Path(__file__).resolve().parents[2]/'Indrema_FaceID_Lab/webui/scripts/outpainting_mk_2.py'
SCRIPT_PIN = 'BFD85341194DB35709B0D82B36857BEE8B75411CFE39F49D97AD08E6E0822AB9'
MK2_ARGS = [None,128,8,['left','right'],1.0,0.05]
OPS = ('inpainting','outpainting')
GEOMETRY = dict(left=128,right=128,top=0,bottom=0)
COMMON = dict(steps=24,sampler_name='Euler',cfg_scale=5.5,resize_mode=0)
PROFILES = {
    'inpainting':dict(COMMON,denoising_strength=.75,mask_blur=4,inpainting_fill=1,
                      inpaint_full_res=True,inpaint_full_res_padding=32,inpainting_mask_invert=0),
    'emerald_fast':dict(COMMON,denoising_strength=.85,mask_blur=8,inpainting_fill=0,
                        inpaint_full_res=False,inpaint_full_res_padding=32,inpainting_mask_invert=0),
    'emerald_mk2':dict(COMMON,steps=80,sampler_name='Euler a',denoising_strength=.8,
                       script_name='outpainting mk2',script_args=MK2_ARGS)
}

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest().upper()

def model_status():
    status={}
    for name,h in PINS.items():
        try: status[name]='verified' if digest(MODELS/name)==h else 'hash_mismatch'
        except OSError: status[name]='unavailable'
    return status

def mk2_available():
    try:
        data=SCRIPT.read_bytes()
        if hashlib.sha256(data).hexdigest().upper()!=SCRIPT_PIN:return False
        return any(node.name=='run' and [x.arg for x in node.args.args]==
                   'self p _ pixels mask_blur direction noise_q color_variation'.split()
                   for node in ast.walk(ast.parse(data)) if isinstance(node,ast.FunctionDef))
    except (OSError,SyntaxError):return False

def declare(caps):
    ops=caps['engines']['indrema']['operations']
    ops['inpainting']=dict(mode='original',resolutions=[[512,512]],settings=PROFILES['inpainting'],
                           mask_origins=['manual','smart_mask'])
    ops['outpainting']=dict(mode='original',default_method='emerald_fast',source=[512,512],
        validated_output=[768,512],validated_expansion=GEOMETRY,methods={
        'emerald_fast':dict(name='Emerald Fast',overlap=32,settings=PROFILES['emerald_fast'],
                            limitation='Other left/right splits require experimental_geometry=true'),
        'emerald_mk2':dict(name='Emerald MK2',settings=PROFILES['emerald_mk2'],
                           local_verified=mk2_available(),live_check='required_at_runtime')})

def advertise(caps):
    declare(caps)
    status=model_status()
    caps['masks']=dict(manual=True,format='PNG L',worker='smart_mask',smart_mask=True,
        provider='CPUExecutionProvider',models=status,model_available=all(v=='verified' for v in status.values()),
        prompts=['positive','negative','box','previous_logits'],
        operations='load select refine invert brush eraser undo redo clear import export reset release shutdown'.split(),
        refinement=['expand','shrink','feather','invert'])

def read_image(path,mask=False):
    if not isinstance(path,str) or not Path(path).is_absolute() or not Path(path).is_file():
        raise ValueError('Missing absolute '+('mask_path' if mask else 'input_image'))
    try:
        with Image.open(path) as im:
            if im.size!=(512,512):raise ValueError('Expected 512 x 512 '+('mask' if mask else 'input'))
            if mask:
                if im.format!='PNG' or im.mode!='L':raise ValueError('Expected grayscale PNG mask')
                if not im.getbbox():raise ValueError('Empty mask')
            elif im.format not in ('PNG','JPEG'):raise ValueError('Expected PNG/JPEG input')
            im.load()
    except OSError as exc:raise ValueError('Unreadable image or mask') from exc

def refinement(data):
    if not isinstance(data,dict) or set(data)-{'expand','shrink','feather','invert'}:
        raise ValueError('Invalid refinement settings')
    r=dict(dict.fromkeys(('expand','shrink','feather'),0),invert=False)
    r.update(data)
    for k in ('expand','shrink','feather'):
        if type(r[k])!=int or not 0<=r[k]<=64:raise ValueError(k+' must be 0..64')
    if type(r['invert'])!=bool:raise ValueError('invert must be boolean')
    return r

def validate(j):
    if j.get('engine')!='indrema' or j.get('mode')!='original':
        raise ValueError('Editing requires Indrema Original')
    if j.get('all_presets',False) is not False or 'reference' in j:
        raise ValueError('No batch or face reference for editing')
    inp=j['operation']=='inpainting'
    method=j.setdefault('method','inpainting' if inp else 'emerald_fast')
    if method not in (('inpainting',) if inp else ('emerald_fast','emerald_mk2')):
        raise ValueError('Unsupported editing method')
    profile=PROFILES[method]
    common={'operation','method','engine','mode','seed','input_image','prompt','negative_prompt',
            'width','height','all_presets','source_width','source_height'}
    extra={'mask_path','mask_origin','refinement'} if inp else {'expansion','experimental_geometry'}
    if set(j)-common-extra-set(profile):raise ValueError('Unexpected editing fields: '+str(sorted(set(j)-common-extra-set(profile))))
    for k,v in dict(profile,width=512 if inp else 768,height=512,source_width=512,source_height=512).items():
        actual=j.setdefault(k,v)
        if actual!=v or (type(actual)!=type(v) and not (type(v)==float and type(actual)==int)):
            raise ValueError('Unsupported '+k+' for '+method)
    if not isinstance(j.setdefault('negative_prompt',''),str):raise ValueError('Invalid negative prompt')
    for field in ('prompt','negative_prompt'):
        if not isinstance(j.get(field),str) or len(j[field])>16000:
            raise ValueError(field+' must be text up to 16000 characters')
    read_image(j.get('input_image'))
    if inp:
        read_image(j.get('mask_path'),True)
        if j.setdefault('mask_origin','manual') not in ('manual','smart_mask'):raise ValueError('Invalid mask origin')
        j['refinement']=refinement(j.get('refinement',{}))
    else:
        fast=method=='emerald_fast'
        defaults=dict(GEOMETRY,overlap=32) if fast else GEOMETRY.copy()
        supplied=j.get('expansion',{})
        if not isinstance(supplied,dict) or set(supplied)-set(defaults):raise ValueError('Invalid expansion keys')
        geo={**defaults,**supplied}
        if any(type(n)!=int or n<0 for n in geo.values()) or geo['top'] or geo['bottom'] or geo['left']+geo['right']!=256 or geo.get('overlap',0)>64:
            raise ValueError('Invalid horizontal expansion or overlap')
        experimental=j.get('experimental_geometry',False)
        if type(experimental)!=bool or (geo!=defaults and not (fast and experimental)):
            raise ValueError('Only the validated expansion is enabled by default')
        if not fast and not mk2_available():raise ValueError('Native MK2 script missing or signature mismatch')
        j['expansion']=geo

def prepare(j,folder):
    from shutil import copyfile
    source=Path(j['input_image'])
    original=folder/('source'+source.suffix.lower() if source.suffix.lower() in ('.png','.jpg','.jpeg') else 'source.bin')
    h=digest(source)
    copyfile(source,original)
    if digest(original)!=h:raise ValueError('Source changed during copy')
    with Image.open(original) as im: rgb=im.convert('RGB')
    rgb.save(folder/'input.png')
    m=folder/'mask.png'
    data=dict(input_image=str(folder/'input.png'),input_sha256=h,original_copy=str(original),
              original_reference=str(source),input_png_sha256=digest(folder/'input.png'))
    if j['operation']=='inpainting':
        data['mask_origin']=j['mask_origin']
        data['mask_reference']=j['mask_path']
        copyfile(j['mask_path'],m)
        read_image(str(m),True)
    else:
        g=j['expansion']
        left=g['left']
        if j['method']=='emerald_fast':
            import numpy as np
            Image.fromarray(np.pad(np.asarray(rgb),((0,0),(left,g['right']),(0,0)),mode='edge')).save(folder/'expanded-input.png')
            margin=g['overlap']
            data.update(mask_origin='expansion',expanded_sha256=digest(folder/'expanded-input.png'))
        else:
            # Evidence only. The native script constructs its own per-pass masks.
            margin=0
            data['mask_origin']='expansion_footprint_only'
        mask=Image.new('L',(768,512),255)
        ImageDraw.Draw(mask).rectangle((left+(margin if left else 0),0,left+511-(margin if g['right'] else 0),511),fill=0)
        mask.save(m)
    data.update(mask_path=str(m),mask_sha256=digest(m))
    return data

def payload(j,folder,http):
    def encoded(name):return base64.b64encode((folder/name).read_bytes()).decode('ascii')
    method=j['method']
    mk2=method=='emerald_mk2'
    if mk2 and (not mk2_available() or 'outpainting mk2' not in http('/sdapi/v1/scripts').get('img2img',[])):
        raise RuntimeError('Native Outpainting MK2 unavailable for Img2Img')
    p=dict(PROFILES[method],prompt=j['prompt'],negative_prompt=j['negative_prompt'],seed=j['seed'],
           width=512 if mk2 else j['width'],height=512,batch_size=1,n_iter=1,restore_faces=False,
           tiling=False,include_init_images=False,save_images=False,send_images=True,alwayson_scripts={},
           init_images=[encoded('expanded-input.png' if method=='emerald_fast' else 'input.png')])
    if not mk2:p['mask']=encoded('mask.png')
    return p

