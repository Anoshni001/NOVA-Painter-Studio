import ast
import base64
import csv
import hashlib
import io
import json
import msvcrt
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid

from datetime import datetime
from pathlib import Path
from urllib.request import (
    Request, build_opener, ProxyHandler
)
from urllib.error import HTTPError

from PIL import Image


ROOT = Path(__file__).resolve().parent
PAINTER = ROOT.parent
sys.path.insert(0,str(ROOT))
import editor_adapter as editor
import enhancement_adapter as enhancement
JOB_ROOT = ROOT / "jobs"

FREEZE = PAINTER / "freeze" / "P11_20261215_015536"

from runtime_paths import IND as FACELAB

from runtime_paths import MODELS,CPU,BUFFALO,BONSAI
BONSAI_MODEL=MODELS/'Bonsai-Image/bonsai-image-ternary-4B-gemlite-2bit'
def compiler_cache():
    # Triton on Windows can pass cache names through a narrow string API.
    import tempfile
    root=Path(os.environ.get('NOVA_TRITON_TEMP') or tempfile.gettempdir())
    if not root.is_absolute() or not root.resolve().as_posix().isascii() or not root.is_dir() or root.drive.startswith(chr(92)):
        raise ValueError('Set NOVA_TRITON_TEMP to an existing local ASCII directory')
    return tempfile.TemporaryDirectory(prefix='nova-',dir=root,ignore_cleanup_errors=True)
FACE_MODELS=BUFFALO
SWAPPER=MODELS/'Face-Consistency/ReActor/inswapper_128.onnx'

BASE = "http://127.0.0.1:7861"

CAPABILITIES = {
    "api_version": "0.1",
    "engines": {
        "bonsai": {
            "modes": ["original", "fast"],
            "resolutions": [[512, 512], [768, 1280]],
            "steps": [4],
            "default_steps": 4
        },
        "indrema": {
            "modes": [
                "original", "fast", "faceid", "hybrid"
            ],
            "resolutions": [[512, 512]],
            "steps": [24],
            "default_steps": 24
        }
    },
    "progress": "phase_events",
    "server_management": "manual",
    "remote_cancel": False
}


# Keep legacy resolutions for P15 GUI until C04 consumes the new matrix.
HIGH_RES = [[512, 512], [768, 1280], [1280, 768]]
CAPABILITIES["engines"]["indrema"].update({
    "resolution_by_mode": {"original": HIGH_RES, "fast": [[512,512]],
                           "faceid": [[512,512]], "hybrid": [[512,512]]},
    "operations": {"txt2img": True, "img2img": {
        "resolutions": HIGH_RES, "mode": "original", "presets": [0.25,0.5,0.75],
        "default_strength": 0.5, "range": [0.05,0.95], "all_presets": True}}
})


editor.declare(CAPABILITIES)

def emit(event, **data):
    print(
        json.dumps(
            {"event": event, **data},
            ensure_ascii=True
        ),
        flush=True
    )


def read_json(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8-sig")
    )


