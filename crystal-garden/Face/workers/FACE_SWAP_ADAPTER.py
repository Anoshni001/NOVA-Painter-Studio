import os
import sys
import json
import math
import time
import socket
import hashlib
import argparse
from pathlib import Path

def deny_network(*args, **kwargs):
    raise RuntimeError("Network disabled")

socket.socket.connect = deny_network
socket.socket.connect_ex = deny_network
socket.create_connection = deny_network

import cv2
import numpy as np
import onnxruntime as ort
import insightface
from insightface.app.common import Face
from PIL import Image, ImageOps

PROVIDERS = ["CPUExecutionProvider"]
MAX_PIXELS = 24000000

class ValidationError(ValueError):
    pass

def sha256(path):
    h = hashlib.sha256()

    with Path(path).open("rb") as stream:
        for block in iter(
            lambda: stream.read(1024 * 1024), b""
        ):
            h.update(block)

    return h.hexdigest()

def require(condition, message):
    if not condition:
        raise ValidationError(message)

def read_image(path):
    path = Path(path)

    require(path.is_absolute(), "Absolute path required")
    require(path.is_file(), "Image not found")

    with Image.open(path) as image:

        require(
            image.format in ("PNG", "JPEG", "WEBP"),
            "Unsupported image format"
        )

        require(
            image.width * image.height <= MAX_PIXELS,
            "Image exceeds pixel limit"
        )

        require(
            getattr(image, "n_frames", 1) == 1,
            "Animated images unsupported"
        )

        require(
            "A" not in image.getbands()
            and "transparency" not in image.info,
            "Transparent images unsupported"
        )

        image = ImageOps.exif_transpose(image)
        rgb = np.asarray(image.convert("RGB"))

    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

def validate_strength(value):
    require(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and 0 <= value <= 100,
        "Strength must be between 0 and 100"
    )

def blend(original, swapped, strength):
    validate_strength(strength)

    require(
        original.shape == swapped.shape
        and original.dtype == swapped.dtype,
        "Swap output shape or dtype mismatch"
    )

    if strength == 0:
        return original.copy()

    if strength == 100:
        return swapped.copy()

    weight = strength / 100.0

    return cv2.addWeighted(
        original, 1.0 - weight,
        swapped, weight, 0
    )

def cosine(a, b):
    value = float(np.dot(
        a.normed_embedding,
        b.normed_embedding
    ))

    require(
        math.isfinite(value)
        and -1.00001 <= value <= 1.00001,
        "Invalid identity metric"
    )

    return max(-1.0, min(1.0, value))

def save_png(path, image):
    path = Path(path)

    require(not path.exists(), "Output already exists")

    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    with path.open("xb") as stream:
        Image.fromarray(rgb).save(stream, format="PNG")

    require(
        np.array_equal(read_image(path), image),
        "PNG round-trip mismatch"
    )

