"""Windows CPython. Assign suspended launcher before any Python/venv child can run."""
import _winapi as win
import ctypes as c
from ctypes import wintypes as w
import os,subprocess,msvcrt,time

k=c.WinDLL('kernel32',use_last_error=True)

def api(name,result,*types):
    fn=getattr(k,name)
    fn.argtypes=types
    fn.restype=result
    return fn
H=w.HANDLE
new=api('CreateJobObjectW',H,c.c_void_p,w.LPCWSTR)
assign=api('AssignProcessToJobObject',w.BOOL,H,H)
setinfo=api('SetInformationJobObject',w.BOOL,H,w.INT,c.c_void_p,w.DWORD)
query=api('QueryInformationJobObject',w.BOOL,H,w.INT,c.c_void_p,w.DWORD,c.c_void_p)
resume=api('ResumeThread',w.DWORD,H)
terminate=api('TerminateJobObject',w.BOOL,H,w.UINT)

def check(ok):
    if not ok:raise c.WinError(c.get_last_error())

def drain(job):
    check(terminate(job,124))
    limit=time.monotonic()+10
    while True:
        # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION, ActiveProcesses at offset 40.
        accounting=c.create_string_buffer(48)
        check(query(job,1,accounting,48,None))
        if not w.DWORD.from_buffer(accounting,40).value:return
        if time.monotonic()>limit:raise RuntimeError('Owned process cleanup timed out')
        time.sleep(.03)

def run(argv,folder,timeout,record):
    if c.sizeof(H)!=8:raise RuntimeError('64-bit Windows required')
    job=new(None,None)
    check(job)
    proc=thread=None
    owned=False
    try:
        # 64-bit JOBOBJECT_EXTENDED_LIMIT_INFORMATION / KILL_ON_JOB_CLOSE.
        info=c.create_string_buffer(144)
        w.DWORD.from_buffer(info,16).value=0x2000
        check(setinfo(job,9,info,144))
        env=os.environ.copy()
        for name in ['PYTHONPATH','PYTHONHOME','COMMANDLINE_ARGS','TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD']:
            env.pop(name,None)
        env.update(PYTHONNOUSERSITE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
                                                    HF_HUB_DISABLE_TELEMETRY='1',GRADIO_ANALYTICS_ENABLED='False',
                                                    NO_ALBUMENTATIONS_UPDATE='1',SD_WEBUI_CACHE_DIR=str(folder/'server-cache'))
        with (folder/'worker.log').open('xb') as log,open(os.devnull,'rb') as stdin:
            si=subprocess.STARTUPINFO()
            si.dwFlags=subprocess.STARTF_USESTDHANDLES
            si.hStdOutput=si.hStdError=msvcrt.get_osfhandle(log.fileno())
            si.hStdInput=msvcrt.get_osfhandle(stdin.fileno())
            handles=[si.hStdInput,si.hStdOutput]
            si.lpAttributeList={'handle_list':handles}
            try:
                for h in handles:os.set_handle_inheritable(h,True)
                proc,thread,pid,_=win.CreateProcess(argv[0],subprocess.list2cmdline(argv),None,None,True,
                        subprocess.CREATE_NO_WINDOW|4,env,str(folder),si)
            finally:
                for h in handles:os.set_handle_inheritable(h,False)
            record['pid']=pid
            check(assign(job,proc))
            owned=True
            check(resume(thread)!=0xffffffff)
            record['timed_out']=win.WaitForSingleObject(proc,max(1,int(timeout*1000)))==win.WAIT_TIMEOUT
    finally:
        try:
            if proc is not None:
                if owned:drain(job)
                else:win.TerminateProcess(proc,125)
                if win.WaitForSingleObject(proc,10000)!=0:raise RuntimeError('Worker did not exit')
                record['exit_code']=win.GetExitCodeProcess(proc)
                record['cleanup']='tree_empty'
        finally:
            for handle in [thread,proc,job]:
                if handle is not None:win.CloseHandle(handle)
