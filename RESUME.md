# Project Resumption Guide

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
Pending owner UAT. Keep production and frozen baselines unchanged.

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

## Current baseline

NOVA Painter Studio version 0.2, checkpoint P17.

The accepted P17 application is frozen locally.

The next planned functional checkpoint is P18,
Emerald Enhancement.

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