def save_json(path, data):
    Path(path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def sha256(path):
    h = hashlib.sha256()

    with Path(path).open("rb") as f:
        for block in iter(
            lambda: f.read(1024 * 1024), b""
        ):
            h.update(block)

    return h.hexdigest().upper()



def normalize_windows_path(value):
    path = os.path.normcase(
        os.path.normpath(str(Path(value).resolve()))
    )

    prefix = "\\\\?\\"
    unc_prefix = prefix + "unc\\"

    if path.startswith(unc_prefix):
        return "\\\\" + path[len(unc_prefix):]

    if path.startswith(prefix):
        return path[len(prefix):]

    return path


def verify_frozen_source(name):
    path = FREEZE / "core" / name

    with (FREEZE / "SHA256_MANIFEST.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        rows = list(csv.DictReader(f))

    matches = [
        r for r in rows
        if tuple(Path(r["path"]).parts[-3:]) == (FREEZE.name,"core",name)
    ]

    if len(matches) != 1:
        raise RuntimeError(
            f"Frozen source not in manifest: {name}"
        )

    if sha256(path) != matches[0]["sha256"].upper():
        raise RuntimeError(
            f"Frozen source hash mismatch: {name}"
        )

    return path


def validate_job(data):
    if isinstance(data, dict) and data.get("operation") == enhancement.OP:
        return enhancement.validate(data)
    job = dict(data)

    engine = job.get("engine")

    if engine not in CAPABILITIES["engines"]:
        raise ValueError("Unsupported engine")

    caps = CAPABILITIES["engines"][engine]

    job.setdefault(
        "mode",
        "fast" if job.get("reference") else "original"
    )

    editing = job.get("operation") in editor.OPS
    if editing:
        editor.validate(job)
    job.setdefault("width", 512)
    job.setdefault("height", 512)
    job.setdefault("seed", 42)
    job.setdefault("steps", caps["default_steps"])

    if job["mode"] not in caps["modes"]:
        raise ValueError("Unsupported engine/mode pair")

    for key in ("width", "height", "steps", "seed"):
        if type(job[key]) is not int:
            raise ValueError(f"{key} must be an integer")

    operation = job.get("operation", "txt2img")
    if not editing and operation not in ("txt2img", "img2img"):
        raise ValueError("Unsupported operation")
    if operation == "img2img":
        if engine != "indrema" or job["mode"] != "original":
            raise ValueError("Img2Img requires Indrema original mode")
        if not isinstance(job.get("input_image"), str) or not job["input_image"]:
            raise ValueError("Input image required")
        source = Path(job["input_image"])
        if not source.is_file():
            raise ValueError("Input image missing")
        with Image.open(source) as image:
            if image.format not in ("PNG", "JPEG") or image.width * image.height > 25_000_000:
                raise ValueError("Input must be PNG/JPEG, maximum 25 MP")
            if image.size != (job["width"], job["height"]):
                raise ValueError("Input dimensions must match output resolution")
            image.verify()
        job["input_image"] = str(source.resolve())
        strength = job.get("denoising_strength", 0.5)
        if type(strength) not in (int, float) or not 0.05 <= strength <= 0.95:
            raise ValueError("Denoising strength must be 0.05-0.95")
        job["denoising_strength"] = float(strength)
        if type(job.get("all_presets", False)) is not bool:
            raise ValueError("all_presets must be boolean")
        job["operation"] = operation
    elif job.get("all_presets"):
        raise ValueError("All presets requires Img2Img")
    allowed = caps.get("resolution_by_mode", {}).get(job["mode"], caps["resolutions"])
    if not editing and [job["width"], job["height"]] not in allowed:
        raise ValueError("Resolution not validated")

    if not editing and job["steps"] not in caps["steps"]:
        raise ValueError("Steps not validated")

    if not 0 <= job["seed"] <= 4294967295:
        raise ValueError("Invalid seed")

    if not isinstance(job.get("prompt"), str):
        raise ValueError("Prompt must be text")

    if not job["prompt"].strip():
        raise ValueError("Prompt is empty")

    if job["mode"] != "original":
        reference = Path(job.get("reference", ""))

        if not reference.is_file():
            raise ValueError("Reference image required")

        with Image.open(reference) as image:
            image.verify()

        job["reference"] = str(reference.resolve())

    return job


def port_open(port):
    try:
        with socket.create_connection(
            ("127.0.0.1", port), timeout=1
        ):
            return True
    except OSError:
        return False


def set_assignment(code, name, expression):
    tree = ast.parse(code)

    matches = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == name
    ]

    if len(matches) != 1:
        raise RuntimeError(
            f"Unexpected baseline assignment: {name}"
        )

    node = matches[0]

    raw = code.encode("utf-8")
    lines = raw.splitlines(keepends=True)

    start = (
        sum(map(len, lines[:node.lineno - 1]))
        + node.col_offset
    )

    end = (
        sum(map(len, lines[:node.end_lineno - 1]))
        + node.end_col_offset
    )

    return (
        raw[:start]
        + expression.encode("utf-8")
        + raw[end:]
    ).decode("utf-8")


def write_worker(path, code):
    compile(code, str(path), "exec")
    path.write_text(code, encoding="utf-8")


def run_worker(python, script, args, log, phase):
    command = [
        str(python),
        "-I", "-B", "-X", "utf8", "-u",
        str(script),
        *map(str, args)
    ]

    emit("phase", phase=phase, status="running")

    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"

    t = time.perf_counter()

    with log.open("w", encoding="utf-8") as f:

        process = subprocess.Popen(
            command,
            cwd=str(PAINTER),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        try:
            for line in process.stdout:
                f.write(line)
                f.flush()

                emit(
                    "worker_log",
                    phase=phase,
                    message=line.rstrip()
                )

            rc = process.wait()

        except BaseException:
            if process.poll() is None:
                process.kill()
                process.wait()
            raise

        finally:
            process.stdout.close()

    if rc != 0:
        raise RuntimeError(
            f"{phase} failed: {rc}; log={log}"
        )

    elapsed = round(time.perf_counter() - t, 2)

    emit(
        "phase", phase=phase,
        status="completed", seconds=elapsed
    )

    return elapsed


def verify_image(path, job):
    with Image.open(path) as image:
        if image.size != (job["width"], job["height"]):
            raise RuntimeError("Unexpected resolution")

        image.verify()


def bonsai_generate(job, folder, release):

    if port_open(7860) or port_open(7861):
        raise RuntimeError(
            "Close Indrema servers before Bonsai"
        )

    source = verify_frozen_source("p07_lowvram_v1.py")

    code = source.read_text(encoding="utf-8-sig")

    values = {
        "prompt": ascii(job["prompt"]),
        "width": str(job["width"]),
        "height": str(job["height"]),
        "seed": str(job["seed"]),
        "steps": str(job["steps"])
    }

    for key, value in values.items():
        code = set_assignment(code, key, value)

    old = "== (512, 512)"

    if code.count(old) != 2:
        raise RuntimeError(
            "Unexpected Bonsai resolution checks"
        )

    code = code.replace(old, "== (width, height)")

    worker = folder / "bonsai_worker.py"

    code=code.replace('from backend_gpu import pipeline_gpu', 'sys.path.insert(0, '+repr(str(PAINTER/'components'))+')\nfrom backend_gpu import pipeline_gpu')
    write_worker(worker, code)

    with compiler_cache() as cache:
        seed=os.environ.get('NOVA_BONSAI_CACHE')
        if seed:
            source=Path(seed)
            if not source.is_absolute() or source.drive.startswith(chr(92)) or not source.is_dir():
                raise ValueError('Use an absolute local NOVA_BONSAI_CACHE')
            for n,h in read_json(ROOT/'cache_pins.json').items():
                src=source/n
                dst=Path(cache)/'outputs'/n
                if not dst.resolve().is_relative_to(Path(cache).resolve()) or not src.resolve().is_relative_to(source.resolve()):
                    raise ValueError('Unexpected cache path')
                dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,dst)
                if sha256(dst).lower()!=h:raise ValueError('Bonsai cache fingerprint changed')
        return run_worker(
            BONSAI,
            worker,
            [
                BONSAI_MODEL,
                folder / "raw.png",
                cache
            ],
            folder / "generation.log",
            "bonsai_generation"
        )


OPENER = build_opener(ProxyHandler({}))


def http_json(endpoint, payload=None, timeout=30):

    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    request = Request(
        BASE + endpoint,
        data=data,
        headers={"Content-Type": "application/json"}
    )

    try:
        with OPENER.open(
            request, timeout=timeout
        ) as response:
            return json.load(response)

    except HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"HTTP {e.code}: {body[:4000]}"
        ) from e


