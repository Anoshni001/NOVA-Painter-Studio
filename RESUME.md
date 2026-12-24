# Project Resumption Guide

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
No distribution of the combined application, binaries, models
or runtimes is authorized. Original NOVA source is public under
Apache-2.0, with the exceptions listed in NOTICE.

## Continue from here

1. Read [current status](PROJECT-STATE.md), [setup](DEPENDENCIES.md) and the HF01 entry in [changes](CHANGELOG.md).
2. Work on a separate branch. main and development/crystal-garden held the same source on 2026-12-24.
3. Run `python -B tester/check_crystal_snapshot.py` and `python -B tester/test_fresh_clone.py` at the repository root.
4. Build in crystal-garden/Studio with `cargo build --release --locked --offline`.
5. Record test results separately. Merge, freeze and release need owner approval.

## Historical documentation

The following records describe earlier checkpoints.
Their pending items are not the current release status.

## Continue from UX-V01F

1. Check out development/crystal-garden and confirm a clean working tree.
2. Read [current status](PROJECT-STATE.md), [setup](DEPENDENCIES.md) and [validation](crystal-garden/VALIDATION.md).
3. For a changed snapshot, run `python -B tester/check_crystal_snapshot.py` at the repository root.
4. For desktop changes, build in crystal-garden/Studio with `cargo build --release --locked --offline`.
5. Record [owner UAT](crystal-garden/HUMAN_UAT.md) separately. Reuse valid evidence and retest affected paths only.

Keep main, personal work and the P17 baseline intact. No merge, freeze or release is authorized by this checklist.

## V0.2 · UX-V01F development snapshot

P18 Enhancement, P19 Face Studio and P20 Model Studio are integrated with
the shared viewer and Crystal Garden UI. See [scope and next steps](crystal-garden/VALIDATION.md).
Superseded: owner UAT passed 10/10 on 2026-12-22. Keep production and frozen baselines unchanged.

## Historical P17 record

## Start here

Read these files before making changes:

1. README.md
2. PROJECT-STATE.md
3. ROADMAP.md
4. AGENTS.md
5. DEPENDENCIES.md
6. MODEL_MANIFEST.json
7. THIRD_PARTY_NOTICES.md

## P17 baseline

NOVA Painter Studio version 0.2, checkpoint P17.

The accepted P17 application is frozen locally.

P18 to P20 have since been integrated in crystal-garden.

## Existing validation

Accepted evidence includes 60 GUI assertions,
10 actual graceful Stop assertions, backend
regression resolution, and cleanup validation.

Do not repeat expensive inference merely to reproduce
already valid evidence.

Repeat tests when relevant source, runtime, model,
or configuration changes justify new verification.

## Local environment

This repository is a source archive, not the full
original development workspace.

External runtimes, model weights, historical fixtures,
and private development records must be located and
verified separately.

Machine-specific assumptions remain in the current
development source.

## Resuming work

- Ask for the current authorized checkpoint.
- Audit available runtimes and existing assets.
- Reuse compatible local resources.
- Preserve accepted baselines.
- Do not assume that a paused task must be completed.

The project has no mandatory completion deadline.