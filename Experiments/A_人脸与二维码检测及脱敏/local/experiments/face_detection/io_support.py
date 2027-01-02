"""Windows-safe file I/O only; no model or experiment configuration logic."""
import contextlib,ctypes,json,msvcrt,os,sys,tempfile,time,uuid
from pathlib import Path

DELAYS=(.02,.04,.08,.16,.32,.64,1.0)  # 8 attempts, at most 2.26 s sleep
_status_failures={}
ATTEMPT=uuid.uuid4().hex

def transient(exc):
    return isinstance(exc,PermissionError) or getattr(exc,'winerror',None) in (5,32,33)

def retry(operation):
    for attempt in range(len(DELAYS)+1):
        try:return operation()
        except OSError as exc:
            if not transient(exc) or attempt==len(DELAYS):raise
            time.sleep(DELAYS[attempt])

def warn(path,message):
    record={'time_ns':time.time_ns(),'path':str(path),'message':message,'attempt':ATTEMPT}
    print('FILE I/O WARNING: '+json.dumps(record),file=sys.stderr,flush=True)
    try:
        folder=Path(path).parent/'io_warnings';folder.mkdir(exist_ok=True)
        (folder/(str(record['time_ns'])+'_'+uuid.uuid4().hex+'.json')).write_text(json.dumps(record),encoding='utf-8')
    except OSError as exc:
        print('FILE I/O WARNING journal unavailable: '+repr(exc),file=sys.stderr,flush=True)

def atomic_write(path,writer,*,critical=True):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=None
    try:
        fd,name=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent);temporary=Path(name)
        with os.fdopen(fd,'wb') as f:
            writer(f);f.flush();os.fsync(f.fileno())
        retry(lambda:os.replace(temporary,path))
    except OSError as exc:
        # Keep failed candidate files for diagnosis; never delete the last committed file.
        if critical or not transient(exc):raise
        key=str(path.resolve());count=_status_failures.get(key,0)+1;_status_failures[key]=count
        warn(path,f'bounded retries exhausted; consecutive failure {count}; candidate={temporary}; {exc!r}')
        if count>=3:raise RuntimeError('Persistent status I/O failure (3 consecutive writes)') from exc
        return False
    key=str(path.resolve())
    if _status_failures.pop(key,0):warn(path,'status writes recovered')
    return True

def write_json(path,value,*,critical=True):
    data=json.dumps(value,indent=2).encode('utf-8')
    return atomic_write(path,lambda f:f.write(data),critical=critical)

def atomic_torch_save(value,path):
    import torch
    return atomic_write(path,lambda f:torch.save(value,f))

def read_json(path):
    """FILE_SHARE_DELETE allows an atomic replace even while this handle is open."""
    path=Path(path)
    def read():
        if os.name!='nt':return json.loads(path.read_text(encoding='utf-8'))
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        create=kernel.CreateFileW;create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE];create.restype=wintypes.HANDLE
        h=create(str(path.resolve()),0x80000000,7,None,3,0x80,None)
        if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
        try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
        except BaseException:
            kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle(h);raise
        with os.fdopen(fd,'rb') as f:return json.loads(f.read().decode('utf-8'))
    return retry(read)

def record_resume(folder,checkpoint,updates):
    folder=Path(folder)/'resume_events';folder.mkdir(exist_ok=True)
    write_json(folder/(str(time.time_ns())+'_'+ATTEMPT+'.json'),{'attempt_id':ATTEMPT,'pid':os.getpid(),'checkpoint':str(checkpoint),'updates':updates})

def record_failure(folder,record):
    # Original failure.json is historical evidence and is never replaced.
    record=dict(record,attempt_id=ATTEMPT,pid=os.getpid())
    try:write_json(Path(folder)/('failure.'+str(time.time_ns())+'.'+ATTEMPT+'.json'),record)
    except BaseException as exc:warn(Path(folder)/'failure.json',f'failure logging failed: {exc!r}; original failure: {record}')

@contextlib.contextmanager
def training_lock(path):
    # No write before acquiring the lock: opening/closing an existing one-byte file suffices.
    f=Path(path).open('a+b')
    try:
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise RuntimeError('Another training process owns the lock')
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
    finally:f.close()

def lock_is_held(path):
    try:
        with training_lock(path):return False
    except RuntimeError:return True
