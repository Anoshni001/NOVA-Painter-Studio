import studio_bridge as b
from contextlib import ExitStack
with ExitStack() as stack:
    for name in ['painter-studio-v01/studio.lock','painter-api-v01/painter.lock']:
        f=stack.enter_context((b.PAINTER/name).open('r+b'))
        b.msvcrt.locking(f.fileno(),b.msvcrt.LK_NBLCK,1)
    folder=b.ROOT/'regression'/'lifecycle'
    folder.mkdir(exist_ok=True)
    p=b.start_server(folder)
    try:
        b.await_server(p)
        print('pid',p.pid)
    finally:
        b.stop_server(p)
        print('exit',p.poll(),'port',b.port_open(7861))
