# Project Roadmap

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

## Next steps

- Verify hotfix HF01 on Windows, then decide on merging.
- Complete the independent NOVA visual review and the official freeze decision.
- Resolve license and provenance reviews, including Registry/tensor_check.py.
- Continue with the remaining P21 work below.

## Historical documentation

The following records describe earlier checkpoints.
Their pending items are not the current release status.

## Next decision · UX-V01F

Owner review passed on 2026-12-22. See the
[UAT record](crystal-garden/HUMAN_UAT.md). Address reproducible defects
and verify favorites after relocation. Review external dependencies and licensing
before considering a release candidate. No publication date is set.

The roadmap is a voluntary development guide.

It is not a release commitment, delivery schedule,
or commercial obligation.

## Completed

- P11-P13: Local engine and integration foundations.
- P14: Emerald Canvas.
- P15: Emerald Gallery.
- P16: Emerald Transformation and Compare.
- P17: Emerald Mask Studio.

## Integrated in the UX-V01F candidate

### P18 - Emerald Enhancement

- Quick image resizing and upscaling.
- AI-assisted upscaling, subject to runtime validation.
- Enhancement without resizing.
- Optional denoising, sharpening, detail, and color controls.
- Before-and-after comparison.

### P19 - Face Studio

- CPU face swap, FaceID generation and Hybrid.

- Optional facial restoration.
- Identity-preservation evaluation.
- Non-destructive processing.
- Separation from face consistency operations.

### P20 - Model Manager

- Checkpoint inventory.
- LoRA inventory and selection.
- Compatibility validation.
- External model storage.
- Model provenance tracking.

## Crystal Garden review

- UX-V01A through F completed local checks. Owner UAT passed on 2026-12-22.
- Review GPU responsiveness and desktop integration before promotion.

## Remaining release work

### P21 - User Guide and Portable Release

- Integrated usage instructions. Help & Guide and About are in the app.
- Clean end-user interface.
- Portable Windows application packaging.
- External model configuration.
- Dependency recovery instructions.
- Empty initial gallery.
- Third-party attribution and license review.
- Clean-environment acceptance testing.

## Development boundaries

Living Bonsai remains a separate project.

The standalone Painter Studio is not dependent on the
completion of another NOVA application.

New features may be deferred or abandoned whenever
they no longer serve the learning objectives.