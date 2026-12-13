# LicenseFrontier

**Show every minimal set of license labels that satisfies a bundle's published declarations.**

[![GenVM checks](https://github.com/ehsanisildur-ux/license-frontier/actions/workflows/checks.yml/badge.svg)](https://github.com/ehsanisildur-ux/license-frontier/actions/workflows/checks.yml)

[Contract](contracts/license_frontier.py) · [Tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x78D5CEb57E1282DBBe368109a05E1D1B09F0ae12) · [Finalized proof](proofs/studionet.json) · [Hosted verification](https://github.com/ehsanisildur-ux/license-frontier/actions/runs/49073277585)

LicenseFrontier lets builders extend a bundle of pinned npm releases and see which combinations of declared license labels would pass a policy. The result keeps every inclusion-minimal combination. Later consumers can change their allowlist and see all minimal ways to close the gap without fetching the releases again.

```mermaid
flowchart LR
    N[Pinned npm release] --> L[Leader fetches and parses declaration]
    N --> V[Validators independently fetch and parse]
    B[Base bundle] --> L
    B --> V
    L --> P[Combine prior profiles with the new expression]
    V --> T[Check all label sets for satisfaction and minimality]
    P --> C{Exact declaration and profiles agree}
    T --> C
    C --> R[Publish a new immutable bundle]
```

## Declarations and equivalence

Each node fetches the release from the fixed npm registry, verifies its name and version, and reads the actual `license` expression. The parser handles parentheses, `AND`, `OR`, and `WITH`, with `AND` binding more tightly than `OR`. A license with an exception is one label. License identifiers are case-normalized. The `+` suffix is retained as part of its declared label. The parser accepts a bounded subset of SPDX expression syntax and rejects local references, registry placeholders and missing declarations. [npm license field](https://docs.npmjs.com/cli/configuring-npm/package-json#license) · [SPDX expression syntax](https://spdx.github.io/spdx-spec/v3.0/annexes/SPDX-license-expressions/)

The leader combines every prior profile with each alternative in the new expression and removes duplicate sets and strict supersets. Removing supersets preserves every later result because adding a set of required labels preserves inclusion. Validators independently reacquire the new declaration and use a different calculation. They enumerate all subsets of the bundle's labels, evaluate the stored expressions, and retain each satisfying subset for which deleting any label breaks satisfaction. Exact equivalence covers the normalized declaration, bundle identifier and complete set of minimal profiles. [GenLayer nondeterminism](https://docs.genlayer.com/developers/intelligent-contracts/features/non-determinism)

| Method | Result |
| --- | --- |
| `extend(base_id, package, version)` | Publish a bundle after fetching one exact release. Use `""` to start from an empty bundle. Any caller can extend any published bundle. |
| `get_bundle(id)` | Read the release identities, normalized declarations, URLs and minimal profiles. |
| `review(id, allowed)` | Check the exact policy decision and return all inclusion-minimal additions. `minimum_missing` counts the fewest labels needed. |

Each bundle supports up to six releases and ten distinct labels. Its identifier hashes the sorted package names, versions and normalized expressions. Equivalent input order yields the same ID given the same observations. `review` checks caller-selected labels against package metadata. License texts, transitive dependencies and legal obligations have their own review process.

## StudioNet demonstration

| Extension | Inclusion-minimal profiles |
| --- | --- |
| `jszip@3.10.1` | `MIT` or `GPL-3.0-or-later` |
| Add `pako@2.1.0` | `MIT AND Zlib` |
| Add `dompurify@3.2.6` | `Apache-2.0 AND MIT AND Zlib` or `MIT AND MPL-2.0 AND Zlib` |

The final policy query starts with MIT and Zlib already approved. Exactly one further label is needed and either Apache-2.0 or MPL-2.0 works. The demo verifier rebuilds these profiles and the policy results using the published declarations.

| Finalized StudioNet transaction | Agree votes |
| --- | ---: |
| [Deploy](https://explorer-studio.genlayer.com/tx/0x7b3b36825e329c255dd23e3d954e6f5a4fede6092c1579d00085292d5c3a7825) | 4/5 |
| [Observe `jszip`](https://explorer-studio.genlayer.com/tx/0xa2f9570ae26daea43f0219bdb0376fcb62b348a3c6de2f9b3ee56a195d6f89d1) | 3/5 |
| [Add `pako`](https://explorer-studio.genlayer.com/tx/0x05cb40b8b3a1489a1bc6929913da8a0a2f38ce9844f339956808809a6555343f) | 3/5 |
| [Add `dompurify`](https://explorer-studio.genlayer.com/tx/0x5abc18c609d1b54b3783938d6307283de549d6a161a632fddeb7d0044dd2f4ca) | 3/5 |

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/license_frontier.py
python -m pytest tests/direct -q
npm ci
npm run preflight
npm run verify
```

`npm run verify` independently checks the three npm declarations, the exact deployed source, four finalized receipts, three live bundles and four allowlist queries. [GenVM lint and ten tests](https://github.com/ehsanisildur-ux/license-frontier/actions/runs/49073103848)
