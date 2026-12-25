# Crystal Garden · V0.2 development handoff

## TC03 final validation - 2026-12-22

| Acceptance gate | Result |
|---|---|
| TC01 GUI and runtime stability | 11/11 PASS |
| TC02 performance and compliance | 18/18 PASS |
| TC03 final technical acceptance | 18/18 PASS |
| Owner Human UAT | 10/10 PASS |
| Final local manifest | 545/545 PASS |
| Compiler cache verification | 220/220 PASS |
| Eleven workspaces | PASS |
| Same-PC local package | PASS |
| Source recovery and rebuild | PASS |
| Gallery, History and favorite recovery | PASS |
| Clean shutdown | PASS |

Model Studio first navigation: 84.9 ms in TC02.
Repeat navigation: 15.4-17.8 ms.
Registry scanning runs asynchronously.

TC03 actual Bonsai inference completed in 84.39 seconds,
with sampled peak VRAM of 3361 MiB and zero residual GPU usage.

Independent final NOVA visual review remains outstanding.
Cross-PC portability and redistribution clearance remain open.

The earlier UX-V01F record below is historical evidence.

## Historical reference

The local UX-V01F review recorded 83 passing checks, zero failures and zero
blocks. No simulations were counted. Eleven workspaces ran at four viewport
sizes and the viewer ran in both themes. A real CPU Quick 4× job exercised
the UI heartbeat. Earlier model benchmarks were not repeated for this UI pass.
Initial failures included mojibake, shrinking thumbnails and clipped enhancement
actions. The label and layout fixes passed targeted checks.

## Open checks

1. Owner UAT on physical displays, DPI scaling and keyboard accessibility.
   Owner UAT passed 10/10 on 2026-12-22. That record does not list DPI scaling
   or keyboard accessibility separately.
2. Responsiveness and capacity during GPU generation. Navigation deliberately
   locks during conflicting work. CPU measurements cannot establish GPU behavior.
3. OS clipboard, export, favorites and Save As end to end.

Distribution certification was outside this review. The local application
depends on external Windows runtimes. No private QA images, machine profiles,
weights, personal libraries or executable package are part of this snapshot.

## Developer setup

Build the host from Studio as described in the root README. Review the Windows
paths in Studio/runtime_paths.py, Face/baseline.py and the adapters. Copy
Face/LOCAL_PATHS.example.json to Face/LOCAL_PATHS.json and
Registry/REGISTRY_CONFIG.example.json to Registry/REGISTRY_CONFIG.json.
Replace all example paths with existing authorized installations. The MobileSAM
and Real-ESRGAN adapters default to C:\NOVA\MODELS. Preserved Face worker defaults still assume the original NOVA directory convention. Review the
[face runtime inventory](Face/RUNTIME_MANIFEST.json) and root DEPENDENCIES.md.
Keep the pinned worker bytes intact. Place the built host beside studio_bridge.py
in a disposable copy with its sibling directories intact. Keep generated data
outside version control. A fresh-machine installation remains unverified.

## Review sequence

Switch themes and restart. Inspect each workspace, the empty Gallery and
Model Studio. Save, clear and reload a LoRA preset. Use an authorized test image
for Quick scaling, then check viewer comparison, zoom and metadata. Record
any defects with the theme, scale and steps. This sequence predates the owner UAT of 2026-12-22.

## Snapshot packaging checks

Run python -B tester/check_crystal_snapshot.py from the Git root with Node on PATH.
This static check validates tracked source types, JSON, Python and JavaScript syntax
and both P11 worker hashes. The Windows release host built offline with Cargo.lock.
No new model inference or human UAT was performed during Git preparation.
