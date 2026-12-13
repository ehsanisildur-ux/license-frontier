# LicenseFrontier

**Category** · Intelligent Contracts

LicenseFrontier composes pinned npm license declarations into all inclusion-minimal sets of labels that satisfy a bundle. Builders can extend the same published bundle independently and query it under different allowlists. The query identifies the minimum number of missing approvals and the distinct ways to satisfy the declarations.

Each extension fetches the release metadata inside GenVM. Validators independently confirm the package identity and actual expression. The leader combines alternatives and removes redundant supersets. Validators evaluate subsets against the complete set of declarations and check every minimal result. Exact equivalence binds the observed declaration and every resulting profile to the published state.

The finalized StudioNet example adds `jszip`, `pako` and `dompurify`. With MIT and Zlib approved, the final bundle requires one more label. Live queries verified that either Apache-2.0 or MPL-2.0 satisfies the declarations.

[Source and method](README.md) · [StudioNet contract](https://explorer-studio.genlayer.com/address/0x78D5CEb57E1282DBBe368109a05E1D1B09F0ae12) · [Final extension](https://explorer-studio.genlayer.com/tx/0x5abc18c609d1b54b3783938d6307283de549d6a161a632fddeb7d0044dd2f4ca) · [Proof journal](proofs/studionet.json)
