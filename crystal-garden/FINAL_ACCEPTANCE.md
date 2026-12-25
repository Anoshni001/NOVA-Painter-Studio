# NOVA Painter Studio V0.2 Emerald Studio

## Acceptance

| Gate | Result |
|---|---|
| TC01 | 11/11 PASS |
| TC02 | 18/18 PASS |
| TC03 | 18/18 PASS |
| Owner Human UAT | 10/10 PASS |
| Final manifest | 545/545 PASS |
| Independent NOVA visual review | Outstanding |
| Official freeze | Complete, confirmed by owner 2026-12-24 |

## Verified local artifacts

Local release ZIP SHA-256:

f83cab50f518cf93a75f0aa505c2a291ccc417a27de83f4992627cb0bb36283c

Source recovery ZIP SHA-256:

642e4ec81d3ffb5be7406a4fe5ad3e7dea4f5580ed7e6f788a57c4883457ed1d

Accepted executable SHA-256:

3796e8e951af74bb25ad38d97152dbcecf2a8bf34edf0187c4307918d3cd8da1

Source for this executable: tag v0.2-emerald (d2bfada). Hotfix HF01 code
changes were reverted on 2026-12-25, so the application code matches the
accepted build again. Documents and license notices are newer than the tag.

A read-only check on the owner's PC on 2026-12-25 matched this hash and
found the pre-HF01 text in the executable. The tag was not rebuilt to
reproduce the hash.

## Runtime boundaries

The accepted application was tested on the owner's Windows PC.

Bonsai requires compatible external runtime components,
a verified cache seed and the tested compiler configuration.

cache_pins.json records expected fingerprints.
It does not contain the cache binaries.

Launch.cmd requires a locally built or accepted executable.

Model weights, compiler caches, private galleries, personal
configuration and release binaries are not included here.

## Compliance

See Studio/notices and existing third-party notices.

Model, runtime, asset and compiled-cache redistribution rights
remain subject to separate review.

This record does not grant redistribution permission.

## Development status

Local technical acceptance and owner acceptance are complete.
No additional feature development is authorized by this record.
