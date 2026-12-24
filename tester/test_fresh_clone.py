"""Fresh-clone regression for hotfix HF01.

Run from the repository root: python -B tester/test_fresh_clone.py
Needs Python 3.11+ and Pillow. No model, GPU or network is used.
The end-to-end case runs a real CPU resize job and needs Windows (msvcrt).
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "crystal-garden"
sys.path.insert(0, str(SOURCE / "Studio"))
import runtime_locks


def has_msvcrt():
    return "msvcrt" in sys.modules or importlib.util.find_spec("msvcrt") is not None


def busy(port):
    with socket.socket() as sock:
        sock.settimeout(.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


class Locks(unittest.TestCase):
    def test_created_once_and_never_rewritten(self):
        with tempfile.TemporaryDirectory() as home:
            runtime_locks.ensure(home)
            paths = [Path(home) / name for name in runtime_locks.LOCKS]
            self.assertEqual([p.read_bytes() for p in paths], [b"0", b"0"])
            paths[0].write_bytes(b"keep")
            runtime_locks.ensure(home)
            self.assertEqual(paths[0].read_bytes(), b"keep")

    def test_every_lock_folder_in_source_is_covered(self):
        known = {name.split("/")[0] for name in runtime_locks.LOCKS}
        used = set()
        for path in SOURCE.rglob("*.py"):
            used |= set(re.findall(r"painter-(?:studio|api)-v01", path.read_text("utf-8-sig")))
        self.assertEqual(used, known)


class FreshClone(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "crystal-garden"
        # Local runs may hold private data, so copy tracked files only.
        names = subprocess.check_output(
            ["git", "ls-files", "-z", "."], cwd=SOURCE).decode().split("\0")
        for name in filter(None, names):
            target = self.home / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / name, target)
        roots = {k: str(self.base / k) for k in ("lab", "face", "buffalo", "models", "indrema")}
        (self.home / "Face/LOCAL_PATHS.json").write_text(json.dumps(roots), "utf-8")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("NOVA_")}
        self.env["NOVA_CPU"] = sys.executable

    def python(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", *map(str, args)],
                              cwd=self.home / "Studio", env=self.env, capture_output=True,
                              text=True, encoding="utf-8", timeout=120)

    def test_model_folders_follow_configured_root(self):
        code = ("import sys;sys.path.insert(0,'.');import editor_adapter as e,enhancement_adapter as h;"
                "print(e.MODELS);print(h.model_dir())")
        done = self.python("-c", code)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([Path(x) for x in done.stdout.splitlines()],
                         [self.base / "models/SmartMask/MobileSAM",
                          self.base / "models/Upscale/Real-ESRGAN"])

    @unittest.skipUnless(has_msvcrt(), "needs Windows msvcrt")
    def test_quick_resize_job(self):
        if any(map(busy, (7860, 7861, 8188))):
            self.skipTest("an engine server is running")
        from PIL import Image
        request = self.home / "Studio/studio-requests/test"
        request.mkdir(parents=True)
        image = request / "in.png"
        Image.linear_gradient("L").convert("RGB").save(image)
        (request / "input.json").write_text(json.dumps(dict(
            operation="enhancement", engine="enhancement", mode="quick",
            scale=2, input_image=str(image))), "utf-8")
        done = self.python("studio_bridge.py", "run", request / "input.json")
        self.assertEqual(done.returncode, 0, done.stdout[-2000:] + done.stderr[-2000:])
        final, = (self.home / "Studio/jobs").glob("*/final.png")
        with Image.open(final) as result:
            self.assertEqual(result.size, (512, 512))


if __name__ == "__main__":
    unittest.main(verbosity=2)
