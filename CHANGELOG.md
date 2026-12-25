# Changelog

## Restore accepted application code - 2026-12-25

- Restore the application code to the accepted V0.2 build by reverting the
  HF01 code changes. HF01 had no accepted executable.
- A fresh clone again lacks the lock files HF01 created, and the MobileSAM
  and Real-ESRGAN defaults point to C:\NOVA\MODELS again.
- Keep the HF01 license notices and document corrections.
- Remove tester/test_fresh_clone.py, which tested the reverted code.

## Hotfix HF01 - 2026-12-24

Code changes reverted on 2026-12-25 (see above).

Status: Pending Windows verification and owner acceptance.
The accepted V0.2 Emerald Studio test results below are unchanged.

- Create missing lock files so jobs can start from a fresh clone.
- Resolve MobileSAM and Real-ESRGAN from the configured models root.
- Allow Launch.cmd in the static snapshot check.
- Record the V0.2 official freeze, confirmed by the owner.
- Resolve conflicting license, UAT, freeze, branch and roadmap statements.
- Clarify the distribution line in the V0.2 record: source and combined
  application are separate.
- Keep current status in PROJECT-STATE.md instead of five copies.
- Correct Help and About text. The desktop host must be rebuilt.
- Record the AUTOMATIC1111 source of Registry/tensor_check.py.
  Its license review remains OPEN.
- Add tester/test_fresh_clone.py. The resize job passed on Linux with a
  stand-in for the Windows lock module. No model inference was run.

## V0.2 Emerald Studio - 2026-12-22

Current checkpoint: TC03.

Status: Technically accepted and owner UAT passed.
Official freeze was pending when this entry was written. The owner
confirmed it as complete on 2026-12-24.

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

## 2026-12-21 · Unreleased · Crystal Garden

- Integrated Enhancement, Face Studio, checkpoint discovery and LoRA presets.
- Added Crystal Garden and Emerald Night across eleven workspaces and the viewer.
- Corrected title encoding, resolution separators and checkpoint lookup by recorded digest.
- Fixed truncated Enhancement actions and shrinking Generate thumbnails.
- Added a static source check and example runtime configuration files.
- Preserved the historical P17 source and the December 20 integration report.

The offline host build passed. [Human review](crystal-garden/HUMAN_UAT.md) was open at this point and passed on 2026-12-22.

## V0.2 · UX-V01F development snapshot

P18 Enhancement, P19 Face Studio and P20 Model Studio are integrated with
the shared viewer and Crystal Garden UI. See [scope and next steps](crystal-garden/VALIDATION.md).
Superseded: owner UAT passed 10/10 on 2026-12-22. Keep production and frozen baselines unchanged.

## Historical P17 record

## P17 - 2026-12-18

- Added Emerald Mask Studio.
- Added manual mask editing and Smart Select.
- Integrated MobileSAM-assisted selection.
- Added mask expansion, shrinking, feathering, and inversion.
- Added inpainting and two outpainting methods.
- Integrated editing results into Gallery and Compare.
- Verified graceful Stop during actual sampling.
- Completed backend and GUI regression review.
- Preserved the accepted P17 baseline.

## P16-HF01

- Added animated generation activity indicators.
- Added elapsed time and phase feedback.
- Added side-by-side and slider comparison.

## P16

- Added image-to-image transformation.
- Added D25, D50, and D75 presets.
- Added sequential All Presets generation.
- Integrated transformation results into Gallery.

## P15

- Added persistent SQLite gallery.
- Added filtering, sorting, favorites, and metadata.
- Added image reuse and comparison.

## P14

- Added the Emerald Canvas desktop interface.
- Introduced dark and light themes.
- Added Smart Seed selection.

## P11-P13

- Established local inference engine foundations.
- Integrated Bonsai and Indrema through a common adapter.
- Established the initial desktop application.