def indrema_generate(job, folder):

    if port_open(7860):
        raise RuntimeError(
            "Close original Indrema on port 7860"
        )

    if not port_open(7861):
        raise RuntimeError(
            "Start isolated FaceID Lab on port 7861"
        )

    validation = read_json(
        FACELAB / "P103_validation.json"
    )

    options = http_json("/sdapi/v1/options")

    if "d5946614cd" not in options.get(
        "sd_model_checkpoint", ""
    ):
        raise RuntimeError("Wrong checkpoint")

    state = http_json(
        "/sdapi/v1/progress?skip_current_image=true"
    ).get("state", {})

    if state.get("job_count", 0) > 0:
        raise RuntimeError("Indrema server is busy")

    faceid = job["mode"] in ("faceid", "hybrid")

    payload = {
        "prompt": job["prompt"],
        "negative_prompt": job.get(
            "negative_prompt",
            "blurry, low quality, distorted face, "
            "bad anatomy, deformed, duplicate person"
        ),
        "seed": job["seed"],
        "subseed": -1,
        "subseed_strength": 0,
        "width": job["width"],
        "height": job["height"],
        "steps": job["steps"],
        "cfg_scale": 5.5,
        "sampler_name": "Euler",
        "batch_size": 1,
        "n_iter": 1,
        "enable_hr": False,
        "restore_faces": False,
        "tiling": False,
        "send_images": True,
        "save_images": False,
        "styles": [],
        "alwayson_scripts": {},
        "override_settings": {
            "CLIP_stop_at_last_layers": 1
        },
        "override_settings_restore_afterwards": True
    }

    if faceid:
        config = read_json(
            FACELAB / "faceid-config.json"
        )

        if config.get(
            "controlnet_clip_detector_on_cpu"
        ) is not True:
            raise RuntimeError(
                "FaceID CPU setting not enabled"
            )

        models = http_json(
            "/controlnet/model_list"
        )["model_list"]

        if validation["faceid_model"] not in models:
            raise RuntimeError("FaceID model missing")

        reference64 = base64.b64encode(
            (folder / "reference.png").read_bytes()
        ).decode("ascii")

        payload["prompt"] += (
            " <lora:"
            + validation["faceid_lora"]
            + ":0.6>"
        )

        payload["alwayson_scripts"] = {
            "ControlNet": {
                "args": [{
                    "enabled": True,
                    "module": validation["faceid_module"],
                    "model": validation["faceid_model"],
                    "image": {
                        "image": reference64,
                        "mask": None
                    },
                    "weight": 0.8,
                    "resize_mode": "Crop and Resize",
                    "low_vram": True,
                    "processor_res": 512,
                    "threshold_a": -1,
                    "threshold_b": -1,
                    "guidance_start": 0,
                    "guidance_end": 1,
                    "pixel_perfect": False,
                    "control_mode": "Balanced",
                    "save_detected_map": False
                }]
            }
        }

    emit(
        "phase",
        phase="indrema_generation",
        status="running"
    )

    t = time.perf_counter()

    endpoint = "/sdapi/v1/txt2img"
    if job.get("operation") == "img2img":
        endpoint = "/sdapi/v1/img2img"
        payload.pop("enable_hr", None)
        payload.update(init_images=[base64.b64encode((folder / "input.png").read_bytes()).decode("ascii")],
                       denoising_strength=job["denoising_strength"], resize_mode=0,
                       include_init_images=False)
    if job.get("operation") in editor.OPS:
        endpoint = "/sdapi/v1/img2img"
        payload = editor.payload(job,folder,http_json)
    result = http_json(
        endpoint,
        payload,
        timeout=1800
    )

    info = json.loads(result["info"])

    save_json(folder / "generation_info.json", info)

    if info.get("seed") != job["seed"]:
        raise RuntimeError("Unexpected output seed")

    metadata = " ".join(info.get("infotexts", []))

    if faceid:
        if (
            "ControlNet" not in metadata
            or "ip-adapter-faceid-plusv2_sd15" not in metadata
        ):
            raise RuntimeError("FaceID metadata missing")

    elif "ControlNet 0:" in metadata:
        raise RuntimeError("Unexpected ControlNet")

    raw = base64.b64decode(
        result["images"][0].split(",")[-1]
    )

    with Image.open(io.BytesIO(raw)) as image:
        image.save(folder / "raw.png", format="PNG")

    elapsed = round(time.perf_counter() - t, 2)

    emit(
        "phase",
        phase="indrema_generation",
        status="completed",
        seconds=elapsed
    )

    return elapsed


