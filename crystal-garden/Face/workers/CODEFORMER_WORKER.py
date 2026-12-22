import os
import sys
import json
import time
import socket
import inspect
import traceback
from pathlib import Path

started = time.perf_counter()

models = Path(os.environ["NOVA_P19_MODELS"])
out = Path(os.environ["NOVA_P19_OUT"])
fixture = Path(os.environ["NOVA_P19_FIXTURE"])

report = {
    "status": "FAIL",
    "tests": [],
    "timings": {},
    "restricted_loading": True
}

stage = "STARTUP"

def deny_network(*args, **kwargs):
    raise RuntimeError("Network disabled in recovery worker")

socket.socket.connect = deny_network
socket.socket.connect_ex = deny_network
socket.create_connection = deny_network

def passed(name, detail=None):
    item = {"test": name, "status": "PASS"}

    if detail is not None:
        item["detail"] = detail

    report["tests"].append(item)
    print(json.dumps(item, default=str), flush=True)

try:
    import torch
    import numpy as np
    import cv2
    from spandrel import ModelLoader
    from facexlib.utils.face_restoration_helper import FaceRestoreHelper

    torch.set_num_threads(6)

    report["timings"]["startup_s"] = round(
        time.perf_counter() - started, 3
    )

    device = torch.device(os.environ["NOVA_P19_DEVICE"])

    torch.manual_seed(42)
    np.random.seed(42)

    if device.type == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable")

        torch.cuda.manual_seed_all(42)
        torch.cuda.reset_peak_memory_stats(device)

        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True

    report["device"] = str(device)
    report["precision"] = "fp32"
    report["seed"] = 42
    report["randomize_noise"] = "NOT_APPLICABLE"

    def sync():
        if device.type == "cuda":
            torch.cuda.synchronize(device)

    # R1-A: Direct restricted checkpoint loading.
    stage = "R1-A"
    t = time.perf_counter()

    original_load = torch.load

    checkpoint = original_load(
        models / "codeformer.pth",
        map_location="cpu",
        weights_only=True
    )

    if not isinstance(checkpoint, dict):
        raise RuntimeError("Expected checkpoint dictionary")

    print("CHECKPOINT ROOT KEYS:",
          list(checkpoint.keys())[:20], flush=True)

    state = checkpoint
    selected = "root"

    for key in ("params_ema", "params", "state_dict"):
        candidate = checkpoint.get(key)

        if isinstance(candidate, dict):
            state = candidate
            selected = key
            break

    if not state:
        raise RuntimeError("Empty state dictionary")

    if not all(
        isinstance(k, str) and isinstance(v, torch.Tensor)
        for k, v in state.items()
    ):
        raise RuntimeError(
            "State dictionary contains non-tensor entries"
        )

    report["timings"]["restricted_load_s"] = round(
        time.perf_counter() - t, 3
    )

    passed(stage, {
        "selected_state": selected,
        "tensor_count": len(state),
        "weights_only": True
    })

    # R1-B: Construct from state dictionary.
    stage = "R1-B"
    t = time.perf_counter()

    loader = ModelLoader(device=device)

    method = getattr(loader, "load_from_state_dict", None)

    if not callable(method):
        raise RuntimeError(
            "Spandrel load_from_state_dict unavailable"
        )

    print("LOADER SIGNATURE:",
          inspect.signature(method), flush=True)

    descriptor = method(state)

    architecture = str(descriptor.architecture)

    if "codeformer" not in architecture.lower():
        raise RuntimeError(
            f"Unexpected architecture: {architecture}"
        )

    model = descriptor.model.eval().float().to(device)

    # Match the locally audited A1111 GFPGAN contract.
    fidelity = float(os.environ["NOVA_P19_FIDELITY"])

    if not 0.0 <= fidelity <= 1.0:
        raise RuntimeError("Invalid CodeFormer fidelity")

    report["fidelity"] = fidelity
    report["adain"] = True

    report["architecture"] = architecture
    report["supports_half"] = bool(
        getattr(descriptor, "supports_half", False)
    )

    report["forward_signature"] = str(
        inspect.signature(model.forward)
    )

    del checkpoint, state

    sync()
    report["timings"]["construction_s"] = round(
        time.perf_counter() - t, 3
    )

    passed(stage, {
        "architecture": architecture,
        "supports_half": report["supports_half"],
        "fidelity": fidelity,
        "forward": report["forward_signature"]
    })

    # R1-C: Restrict supporting model loads.
    stage = "R1-C"
    t = time.perf_counter()

    allowed = {
        (models / "detection_Resnet50_Final.pth").resolve(),
        (models / "parsing_parsenet.pth").resolve()
    }

    loaded = []

    def restricted_load(path, *args, **kwargs):
        if not isinstance(path, (str, os.PathLike)):
            raise RuntimeError(
                "Unexpected checkpoint input type"
            )

        resolved = Path(path).resolve()

        if resolved not in allowed:
            raise RuntimeError(
                f"Unexpected checkpoint path: {resolved}"
            )

        if kwargs.get("pickle_module") is not None:
            raise RuntimeError(
                "Explicit pickle_module rejected"
            )

        kwargs["weights_only"] = True

        result = original_load(path, *args, **kwargs)

        loaded.append(str(resolved))

        return result

    torch.load = restricted_load

    helper = FaceRestoreHelper(
        upscale_factor=1,
        face_size=512,
        crop_ratio=(1, 1),
        det_model="retinaface_resnet50",
        use_parse=True,
        device=device,
        model_rootpath=str(models)
    )

    actual = {Path(p).resolve() for p in loaded}

    if actual != allowed:
        raise RuntimeError(
            f"Supporting checkpoint coverage mismatch: {loaded}"
        )

    sync()
    report["timings"]["helper_load_s"] = round(
        time.perf_counter() - t, 3
    )

    passed(stage, {
        "loaded_checkpoints": loaded,
        "weights_only": True
    })

    # R1-E: Actual CPU restoration.
    stage = "R1-E"

    image = cv2.imread(str(fixture), cv2.IMREAD_COLOR)

    if image is None:
        raise RuntimeError("Unreadable fixture")

    helper.clean_all()
    helper.read_image(image)

    t = time.perf_counter()

    count = helper.get_face_landmarks_5(
        only_center_face=False,
        resize=640,
        eye_dist_threshold=5
    )

    helper.align_warp_face()

    sync()
    report["timings"]["detect_align_s"] = round(
        time.perf_counter() - t, 3
    )

    if count < 1 or not helper.cropped_faces:
        raise RuntimeError("No usable face detected")

    report["faces_detected"] = int(count)
    report["faces_aligned"] = len(helper.cropped_faces)

    t = time.perf_counter()

    with torch.inference_mode():
        for crop in helper.cropped_faces:
            rgb = cv2.cvtColor(
                crop, cv2.COLOR_BGR2RGB
            )

            tensor = torch.from_numpy(
                np.ascontiguousarray(rgb)
            ).permute(2, 0, 1).unsqueeze(0)

            tensor = tensor.to(device=device, dtype=torch.float32) / 127.5 - 1.0

            # Exact forward contract observed in A1111.
            result = model(tensor, weight=fidelity, adain=True)

            if isinstance(result, (tuple, list)):
                result = result[0]

            if not isinstance(result, torch.Tensor):
                raise RuntimeError("Unexpected output type")

            if tuple(result.shape) != (1, 3, 512, 512):
                raise RuntimeError(
                    f"Unexpected output shape: {result.shape}"
                )

            if not torch.isfinite(result).all().item():
                raise RuntimeError("Non-finite model output")

            restored = (
                result[0].float()
                .clamp(-1, 1)
                .add(1)
                .mul(127.5)
                .round()
                .byte()
                .permute(1, 2, 0)
                .cpu()
                .numpy()
            )

            restored = cv2.cvtColor(
                restored, cv2.COLOR_RGB2BGR
            )

            helper.add_restored_face(restored)

    sync()
    report["timings"]["restore_s"] = round(
        time.perf_counter() - t, 3
    )

    if len(helper.restored_faces) != len(helper.cropped_faces):
        raise RuntimeError("Restored face count mismatch")

    t = time.perf_counter()

    with torch.inference_mode():
        helper.get_inverse_affine(None)
        final = helper.paste_faces_to_input_image()

    sync()
    report["timings"]["merge_s"] = round(
        time.perf_counter() - t, 3
    )

    if final is None or final.shape != image.shape:
        raise RuntimeError("Output resolution mismatch")

    if final.dtype != np.uint8:
        raise RuntimeError("Unexpected output dtype")

    delta = np.abs(
        final.astype(np.int16) - image.astype(np.int16)
    )

    changed = float(
        np.mean(np.any(delta > 0, axis=2)) * 100
    )

    if changed <= 0:
        raise RuntimeError("Restoration output unchanged")

    destination = out / "GF01_RECOVERY.png"

    if not cv2.imwrite(str(destination), final):
        raise RuntimeError("Output write failed")

    reopened = cv2.imread(str(destination))

    if reopened is None or not np.array_equal(reopened, final):
        raise RuntimeError("PNG round-trip mismatch")

    report["output"] = str(destination)
    report["faces_restored"] = len(helper.restored_faces)
    report["changed_pixels_pct"] = round(changed, 6)
    report["mean_absolute_difference"] = round(
        float(delta.mean()), 6
    )

    report["timings"]["processing_s"] = round(
        sum(report["timings"][key] for key in (
            "detect_align_s", "restore_s", "merge_s"
        )), 3
    )

    passed(stage, {
        "faces_restored": report["faces_restored"],
        "resolution": [final.shape[1], final.shape[0]],
        "changed_pixels_pct": changed,
        "output": str(destination)
    })

    helper.clean_all()

    report["status"] = "PASS"

except Exception as exc:
    report["failed_stage"] = stage
    report["error"] = repr(exc)
    report["traceback"] = traceback.format_exc()

    report["tests"].append({
        "test": stage,
        "status": "FAIL",
        "error": repr(exc)
    })

finally:
    try:
        import ctypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)

        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p

        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(kernel.GetCurrentProcess()),
            ctypes.byref(counters),
            counters.cb
        )

        if not ok:
            raise RuntimeError("Process memory query failed")

        report["peak_ram_mib"] = round(
            counters.PeakWorkingSetSize / 1048576, 3
        )

        if os.environ["NOVA_P19_DEVICE"] == "cuda":
            report["peak_allocated_mib"] = round(
                torch.cuda.max_memory_allocated() / 1048576, 3
            )

            report["peak_reserved_mib"] = round(
                torch.cuda.max_memory_reserved() / 1048576, 3
            )
        else:
            report["peak_allocated_mib"] = 0
            report["peak_reserved_mib"] = 0

    except Exception as exc:
        report["resource_error"] = repr(exc)

    report["total_worker_s"] = round(
        time.perf_counter() - started, 3
    )

    (out / "RESTORATION.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(report, indent=2), flush=True)

sys.exit(0 if report["status"] == "PASS" else 1)
