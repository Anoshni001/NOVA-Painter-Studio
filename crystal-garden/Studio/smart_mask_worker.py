"""P17 local JSONL image session. No CUDA, download or diffusion endpoint."""
import base64
import hashlib
import io
import json
import math
import os
import sys
import time
import uuid
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import editor_adapter as editor

MAX_PIXELS = 8_388_608
HISTORY_BYTES = 64 * 1024**2
MAX_STATES = 24
MAX_LINE = 1024**2


def require(test, message):
    if not test:
        raise ValueError(message)


def coord(n, limit):
    require(type(n) in (int,float) and math.isfinite(n) and 0 <= n <= limit-1,
            'Coordinate outside image')
    return n


def render(mask, r):
    out = mask
    for name, fn in [('expand', cv2.dilate), ('shrink', cv2.erode)]:
        radius = r[name]
        if radius:
            size = 2*radius+1
            out = fn(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(size,size)))
    radius = r['feather']
    if radius:
        size = 2*radius+1
        out = cv2.GaussianBlur(out,(size,size),radius/3)
    return 255-out if r['invert'] else out


def png(a):
    buf=io.BytesIO()
    Image.fromarray(a).save(buf,format='PNG')
    return buf.getvalue()


def local_file(value):
    require(isinstance(value,str) and Path(value).is_absolute(),'Absolute path required')
    return Path(value)


