"""Mock subprocess creation only. No engine execution."""
from pathlib import Path
import sys,json,tempfile,unittest,hashlib
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path.cwd()))
import studio_bridge as b
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Server(unittest.TestCase):
 def test_args(self):
    config=b.LAB/'faceid-config.json'
    ui=b.LAB/'faceid-ui-config.json'
    original=digest(config),digest(ui)
    for operation,method in [('inpainting','inpainting'),('outpainting','emerald_fast'),('outpainting','emerald_mk2'),('txt2img',''),('img2img','')]:
        with self.subTest(op=operation,method=method),tempfile.TemporaryDirectory() as t,patch.object(b,'port_open',return_value=False),patch.object(b.subprocess,'Popen') as proc:
            p=Path(t)
            (p/'job.json').write_text(json.dumps(dict(operation=operation,method=method)))
            b.start_server(p)
            args=proc.call_args.args[0]
            settings=Path(args[args.index('--ui-settings-file')+1])
            self.assertIn('--no-prompt-history',args)
            if method:
                self.assertEqual(settings.parent,p)
                opts=json.loads(settings.read_text())
                self.assertIs(opts['samples_save'],False)
                self.assertIs(opts['grid_save'],False)
                self.assertEqual(Path(opts['outdir_img2img_samples']).parent,p)
                self.assertEqual(digest(p/'server-ui.json'),digest(ui))
                self.assertIn('SD_WEBUI_CACHE_DIR',proc.call_args.kwargs['env'])
                old=json.loads(config.read_text('utf-8-sig'))
                for k in old.keys()-{'samples_save','grid_save','outdir_img2img_samples','outdir_img2img_grids'}:self.assertEqual(opts[k],old[k])
            else:self.assertEqual(settings,config)
    self.assertEqual(original,(digest(config),digest(ui)))
 def test_stop_while_loading(self):
    with tempfile.TemporaryDirectory() as t,patch.object(b,'port_open',return_value=False),patch.object(b,'start_server') as start,patch.object(b,'stop_server') as stop,patch.object(b.subprocess,'Popen') as controller:
        p=Path(t)
        q=p/'input.json'
        src=next(Path('../outputs').glob('P17D_*/emerald_fast-actual/request.json'))
        q.write_bytes(src.read_bytes())
        def stop_now(*args):(p/'stop.local').touch()
        with patch.object(b,'await_server',side_effect=stop_now),self.assertRaisesRegex(RuntimeError,'Local stop'):
            b.run(q)
        controller.assert_not_called()
        stop.assert_called_once_with(start.return_value)
 def test_unavailable_model(self):
    import smart_mask_worker as sm
    import editor_adapter as ed
    w=sm.Worker()
    p=next(Path('../outputs').glob('P17C1E_*/original.png')).resolve()
    r=w.handle(dict(op='load',path=str(p)))
    with tempfile.TemporaryDirectory() as t,patch.object(ed,'MODELS',Path(t)):
        with self.assertRaises(FileNotFoundError):w.handle(dict(op='select',session=r['session'],points=[[40,40,1]]))
        a=w.handle(dict(op='brush',session=r['session'],points=[[40,40]],radius=5))
        self.assertGreater(a['nonzero'],0)
        self.assertEqual(a['encoder_calls'],0)
    w.handle(dict(op='shutdown'))
if __name__=='__main__':unittest.main(verbosity=2)
