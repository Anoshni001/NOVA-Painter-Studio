# Credits and Acknowledgments

## TC03 final acknowledgments

Additional acknowledgments for the accepted integration:

- facexlib: Xintao Wang and contributors.
  https://github.com/xinntao/facexlib
- ReActor: Gourieff and contributors, external local runtime.
  https://github.com/Gourieff/ReActor
- FaceID: h94, Tencent AI Lab and contributors.
- OpenAI CLIP and OpenCLIP contributors.
- NVIDIA CUDA and Microsoft MSVC toolchain contributors.
- Real-ESRGAN: https://github.com/xinntao/Real-ESRGAN
- GFPGAN: https://github.com/TencentARC/GFPGAN
- CodeFormer: https://github.com/sczhou/CodeFormer
- Spandrel: https://github.com/chaiNNer-org/spandrel

Original checkpoint and adapter authors retain their rights.
Unverified authorship and provenance remain open review items.

All earlier acknowledgments and upstream notices are retained.

## Historical reference

NOVA Painter Studio is an independent integration project.

Its development benefits from the work of numerous
open-source developers, researchers, and maintainers.

## Image generation

### Prism ML

Bonsai Image Demo and Bonsai Image model technology.

https://github.com/PrismML-Eng/Bonsai-Image-Demo

https://huggingface.co/prism-ml/bonsai-image-ternary-4B-gemlite-2bit

Created using Bonsai Image by Prism ML.

### Black Forest Labs

FLUX.2 [klein] 4B, the upstream model foundation
identified in the Bonsai Image notice.

https://huggingface.co/black-forest-labs/FLUX.2-klein-4B

### AUTOMATIC1111 and contributors

Stable Diffusion WebUI, used through the local
Indrema-based inference environment.

https://github.com/AUTOMATIC1111/stable-diffusion-webui

The original Indrema distribution and its maintainers
are also acknowledged. Exact distribution provenance
remains to be documented.

## Image conditioning and facial processing

### ControlNet WebUI contributors

https://github.com/Mikubill/sd-webui-controlnet

### Tencent AI Lab and IP-Adapter contributors

https://github.com/tencent-ailab/IP-Adapter

### InsightFace contributors

https://github.com/deepinsight/insightface

## Image segmentation

### MobileSAM authors and contributors

https://github.com/ChaoningZhang/MobileSAM

### Acly

MobileSAM ONNX model export.

https://huggingface.co/Acly/MobileSAM

## Runtime and application infrastructure

- Python and the Python Software Foundation.
- PyTorch developers and contributors.
- Hugging Face and its open-source contributors.
- GemLite developers.
- HQQ developers.
- Triton and Triton-Windows contributors.
- ONNX and ONNX Runtime contributors.
- NumPy, Pillow, and OpenCV contributors.
- Rust developers and contributors.
- Tao and Wry contributors.
- Microsoft WebView2.
- SQLite developers.

Additional Rust dependency attributions are preserved
in painter-studio-v02/notices/.

## Research and experimentation

The development process also benefited from experiments
with WanGP and existing local AI environments.

These acknowledgments do not imply that every experimental
project is a direct runtime dependency.

## Project direction and AI-assisted collaboration

Project direction, requirements, design decisions,
integration priorities, experimentation, and acceptance:
Ard / NOVA.

AI-assisted development and technical collaboration:

- NOVA (ChatGPT, OpenAI): contributed to the project from the
  initial P17 development baseline, including planning, technical
  design, implementation collaboration, documentation, and review.
- Claude (Anthropic): contributed implementation and repository
  commits, including the later P22 Final work.
- Codex (OpenAI): contributed implementation, code changes,
  and technical verification during subsequent development.

### GitHub contribution attribution note

The initial P17 commit records the author as "Ard / NOVA",
using the email associated with the Anoshni001 GitHub account.
GitHub therefore associates those commits with Anoshni001 in its
Contributors graph rather than displaying NOVA as a separate account.

Claude's commits use an identity linked to the GitHub account
@claude, which is why Claude appears separately in the graph.

Subsequent ChatGPT-assisted changes can use OpenAI's GitHub
connector co-author identity, which GitHub recognizes under the
Codex bot account. This records the ChatGPT/GitHub connector
collaboration without rewriting or altering the historical P17
commit attribution.

This is an explanation of the repository's existing commit metadata,
not a claim that NOVA has a separate personal GitHub account. The
historical commit record is preserved as-is.

No upstream endorsement or affiliation is implied.

## Crystal Garden additions

Integration by Ard, NOVA, Codex and Skydive. Crystal landscape vectors and
navigation icons were created for this UI from Ard's design direction.
See [Studio notices](crystal-garden/Studio/notices/), [Prism credits](crystal-garden/components/ATTRIBUTIONS.md),
[Prism license](crystal-garden/components/LICENSE), [face backend credits](crystal-garden/Face/SOURCES_AND_LICENSES.md)
and [registry references](crystal-garden/Registry/REFERENCE.json).
Real-ESRGAN by Xintao Wang and contributors. Spandrel by the chaiNNer team.
GFPGAN by Tencent ARC, CodeFormer by Shangchen Zhou and contributors,
InsightFace by the InsightFace team and IP-Adapter by Tencent AI Lab.
Model permissions, provenance, portrait consent and redistribution rights
require separate review. No model weights accompany the source.