def face_process(folder, release):

    source = verify_frozen_source("p09_face_cpu.py")

    code = source.read_text(encoding="utf-8-sig")

    code = set_assignment(
        code,
        "originals",
        '[input_dir / "reference.png", '
        'input_dir / "raw.png"]'
    )

    worker = folder / "face_worker.py"

    write_worker(worker, code)

    elapsed = run_worker(
        CPU,
        worker,
        [FACE_MODELS, SWAPPER, folder, folder],
        folder / "face.log",
        "face_processing"
    )

    result = folder / "raw_FaceH01.png"

    if not result.is_file():
        raise RuntimeError("Face output missing")

    shutil.copyfile(result, folder / "final.png")

    return elapsed


def execute(job):
    if job.get("operation") == enhancement.OP:
        return enhancement.execute(job, sys.modules[__name__])
    release = read_json(
        FREEZE / "BASELINE_RELEASE.json"
    )

    if release["status"] != "LOGICAL_BASELINE_FROZEN":
        raise RuntimeError("Invalid engine baseline")

    job_id = (
        datetime.now().strftime("%Y%m%d_%H%M%S")
        + "_" + uuid.uuid4().hex[:8]
    )

    folder = JOB_ROOT / job_id
    folder.mkdir(parents=True, exist_ok=False)

    save_json(folder / "request.json", job)

    emit(
        "job_started",
        job_id=job_id,
        engine=job["engine"],
        mode=job["mode"],
        folder=str(folder)
    )

    t = time.perf_counter()
    edit_data = {}
    try:
        if job.get("operation") in editor.OPS:
            edit_data = editor.prepare(job,folder)
        reference_hash = None
        input_hash = None
        if job.get("operation") == "img2img":
            input_hash = sha256(job["input_image"])
            with Image.open(job["input_image"]) as image:
                image.convert("RGB").save(folder / "input.png", format="PNG")

        if job["mode"] != "original":
            original_reference = Path(job["reference"])

            reference_hash = sha256(original_reference)

            with Image.open(original_reference) as image:
                image.convert("RGB").save(
                    folder / "reference.png",
                    format="PNG"
                )

        if job["engine"] == "bonsai":
            generation = bonsai_generate(
                job, folder, release
            )
        else:
            generation = indrema_generate(job, folder)

        verify_image(folder / "raw.png", job)

        face_seconds = 0

        if job["mode"] in ("fast", "hybrid"):
            face_seconds = face_process(folder, release)
        else:
            shutil.copyfile(
                folder / "raw.png",
                folder / "final.png"
            )

        emit("phase", phase="saving", status="running")
        verify_image(folder / "final.png", job)

        if reference_hash:
            if sha256(job["reference"]) != reference_hash:
                raise RuntimeError("Reference changed")

        result = {
            "status": "completed",
            "job_id": job_id,
            "engine": job["engine"],
            "mode": job["mode"],
            "width": job["width"],
            "height": job["height"],
            "seed": job["seed"],
            "generation_seconds": generation,
            "face_worker_seconds": face_seconds,
            "wall_seconds": round(
                time.perf_counter() - t, 2
            ),
            "raw_image": str(folder / "raw.png"),
            "final_image": str(folder / "final.png"),
            "sha256": sha256(folder / "final.png")
        }

        if input_hash is not None:
            if sha256(job["input_image"]) != input_hash:
                raise RuntimeError("Input image changed")
            result.update(operation="img2img", denoising_strength=job["denoising_strength"],
                          input_image=str(folder / "input.png"), input_sha256=input_hash,
                          batch_id=job.get("batch_id"))
        if edit_data:
            if sha256(job["input_image"]) != edit_data["input_sha256"]:
                raise RuntimeError("Original input changed")
            if "mask_reference" in edit_data and sha256(job["mask_path"])!=edit_data["mask_sha256"]:
                raise RuntimeError("Original mask changed")
            result.update({k:v for k,v in job.items() if k not in ("input_image","mask_path")})
            result.update(edit_data,raw_sha256=sha256(folder / "raw.png"))
        save_json(folder / "result.json", result)

        emit("job_completed", **result)

    except BaseException as e:

        save_json(folder / "result.json", {
            **edit_data,
            **({k:job[k] for k in ("engine","operation","method","mode","width","height","seed")} if job.get("operation") in editor.OPS else {}),
            "status": "failed",
            "job_id": job_id,
            "error": str(e)
        })

        raise


