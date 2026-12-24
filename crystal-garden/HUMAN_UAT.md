# Crystal Garden owner review

## TC03 owner acceptance - 2026-12-22

Owner: Ard.

| Human acceptance item | Result |
|---|---|
| Application startup | PASS |
| Eleven workspaces | PASS |
| Workspace header consistency | PASS |
| Light and dark themes | PASS |
| Model Studio without UI freezing | PASS |
| Navigation during generation | PASS |
| Gallery and universal viewer | PASS |
| Native Open Image and Cancel | PASS |
| Output and favorite persistence | PASS |
| Clean shutdown | PASS |

Owner Human UAT: 10/10 PASS.

Native dialog Cancel is no longer an outstanding owner UAT item.

The checklist below is retained as a historical review template.
Its unchecked boxes do not represent the current TC03 result.

This record does not authorize public distribution or official freeze.

## Historical reference

## Before starting

Use a disposable copy and non-sensitive test images. Close other Studio sessions.
Keep production data and private paths out of issue reports.

## Review checklist

- [ ] Launch the configured candidate directly. Verify an empty Gallery on first use.
- [ ] Switch themes, restart and verify persistence. Inspect all workspaces at normal and compact sizes.
- [ ] Check keyboard focus, scrolling and readable labels at the display scaling you normally use.
- [ ] Inspect five Model Studio categories. Save, clear and reload a LoRA preset without starting inference.
- [ ] Run Quick scaling on an authorized sample. Compare images in the viewer and inspect recorded metadata.
- [ ] Test Favorite, clipboard, Save As and export in a disposable folder. Check favorites after restart and relocation separately.
- [ ] During an authorized GPU generation, observe progress and timer updates. Record any stalls separately from intentionally locked navigation.
- [ ] Exit and confirm workers release resources. Keep logs private.

## Record the result

For each item record PASS, FAIL, BLOCKED or NOT TESTED with the build commit,
theme, window size, display scaling, expected result and observed behavior.
Report the smallest reproducible sequence. Redact personal images and paths.
Owner approval was pending when this template was written. A completed checklist does not publish a release.