class FaceSwapEngine:

    def __init__(self, model_dir, swapper_path):

        start = time.perf_counter()

        options = ort.SessionOptions()
        options.intra_op_num_threads = 6
        options.inter_op_num_threads = 1

        def load(path):

            path = Path(path).resolve()

            require(path.is_file(), f"Missing model: {path}")

            model = insightface.model_zoo.get_model(
                str(path),
                download=False,
                providers=PROVIDERS,
                sess_options=options
            )

            require(model is not None, "Model load failed")

            require(
                model.session.get_providers() == PROVIDERS,
                "Unexpected execution provider"
            )

            return model

        self.detector = load(
            Path(model_dir) / "det_10g.onnx"
        )

        self.recognizer = load(
            Path(model_dir) / "w600k_r50.onnx"
        )

        self.swapper = load(swapper_path)

        self.detector.prepare(
            ctx_id=-1,
            input_size=(640, 640),
            det_thresh=0.5
        )

        self.recognizer.prepare(ctx_id=-1)

        self.swap_calls = 0

        self.load_s = round(
            time.perf_counter() - start, 6
        )

    def one_face(self, image, label):

        boxes, landmarks = self.detector.detect(
            image,
            max_num=0
        )

        require(
            len(boxes) == 1,
            f"{label}: expected one face, found {len(boxes)}"
        )

        require(
            landmarks is not None
            and len(landmarks) == 1,
            f"{label}: missing landmarks"
        )

        face = Face(
            bbox=boxes[0, :4],
            kps=landmarks[0],
            det_score=boxes[0, 4]
        )

        self.recognizer.get(image, face)

        require(
            face.embedding is not None
            and np.isfinite(face.embedding).all()
            and np.linalg.norm(face.embedding) > 0,
            f"{label}: invalid embedding"
        )

        return face

    def swap(self, source, target):

        start = time.perf_counter()

        source_face = self.one_face(source, "Source")
        target_face = self.one_face(target, "Target")

        before = cosine(source_face, target_face)

        inference_start = time.perf_counter()

        self.swap_calls += 1

        swapped = self.swapper.get(
            target.copy(),
            target_face,
            source_face,
            paste_back=True
        )

        swap_s = time.perf_counter() - inference_start

        require(
            isinstance(swapped, np.ndarray)
            and swapped.shape == target.shape
            and swapped.dtype == np.uint8,
            "Invalid swap output"
        )

        result_face = self.one_face(swapped, "Result")

        return swapped, source_face, {
            "source_target_cosine": before,
            "source_result_cosine":
                cosine(source_face, result_face),
            "swap_s": round(swap_s, 6),
            "processing_s": round(
                time.perf_counter() - start, 6
            )
        }

def run_job(engine, source_path, target_path,
            output_dir, strengths):

    source_path = Path(source_path).resolve()
    target_path = Path(target_path).resolve()
    output_dir = Path(output_dir).resolve()

    for value in strengths:
        validate_strength(value)

    require(
        len(strengths) > 0
        and len(set(strengths)) == len(strengths),
        "Invalid strength list"
    )

    require(
        not output_dir.exists(),
        "Output directory already exists"
    )

    original_hashes = {
        str(source_path): sha256(source_path),
        str(target_path): sha256(target_path)
    }

    source = read_image(source_path)
    target = read_image(target_path)

    start_calls = engine.swap_calls

    if any(value > 0 for value in strengths):
        swapped, source_face, stats = engine.swap(
            source, target
        )
    else:
        swapped = target.copy()
        source_face = engine.one_face(source, "Source")
        target_face = engine.one_face(target, "Target")

        stats = {
            "source_target_cosine":
                cosine(source_face, target_face),
            "swap_s": 0
        }

    output_dir.mkdir(parents=True, exist_ok=False)

    results = []

    for index, strength in enumerate(strengths):

        image = blend(target, swapped, strength)

        result_face = engine.one_face(
            image, "Blended result"
        )

        path = output_dir / f"result_{index:02d}.png"

        save_png(path, image)

        results.append({
            "strength": strength,
            "output": str(path),
            "sha256": sha256(path),
            "resolution": [
                image.shape[1], image.shape[0]
            ],
            "identity_cosine":
                cosine(source_face, result_face),
            "changed_pixels_pct": round(
                float(np.any(
                    image != target, axis=2
                ).mean()) * 100, 6
            )
        })

    require(
        all(
            sha256(path) == digest
            for path, digest in original_hashes.items()
        ),
        "Original image modified"
    )

    report = {
        "status": "PASS",
        "operation": "face_swap",
        "model": "inswapper_128",
        "device": "cpu",
        "providers": PROVIDERS,
        "source": str(source_path),
        "target": str(target_path),
        "model_load_s": engine.load_s,
        "swap_calls": engine.swap_calls - start_calls,
        "original_hashes": original_hashes,
        "results": results,
        **stats
    }

    (output_dir / "RESULT.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    return report

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--swapper", required=True)
    parser.add_argument(
        "--strength",
        type=float,
        default=100
    )

    args = parser.parse_args()

    validate_strength(args.strength)

    engine = FaceSwapEngine(
        args.model_dir,
        args.swapper
    )

    result = run_job(
        engine,
        args.source,
        args.target,
        args.output,
        [args.strength]
    )

    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
