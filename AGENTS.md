# Development Agent Instructions

## TC03 maintenance workflow

- Manual first, Codex when necessary.
- Reuse first, build last.
- Automated test first.
- Test changes and automate regression.
- Preserve accepted checkpoints.
- Maintain PROGRESS.md and EXECUTION_STATE.json for active work.
- Resume from verified checkpoints after interruption.
- Never repeat accepted benchmarks without a technical reason.
- Never mark interrupted or unexecuted tests as PASS.
- Require owner authorization for new development and final freeze.

TC03 technical acceptance and owner UAT are complete.
The owner confirmed the V0.2 official freeze on 2026-12-24.
Changes after it are maintenance and need owner authorization.

## Historical reference

## Project objective

Maintain NOVA Painter Studio as a local-first,
experimental desktop application.

Prioritize understandable development, reproducibility,
and preservation of accepted behavior.

## Engineering principles

- Reuse first, build last.
- Automated test first, human acceptance last.
- Test changes and automate regression.
- Preserve upstream source and credit the creators.
- Respect software and model licenses.
- Avoid unnecessary downloads and installations.

## Development workflow

1. Identify the current accepted baseline.
2. Inspect existing source, tools, and evidence.
3. Define a limited implementation scope.
4. Preserve a recoverable snapshot when modifying code.
5. Test the changed behavior.
6. Run relevant regression tests.
7. Record failures honestly.
8. Verify cleanup and integrity.
9. Prepare a concise handoff report.

Do not advance to a separate development checkpoint
without owner authorization.

Testing authorization is not authorization to implement
unrelated features.

## Safety and isolation

- Do not modify frozen snapshots.
- Do not overwrite historical test evidence.
- Do not terminate unrelated processes.
- Do not change system security policies.
- Do not automatically upgrade existing runtimes.
- Do not duplicate model weights unnecessarily.
- Keep generated images and private records local.
- Do not publish without explicit authorization.

## Testing

Distinguish actual inference, simulated events,
historical replay, static inspection, and manual testing.

Do not report unexecuted tests as passed.

Preserve previous failure reports when correcting
test assumptions or implementation defects.

Existing testers may depend on local historical fixtures.

## Licensing

Retain upstream notices and attribution documents.

Do not select a new project license, redistribute
restricted model artifacts, or remove copyright notices
without appropriate review and owner authorization.