## Source code licensing

Original NOVA software contributions are licensed under
the Apache License, Version 2.0, to the extent that the
respective copyright holders may grant those rights.

- [Apache License 2.0](LICENSE)
- [NOTICE](NOTICE)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Credits and acknowledgments](CREDITS.md)

Third-party components retain their respective licenses.

Model weights, external runtimes, compiled caches,
application binaries and personal data are outside
this source-only licensing declaration.

Public source readiness remains subject to final audit.
Combined application redistribution is not authorized
by this declaration.

The accepted V0.2 Emerald Studio technical baseline
remains frozen. This licensing update is administrative.

---

# NOVA Painter Studio

## V0.2 Emerald Studio - 2026-12-22

Current checkpoint: TC03.

Status: Technically accepted and owner UAT passed.
Official freeze and repository promotion remain pending.

- TC01 technical acceptance: 11/11 PASS.
- TC02 technical acceptance: 18/18 PASS.
- TC03 technical acceptance: 18/18 PASS.
- Owner Human UAT: 10/10 PASS, including native Open Image Cancel.
- Eleven application workspaces accepted.
- Same-PC local packaging and source recovery verified.
- Gallery, History and favorite recovery verified.
- Independent final NOVA visual review remains outstanding.

The repository is a source archive, not a standalone installer.
External models, runtimes and verified Bonsai cache assets
must be supplied separately.

Cross-PC portability is not verified.
Third-party redistribution rights remain OPEN.
No public distribution is authorized.

## Historical documentation

The following records describe earlier checkpoints.
Their pending items are not the current release status.

**V0.2 · Crystal Garden · Development preview · Historical entry: owner UAT has since passed (10/10)**

[Changes](CHANGELOG.md) | [Project status](PROJECT-STATE.md) | [UAT checklist](crystal-garden/HUMAN_UAT.md) | [Resume development](RESUME.md)

Use the development/crystal-garden branch for this review. The snapshot
contains source and notices. Model weights, personal galleries and a Windows
installer are outside this repository.

A local-first image generation and editing application for Windows.

NOVA Painter Studio is an independent exploratory software
project combining existing image generation technologies
through a unified desktop interface.

## Crystal Garden development snapshot

The current integration lives in [crystal-garden](crystal-garden/). Start with the
[validation notes](crystal-garden/VALIDATION.md) for scope, limitations and setup.
The P17 tree stays available for comparison. Owner UAT passed on 2026-12-22.

## Project philosophy

Built out of curiosity, shared in the spirit of discovery.

This project is developed as a personal, non-commercial
learning and experimentation activity.

Its roadmap is intentionally flexible. Development may be
paused, resumed, redirected, or discontinued at any time.

## Features

- Local image generation using Bonsai and Indrema engines.
- Sequential low-VRAM model loading.
- Seed selection and reproducible generation settings.
- Persistent SQLite image gallery.
- Original and final image comparison.
- Side-by-side and slider comparison.
- Image-to-image transformation.
- D25, D50, and D75 transformation presets.
- Manual mask editing.
- MobileSAM-assisted Smart Select.
- Inpainting.
- Emerald Fast outpainting.
- Emerald MK2 outpainting.
- Optional face consistency processing.
- Generation activity indicators.
- Graceful local Stop behavior.

- P18 Enhancement with Quick scaling, Real-ESRGAN and image adjustments.
- P19 Face Studio with GFPGAN, CodeFormer, CPU swap, FaceID and Hybrid.
- P20 Model Studio with registry discovery, checkpoint selection and LoRA presets.
- Crystal Garden and Emerald Night themes with a shared image viewer.

## Architecture

The desktop application uses Rust, Tao, Wry, and WebView2.

Python adapters coordinate external inference engines,
image processing, model access, and gallery operations.

Inference engines and model weights remain separate from
the application source.

## Development hardware

Primary development and validation hardware:

- NVIDIA GeForce RTX 3050 Laptop GPU
- 4 GiB dedicated VRAM
- Windows
- CUDA-enabled Python environments

Performance and compatibility may differ on other systems.

## Development status

Version: 0.2
Historical baseline: P17
Current checkpoint: TC03
Status: Technically accepted, owner UAT passed, official freeze pending

This repository is not yet a self-contained portable release.

Existing source contains environment-specific integration
assumptions that must be resolved before general deployment.

## Source layout

- crystal-garden/Studio/ - current Rust desktop, WebView2 UI and Python adapters
- crystal-garden/Face/, Model/ and Registry/ - worker contracts and discovery
- crystal-garden/components/ and freeze/ - upstream components and pinned worker sources

### Historical P17 layout

- painter-studio-v02/src/ - desktop application and interface
- painter-studio-v02/ - Python adapters and build files
- painter-studio-v02/notices/ - upstream license notices
- tester/ - development and regression testing tools

## Build

A previously configured Rust toolchain, Windows development
environment, WebView2 runtime, and compatible dependencies
are required.

From crystal-garden/Studio with the pinned dependencies cached:

    cargo build --release --locked --offline

This command assumes the required Rust dependencies are
already cached locally.

Building the desktop host does not install inference engines,
download models, or configure the Python environments.

A complete clean-machine installation procedure is planned
for the final portable release.

## Model downloads

Model weights are not included in this repository.

See MODEL_MANIFEST.json for known upstream references and
model provenance status.

## Credits

This project acknowledges the original developers and
maintainers of the technologies it integrates.

See CREDITS.md and THIRD_PARTY_NOTICES.md.

## Licensing status

Original NOVA application code is licensed under Apache-2.0.
See [LICENSE](LICENSE) and [NOTICE](NOTICE).

Exception under review: crystal-garden/Registry/tensor_check.py contains
code from AUTOMATIC1111 Stable Diffusion WebUI (AGPL-3.0). See
[Registry sources](crystal-garden/Registry/SOURCES_AND_LICENSES.md).

Upstream software and model terms remain separate and
are not replaced by this project's documentation.

No general redistribution permission for model weights
is implied by this repository.

## Disclaimer

This is an experimental personal software project.

It is not presented as a production service, commercial
product, or officially supported distribution.