class Worker:
    def __init__(self):
        self.models=None
        self.release()

    def release(self):
        self.image=self.sid=self.embedding=None
        self.undo=[]
        self.redo=[]
        self.state=None
        self.calls=0

    def load(self,q):
        self.release()
        p=local_file(q.get('path'))
        with Image.open(p) as im:
            w,h=im.size
            require(im.format in ('PNG','JPEG') and w*h<=MAX_PIXELS and max(w,h)<=8192,
                    'Expected PNG/JPEG <= 8 Mi pixels and <=8192 per axis')
            self.image=im.convert('RGB')
        self.w,self.h=w,h
        self.sid=uuid.uuid4().hex
        self.state=(np.zeros((h,w),np.uint8),editor.refinement({}),False,None)
        return dict(pid=os.getpid(),width=w,height=h,source_sha256=editor.digest(p))

    def encode(self):
        if self.embedding is not None:return {}
        if self.models is None:
            import onnxruntime as ort
            files=[]
            for name,pin in editor.PINS.items():
                data=(editor.MODELS/name).read_bytes()
                require(hashlib.sha256(data).hexdigest().upper()==pin,'Model hash mismatch: '+name)
                files.append(data)
            opts=ort.SessionOptions()
            opts.intra_op_num_threads=4
            opts.inter_op_num_threads=1
            models=[ort.InferenceSession(data,sess_options=opts,providers=['CPUExecutionProvider']) for data in files]
            for m in models:
                m.disable_fallback()
                require(m.get_providers()==['CPUExecutionProvider'],'Unexpected ONNX provider')
            self.models=models
        scale=1024/max(self.w,self.h)
        self.rw=max(1,int(self.w*scale+.5))
        self.rh=max(1,int(self.h*scale+.5))
        start=time.perf_counter()
        # Graph includes normalization and padding.
        rgb=np.asarray(cv2.resize(np.asarray(self.image),(self.rw,self.rh),interpolation=cv2.INTER_LINEAR),np.float32)
        emb=self.models[0].run(['image_embeddings'],{'input_image':rgb})[0]
        require(emb.shape==(1,256,64,64) and emb.dtype==np.float32 and np.isfinite(emb).all(),
                'Encoder contract mismatch')
        self.embedding=emb
        self.calls+=1
        return dict(encoding_ms=round((time.perf_counter()-start)*1000,3))

    def select(self,q):
        _,_,manual,previous=self.state
        require(not manual or q.get('replace_manual') is True,'Manual edits present. Confirm replace_manual=true')
        use=q.get('previous',False)
        require(type(use)==bool and (not use or previous is not None),'No compatible previous logits')
        points=q.get('points',[])
        require(isinstance(points,list) and len(points)<=256,'At most 256 points')
        xy=[]
        labels=[]
        for pt in points:
            require(isinstance(pt,list) and len(pt)==3,'Expected [x,y,label]')
            x,y,label=pt
            require(type(label)==int and label in (0,1),'Invalid point label')
            xy.append([coord(x,self.w),coord(y,self.h)])
            labels.append(label)
        box=q.get('box')
        if box is not None:
            require(isinstance(box,list) and len(box)==4,'Expected box [x0,y0,x1,y1]')
            x,y,u,v=box
            xy.extend([[coord(x,self.w),coord(y,self.h)],[coord(u,self.w),coord(v,self.h)]])
            require(x<u and y<v,'Invalid box order')
            labels.extend([2,3])
        else:
            require(xy,'Supply points or box')
            xy.append([0,0])
            labels.append(-1)
        timing=self.encode()
        feed=dict(image_embeddings=self.embedding,
                  point_coords=np.asarray([xy],np.float32)*np.asarray([self.rw/self.w,self.rh/self.h],np.float32),
                  point_labels=np.asarray([labels],np.float32),
                  mask_input=previous if use else np.zeros((1,1,256,256),np.float32),
                  has_mask_input=np.array([float(use)],np.float32),
                  orig_im_size=np.array([self.h,self.w],np.float32))
        start=time.perf_counter()
        masks,score,logits=self.models[1].run(['masks','iou_predictions','low_res_masks'],feed)
        timing['decoder_ms']=round((time.perf_counter()-start)*1000,3)
        require(masks.shape==(1,1,self.h,self.w) and logits.shape==(1,1,256,256)
                and score.shape==(1,1) and all(np.isfinite(x).all() for x in (masks,score,logits)),
                'Decoder contract mismatch')
        self.commit((np.where(masks[0,0]>0,255,0).astype(np.uint8),editor.refinement({}),False,logits))
        return dict(timing,iou_raw=float(score[0,0]),providers=[m.get_providers() for m in self.models])

    @staticmethod
    def cost(s):
        return s[0].nbytes+(s[3].nbytes if s[3] is not None else 0)

    def commit(self,state):
        self.undo.append(self.state)
        self.redo.clear()
        self.state=state
        while len(self.undo)>MAX_STATES or sum(map(self.cost,self.undo))+self.cost(state)>HISTORY_BYTES:
            self.undo.pop(0)

    def edit(self,q,op):
        mask,r,manual,logits=self.state
        if op in ('undo','redo'):
            src,dst=(self.undo,self.redo) if op=='undo' else (self.redo,self.undo)
            require(src,'Nothing to '+op)
            dst.append(self.state)
            self.state=src.pop()
        elif op in ('refine','invert'):
            r=editor.refinement(q['settings']) if op=='refine' else dict(r,invert=not r['invert'])
            if r!=self.state[1]:self.commit((mask,r,manual,logits))
        elif op in ('brush','eraser'):
            points=q['points']
            radius=q['radius']
            require(type(radius)==int and 1<=radius<=256,'Invalid radius')
            require(isinstance(points,list) and 1<=len(points)<=4096,'Invalid stroke length')
            out=mask.copy()
            color=255 if op=='brush' else 0
            last=None
            for x,y in points:
                pt=(round(coord(x,self.w)),round(coord(y,self.h)))
                if last is not None:cv2.line(out,last,pt,color,radius*2)
                cv2.circle(out,pt,radius,color,-1)
                last=pt
            self.commit((out,r,True,None))
        elif op=='import':
            require(not manual or q.get('replace_manual') is True,'Confirm replace_manual=true')
            with Image.open(local_file(q.get('path'))) as im:
                require(im.format=='PNG' and im.mode=='L' and im.size==(self.w,self.h),
                        'Mask must be a matching grayscale PNG')
                self.commit((np.array(im),editor.refinement({}),True,None))
        elif op in ('clear','reset'):
            self.commit((np.zeros_like(mask),editor.refinement({}),False,None))
        else:raise ValueError('Unknown operation')

    def handle(self,q):
        require(isinstance(q,dict),'Expected object')
        op=q.get('op')
        extra={}
        if op=='shutdown':
            self.release()
            self.models=None
            return dict(shutdown=True)
        if op=='load':extra=self.load(q)
        else:
            require(self.sid and q.get('session')==self.sid,'Stale or missing image session')
            if op=='release':
                self.release()
                return dict(released=True)
            if op=='select':extra=self.select(q)
            elif op!='export':self.edit(q,op)
        mask,r,manual,_=self.state
        preview=render(mask,r)
        if op=='export' or q.get('preview'):
            data=png(preview)
            if op=='export':
                path=local_file(q.get('path'))
                require(path.suffix.lower()=='.png','Use a new PNG file')
                with path.open('xb') as f:f.write(data)
                extra.update(path=str(path),sha256=hashlib.sha256(data).hexdigest().upper())
            if q.get('preview'):extra['png_base64']=base64.b64encode(data).decode('ascii')
        return dict(extra,session=self.sid,encoder_calls=self.calls,
                    embedding_bytes=0 if self.embedding is None else self.embedding.nbytes,
                    history_bytes=sum(map(self.cost,self.undo+self.redo+[self.state])),
                    undo=len(self.undo),redo=len(self.redo),settings=r,manual=manual,
                    nonzero=int(np.count_nonzero(preview)),mask_digest=hashlib.sha256(preview).hexdigest())


def main():
    worker=Worker()
    try:
        while True:
            line=sys.stdin.buffer.readline(MAX_LINE+1)
            if not line:break
            request_id=None
            try:
                if len(line)>MAX_LINE:
                    while line and not line.endswith(b'\n'):line=sys.stdin.buffer.readline(MAX_LINE)
                    raise ValueError('JSONL request exceeds 1 MiB')
                q=json.loads(line)
                if isinstance(q,dict):request_id=q.get('id')
                require(type(request_id) in (str,int,type(None)),'Invalid id')
                result=dict(event='mask_result',id=request_id,**worker.handle(q))
            except Exception as exc:
                result=dict(event='mask_error',id=request_id if type(request_id) in (str,int) else None,
                            error_type=type(exc).__name__,error=str(exc))
            print(json.dumps(result,allow_nan=False),flush=True)
            if result.get('shutdown'):break
    finally:
        worker.release()
        worker.models=None

