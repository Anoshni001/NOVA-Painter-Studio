# Registry sources and licenses

## tensor_check.py

- Upstream: AUTOMATIC1111 Stable Diffusion WebUI, networks.py, by
  AUTOMATIC1111 and contributors.
  https://github.com/AUTOMATIC1111/stable-diffusion-webui
- Upstream license: GNU AGPL version 3, see [AUTOMATIC1111-LICENSE.txt](AUTOMATIC1111-LICENSE.txt).
- Also draws on the NOVA PRE04 script inspect_lora.py.
- Used by: MODEL_REGISTRY.py, which imports it.

The Apache-2.0 license for original NOVA code does not relicense the
upstream portion of this file.

## Status: OPEN

- The exact upstream commit is not recorded.
- How AGPL-3.0 affects MODEL_REGISTRY.py and the combined application
  has not been reviewed. This note records provenance. It does not
  resolve that question.

tensor_check.py is left byte-identical because MODEL_REGISTRY.py includes
its hash in the registry version.