def main():

    if len(sys.argv) == 2 and sys.argv[1] == "capabilities":
        editor.advertise(CAPABILITIES)
        enhancement.advertise(CAPABILITIES)
        emit("capabilities", **CAPABILITIES)
        return

    if sys.argv[1:]==["smart_mask"]:
        import smart_mask_worker
        return smart_mask_worker.main()
    if len(sys.argv)==3 and sys.argv[1]=="validate":
        validate_job(read_json(sys.argv[2]))
        emit("validated")
        return
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        raise ValueError(
            "Usage: painter_api.py capabilities | run job.json"
        )

    job = validate_job(read_json(sys.argv[2]))

    lock_path = PAINTER / "painter-api-v01" / "painter.lock"

    with lock_path.open("a+b") as lock:

        if lock_path.stat().st_size == 0:
            lock.write(b"0")
            lock.flush()

        lock.seek(0)

        try:
            msvcrt.locking(
                lock.fileno(), msvcrt.LK_NBLCK, 1
            )
        except OSError as e:
            raise RuntimeError(
                "Another Painter API job is running"
            ) from e

        try:
            if job.get("operation") == enhancement.OP and Path(sys.argv[2]).with_name("stop.local").exists():
                raise RuntimeError("Local stop before enhancement")
            if job.get("operation") in editor.OPS and Path(sys.argv[2]).with_name("stop.local").exists():
                raise RuntimeError("Local stop before editing")
            if job.get("operation") == "img2img" and job.get("all_presets"):
                batch_id = uuid.uuid4().hex
                emit("batch_started", batch_id=batch_id, count=3, seed=job["seed"])
                for index, strength in enumerate((0.25, 0.5, 0.75), 1):
                    if Path(sys.argv[2]).with_name("stop.local").exists():
                        raise RuntimeError("Local stop before next preset")
                    emit("batch_item", batch_id=batch_id, index=index, count=3, strength=strength)
                    execute(dict(job, all_presets=False, batch_id=batch_id, denoising_strength=strength))
                emit("batch_completed", batch_id=batch_id, count=3)
            else:
                execute(job)
        finally:
            lock.seek(0)
            msvcrt.locking(
                lock.fileno(), msvcrt.LK_UNLCK, 1
            )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        emit("job_error", error="Interrupted")
        sys.exit(130)
    except Exception as e:
        emit(
            "job_error",
            error=str(e),
            error_type=type(e).__name__
        )
        sys.exit(1)


