# Project Resumption Guide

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