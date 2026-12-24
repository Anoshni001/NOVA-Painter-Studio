# Current Project State

This file is the reference for current status. Update it first, then the
short summary in README.md. Dated entries elsewhere are history.

Hotfix HF01 (2026-12-24) is maintenance after the freeze. The results
below do not cover it, and it still needs a Windows check. See [CHANGELOG.md](CHANGELOG.md).

## V0.2 Emerald Studio - 2026-12-22

Current checkpoint: TC03.

Status: Technically accepted and owner UAT passed.
Official freeze: complete, confirmed by the owner on 2026-12-24.
Published source checkpoint: tag v0.2-emerald (d2bfada).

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
No distribution of the combined application, binaries, models
or runtimes is authorized. Original NOVA source is public under
Apache-2.0, with the exceptions listed in NOTICE.

## Historical documentation

The following records describe earlier checkpoints.
Their pending items are not the current release status.

## Review checkpoint · 2026-12-21

| Area | Evidence | Remaining work |
| --- | --- | --- |
| UX-V01F | 83 local checks passed, 0 failed, 0 blocked, 0 simulated | 3 untested areas and 1 out of scope |
| Git snapshot | Offline Windows release build and static checks across 232 files | Owner review |
| Recovery | Source archive and local checksums verified | Recheck favorites after relocation |
| Distribution | Existing upstream notices retained | Runtime closure, provenance and rights review |

See [validation scope](crystal-garden/VALIDATION.md). The figures describe
the local candidate. They do not certify a clean installation or GPU capacity.
The December 20 entry below records the repository before the source update.

## V0.2 · UX-V01F development snapshot

P18 Enhancement, P19 Face Studio and P20 Model Studio are integrated with
the shared viewer and Crystal Garden UI. See [scope and next steps](crystal-garden/VALIDATION.md).
Superseded: owner UAT passed 10/10 on 2026-12-22. Keep production and frozen baselines unchanged.

## Historical P17 record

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

## Integration work in progress — 2026-12-20

The accepted P17 baseline remains unchanged. P18–P21 integration is an isolated local candidate, not an accepted release. On that date this repository contained only the P17 source baseline. The integrated source was added on 2026-12-22.

P18, P19 and P20 integration gates passed in the local candidate. P20 included verified real LoRA activations with and without FaceID; some registry checks were simulated.

P21 Help & Guide and About were exercised in GUI tests, including light/dark themes and cleanup. The full documentation and attribution gate remains open.

Final cumulative acceptance is incomplete. Regression evidence includes historical fixtures and simulations, not only fresh inference.

Recovery probes restored fixture files and Gallery previews, but favorites did not follow a changed root. Full recovery and rollback remain unverified; the historical rollback snapshot was absent.

Standalone dependency closure, relocation, licensing/provenance and redistribution permissions remain open. A local candidate EXE exists; a portable RC has not been verified.

As of 2026-12-20, human UAT and freeze had not been performed. Owner UAT passed on 2026-12-22. No production replacement or release was made. Local evidence and working drafts remain in outputs/Unified_20261220_205143; they are not included in this repository.
