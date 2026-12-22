# Development Dependencies

## TC03 accepted runtime configuration

The accepted application uses external, isolated environments.

- NOVA_CPU: face processing Python environment.
- NOVA_BONSAI: Bonsai inference environment.
- NOVA_INDREMA: Indrema inference environment.
- NOVA_MODELS: external model storage.
- NOVA_BUFFALO: external face recognition models.
- NOVA_UPSCALE_PYTHON: compatible enhancement environment.

Bonsai compiler recovery was verified using the existing
Microsoft MSVC toolchain and a pinned local compiler cache.

Studio/cache_pins.json records expected cache fingerprints.
Studio/bonsai_cache.py handles cache preparation.
The compiled cache itself is not included in Git.

TC03 same-PC packaging and source recovery passed.
Fresh-machine installation and cross-PC portability
remain unverified.

Do not disable Windows security protections or automatically
replace accepted dependencies.

## Historical reference

## Crystal Garden development setup

- Windows host with WebView2, Rust and the packages pinned by [Cargo.lock](crystal-garden/Studio/Cargo.lock).
- Python 3.11+ and Node.js for the static snapshot check. Inference uses separately provisioned Python environments.
- Configure [face worker paths](crystal-garden/Face/LOCAL_PATHS.example.json) and [registry roots](crystal-garden/Registry/REGISTRY_CONFIG.example.json) as described in [setup](crystal-garden/VALIDATION.md).
- Consult the [face runtime inventory](crystal-garden/Face/RUNTIME_MANIFEST.json) and [registry reference](crystal-garden/Registry/REFERENCE.json). Verify licenses before obtaining any model.

An offline host build assumes a populated Cargo cache. The application also needs external model storage and compatible worker environments.

This document records selected dependencies from the
accepted development environment.

It is not a complete installation lockfile.

## Desktop host

| Dependency | Version |
| --- | --- |
| Tao | 0.37.2 |
| Wry | 0.57.1 |
| serde_json | 1.0.154 |
| Rust edition | 2021 |
| WebView2 | System runtime |

The Rust dependency lockfile is retained as Cargo.lock.

## Painter GPU environment

| Dependency | Version |
| --- | --- |
| PyTorch | 2.10.0+cu130 |
| Triton-Windows | 3.6.0.post26 |
| diffusers | 0.38.0 |
| transformers | 5.9.0 |
| accelerate | 1.13.0 |
| GemLite | 0.5.1.post1 |
| HQQ | 0.2.8.post1 |
| safetensors | 0.9.0rc1 |
| huggingface_hub | 1.33.0 |
| NumPy | 2.4.6 |
| Pillow | 13.0.0 |

## Face CPU environment

| Dependency | Version |
| --- | --- |
| InsightFace | 2.1 |
| ONNX | 1.23.2 |
| ONNX Runtime | 1.31.1 |
| OpenCV-Python | 5.1.0.95 |
| NumPy | 2.4.6 |
| Pillow | 13.0.0 |
| scikit-image | 0.26.0 |

## Indrema inference environment

| Dependency | Version |
| --- | --- |
| PyTorch | 2.1.2+cu121 |
| torchvision | 0.16.2+cu121 |
| xformers | 0.0.23.post1 |
| transformers | 4.30.2 |
| accelerate | 0.21.0 |
| ONNX Runtime | 1.20.1 |
| ONNX | 1.17.0 |
| InsightFace | 2.1 |
| MediaPipe | 0.10.14 |
| open-clip-torch | 2.20.0 |
| NumPy | 1.26.2 |
| Pillow | 9.5.0 |
| safetensors | 0.4.2 |
| OpenCV packages | 4.10.0.84 |

## Testing tools

- Windows PowerShell.
- PowerShell 7 for the current P17 regression runners.
- Python.
- Node.js.
- WebView2 DevTools Protocol.
- NVIDIA system monitoring tools.

## Environment isolation

Inference and processing environments are intentionally
separate.

Do not automatically upgrade, merge, or replace them.

Existing compatible runtimes should be audited before
downloading or installing replacement dependencies.

Complete dependency reconstruction and portability
validation remain planned work.