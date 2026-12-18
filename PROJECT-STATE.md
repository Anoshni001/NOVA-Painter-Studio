# Current Project State

## Accepted baseline

- Application version: 0.2
- Checkpoint: P17
- Baseline date: 2026-12-18
- State: Frozen development baseline

## Completed development

- P11: Engine foundation.
- P12: Universal engine adapter.
- P13: Initial desktop workspace.
- P14: Emerald Canvas.
- P15: Emerald Gallery.
- P16: Emerald Transformation.
- P16-HF01: Activity indicators and image comparison.
- P17: Emerald Mask Studio and editing workflows.

## Acceptance evidence

Historical accepted results:

| Verification | Result |
| --- | --- |
| P11 foundation manifest | 881 entries verified |
| P17-E evidence manifest | 288/288 |
| P17-F component assertions | 27/27 |
| P17-F regression assertions | 33/33 |
| P17-F actual graceful Stop assertions | 10/10 |
| P17 stable snapshot | 201/201 |

Some GUI assertions used simulated events or historical
fixtures rather than new inference.

Graceful Stop was tested during actual Emerald Fast
sampling. The active job completed before cleanup.

Historical failures and their resolutions are preserved
in the local development evidence archive.

These results describe the accepted development system,
not a fresh-machine installation test.

## Remaining limitations

- Runtime reconstruction is not fully automated.
- Some integration paths are machine-specific.
- Native interactive dialogs retain manual test cases.
- Experimental expansion geometry is not fully
  validated through live inference.
- Legacy generation combinations were not all rerun
  during final P17 acceptance.
- Model provenance and distribution terms require
  further review.
- A clean portable end-user release is not yet available.

## Repository preparation

Only selected source, build files, documentation,
testing tools, and upstream notices are staged.

Private gallery images, model weights, logs, and local
development environments are excluded.

Publication and release decisions remain separate
from technical acceptance.