import os
import sys
import time
import json
import hashlib
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

start = time.perf_counter()

import cv2
import numpy as np
import onnxruntime as ort
import insightface

from insightface.app import FaceAnalysis

model_dir = Path(sys.argv[1]).resolve()
swapper_path = Path(sys.argv[2]).resolve()
input_dir = Path(sys.argv[3]).resolve()
output_dir = Path(sys.argv[4]).resolve()

providers = ["CPUExecutionProvider"]

print("InsightFace:", insightface.__version__)
print("ONNX Runtime:", ort.__version__)
print("Available providers:", ort.get_available_providers())

assert "CPUExecutionProvider" in ort.get_available_providers()

assert (model_dir / "det_10g.onnx").is_file()
assert (model_dir / "w600k_r50.onnx").is_file()
assert swapper_path.is_file()

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_image(path):
    image = cv2.imread(str(path))

    if image is None:
        raise RuntimeError(f"Cannot read image: {path}")

    return image

def one_face(image, label):

    faces = app.get(image)

    print(label, "detected faces:", len(faces))

    if len(faces) != 1:
        raise RuntimeError(
            f"{label}: exactly one face required"
        )

    face = faces[0]

    print(label, "face bbox:", face.bbox.tolist())
    print(label, "det score:", float(face.det_score))

    return face

def cosine(a, b):
    return float(np.dot(
        a.normed_embedding,
        b.normed_embedding
    ))

originals = [
    input_dir / "H01_Portrait.png",
    input_dir / "H02_FullBody.png",
    input_dir / "H03_HandAnatomy.png"
]

before_hashes = {
    str(p): sha256(p) for p in originals
}

print("\n=== LOAD CPU MODELS ===")

t = time.perf_counter()

options = ort.SessionOptions()
options.intra_op_num_threads = 6
options.inter_op_num_threads = 1

app = FaceAnalysis(
    name=str(model_dir),
    allowed_modules=["detection", "recognition"],
    providers=providers,
    sess_options=options
)

app.prepare(
    ctx_id=-1,
    det_size=(640, 640)
)

assert "recognition" in app.models

for name, model in app.models.items():
    actual = model.session.get_providers()
    print(name, "providers:", actual)
    assert actual == providers

swapper = insightface.model_zoo.get_model(
    str(swapper_path),
    download=False,
    providers=providers,
    sess_options=options
)

assert swapper is not None
assert swapper.session.get_providers() == providers

print("Model load seconds:",
      round(time.perf_counter() - t, 2))

reference = read_image(originals[0])
source_face = one_face(reference, "H01 reference")

assert source_face.embedding is not None

results = []

for target_path in originals[1:]:

    print("\n=== TARGET:", target_path.name, "===")

    t = time.perf_counter()

    target = read_image(target_path)
    target_face = one_face(target, target_path.stem)

    score_before = cosine(source_face, target_face)

    swap_start = time.perf_counter()

    result = swapper.get(
        target.copy(),
        target_face,
        source_face,
        paste_back=True
    )

    swap_seconds = time.perf_counter() - swap_start

    assert result.shape == target.shape
    assert result.dtype == np.uint8
    assert np.any(result != target)

    output_path = output_dir / (
        target_path.stem + "_FaceH01.png"
    )

    assert cv2.imwrite(str(output_path), result)

    saved = read_image(output_path)

    assert saved.shape == target.shape

    result_face = one_face(saved, "Result")

    score_after = cosine(source_face, result_face)

    changed = np.any(saved != target, axis=2)

    report = {
        "target": target_path.name,
        "output": output_path.name,
        "resolution": [
            int(saved.shape[1]),
            int(saved.shape[0])
        ],
        "similarity_before": round(score_before, 5),
        "similarity_after": round(score_after, 5),
        "similarity_delta": round(
            score_after - score_before, 5
        ),
        "changed_pixel_percent": round(
            float(changed.mean() * 100), 3
        ),
        "swap_seconds": round(swap_seconds, 2),
        "total_seconds": round(
            time.perf_counter() - t, 2
        )
    }

    results.append(report)

    print(json.dumps(report, indent=2))

    print("IMAGE OUTPUT PASS")

for path, expected in before_hashes.items():
    assert sha256(Path(path)) == expected

report_path = output_dir / "face_benchmark.json"

report_path.write_text(
    json.dumps(results, indent=2),
    encoding="utf-8"
)

print("\n=== FINAL FACE BENCHMARK ===")

for result in results:
    print(
        result["target"],
        "before:", result["similarity_before"],
        "after:", result["similarity_after"],
        "swap seconds:", result["swap_seconds"]
    )

print("Total wall seconds:",
      round(time.perf_counter() - start, 2))

print("ORIGINAL IMAGES UNCHANGED")
print("CPU PROVIDERS VERIFIED")
print("IMAGES GENERATED:", len(results))
print("FACE CONSISTENCY EXECUTION PASS")
print("VISUAL REVIEW REQUIRED")
