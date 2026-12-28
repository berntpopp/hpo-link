# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.16.4] - 2026-12-28

### Fixed

- Read GitHub release metadata under its own 8 MiB bound. The former 128 KiB bound was exceeded, so the scheduled data build and the prebuilt-database lookup failed.
- `get_diseases_for_phenotype` no longer lists diseases that HPOA annotates with `NOT` for the phenotype.
- Refetch a source file that is missing on disk instead of sending cached validators and accepting a `304`.
- Rebuild the database when an earlier build failed after its download, instead of serving the previous release indefinitely.

### Changed

- Re-pin the immutable HPO data release to `db-v2026-12-09` (HPO/HPOA `2026-12-09`; 20,606 terms, 289,954 disease-phenotype annotations, 333,072 gene-phenotype annotations, 15,988 gene-disease associations).
- Align `docker/docker-compose.npm.yml` with Deploy Contract Standard v1 (`name: hpo-link`, `GF_IMAGE` fallback, explicit data volume name, and fleet internal subnet `10.251.5.0/28`).
- Adopt `genefoundry-core` 0.2.1 (installed from a commit-pinned URL), refresh the locked dependencies and bump `github/codeql-action` to v4.39.6.

## [0.16.3] - 2026-12-03

### Changed

- Adopt `genefoundry-core` v0.2.0 (`ReadOnlySqlitePool` with immutable mode + 64 MiB `mmap_size`, build-time `finalize_readonly_db()` running `ANALYZE` + `PRAGMA optimize`, and `DataVersionHeaderMiddleware` emitting `X-GF-Data-Version`).

## [0.16.2] - 2026-12-03

### Fixed

- SQLite repository and runtime hardening: SQL `hpo_closure` descendant queries, scalar `disease_name` lookup, `DELETE` journal mode, stat-cached `/health`, and bounded SQLite connection pool (`hpo_link/data/pool.py`, added to `container-release.json` `image_allowlist`).

### Changed

- Re-vendored fleet conformance probes and hardened CI and Docker configuration.
- Verified upstream HPO dataset unchanged (`db-v2026-09-01`).

## [0.16.1] - 2026-11-26

### Fixed

- `_meta.next_commands` no longer carries the caller's unvalidated input (GTS-CORE-TXT-04): `search_terms` no longer forwards a no-hit query to `resolve_term` (it offers `get_server_capabilities`), and its page/widen steps repeat the query only when it is at most 200 characters with no control or format characters; `resolve_term` searches on the returned term name; `get_phenotypes_for_gene`, `get_diseases_for_gene`, `get_genes_for_disease` and `get_phenotypes_for_disease` chain the gene or disease only after the index matched it; the phenotype tools chain the resolved HP id; the `score_genes_for_phenotypes` page step is omitted when an input list entry fails the same check.

## [0.16.0] - 2026-11-26

### Added

- Every list tool reports `_meta.pagination` (`total_count`, `has_more`, `next_cursor`, and `next_offset` while more rows remain), built once in the envelope from the page fields the tool already returns (Response-Envelope v1 §5). Paging is by `offset`, so `next_cursor` is always `null`.

### Changed

- **Breaking:** `resolve_xref` answers `not_found` when no HPO term carries the cross-reference; it returned an empty success before. Its recovery step no longer repeats the same lookup.

## [0.15.0] - 2026-11-26

### Changed

- **Breaking:** `map_cross_ontology` returns its grouped mappings as `result` (`result.<PREFIX>[]`), with `hpo_id` and `name` at the envelope top level beside it. v0.14.0 nested the whole record (`result.hpo_id`, `result.name`, `result.mappings`). This is the shape the other ontology backends use, and a dict of lists is what the behaviour gate reads as a collection, so its silent-empty check on `prefixes` applies again. Old key to new key, relative to v0.13.0: `mappings` to `result`.


### Changed

- **Breaking:** every data tool's payload now sits under the Response-Envelope v1 §1 primary key, `results` (array) for a collection tool and `result` (object) for a record tool. List metadata (`total`, `returned`, `limit`, `offset`, `truncated`, `next_offset`, `count`) and the other keys of a collection tool stay at the envelope top level beside `results`; `hpo_version` and `recommended_citation` stay at the top level for every tool. `get_server_capabilities` and `get_diagnostics` are unchanged. Old key to new key:

  | Tool | Old | New |
  |---|---|---|
  | `search_terms`, `resolve_terms_batch` | `results` | `results` (unchanged) |
  | `resolve_xref` | `matches` | `results` |
  | `get_term_parents` | `parents` | `results` |
  | `get_term_children` | `children` | `results` |
  | `get_term_ancestors` | `ancestors` | `results` |
  | `get_term_descendants` | `descendants` | `results` |
  | `get_genes_for_phenotype`, `get_genes_for_disease`, `score_genes_for_phenotypes` | `genes` | `results` |
  | `get_diseases_for_phenotype`, `get_diseases_for_gene` | `diseases` | `results` |
  | `get_phenotypes_for_gene`, `get_phenotypes_for_disease` | `phenotypes` | `results` |
  | `get_term`, `resolve_term`, `map_cross_ontology` | every top-level field `<field>` (for example `hpo_id`, `name`, `mappings`) | `result.<field>` |

- Conformance: the vendored envelope schema now applies in full; the strict-xfail exclusion of the `result`/`results` rule is removed.

## [0.13.0] - 2026-11-26

### Added

- Response-Envelope v1.2 provenance (#138): every successful data result carries `_meta.source` (`hpo`), `_meta.data_version` (the HPO release the index was built from) and `_meta.retrieved_at` (RFC 3339 UTC, `Z`: when that release was downloaded and built), at every `response_mode`. The top-level `hpo_version` stays. `get_server_capabilities` and `get_diagnostics` are outside the rule.
- Conformance: the envelope JSON Schema (genefoundry-envelope v1.2.0, sha256-pinned) is vendored and every data tool is validated against it in-process; `tests/conformance/behaviour.py` is re-vendored with the provenance check.

### Changed

- `_meta.elapsed_ms` is now present at every `response_mode` and on every error envelope (v1 §4 requires it); `minimal` and `compact` used to drop it.

### Known gaps

- The payload is still returned flat beside `success`; the schema's `result`/`results` primary key (v1 §1) is not met and is tracked by a strict-xfail test.

### Fixed

- `score_genes_for_phenotypes.excluded_hpo_ids` now declares `examples` (#136), so the schema shows it takes a list of HP ids (Tool-Schema Documentation Standard, rule S3).

## [0.12.0] - 2026-11-20

### Added

- `score_genes_for_phenotypes` shows what a close call rests on (#132). When `close_call` is `true`, each tied row up to rank 5 carries `other_diseases`: the gene's next-best HPO-linked diseases as `{disease_id, disease_name, score}` (at most 3; 2 in `minimal` mode; `[]` when the gene has one disease). A disease listed again under a second vocabulary id with the same name (OMIM and Orphanet) appears once. The new `close_call_genes` lists the tied genes of the whole ranking in rank order (at most 20), whatever page is returned. `close_call_note` names `other_diseases` and the curation tool `gencc_get_genes_curations`, and says that a disease HPO does not link to the gene is never scored. In `compact` and richer modes `_meta.next_commands` carries `gencc_get_genes_curations(genes=<close_call_genes>)`, the curated gene-disease links that HPO may lack: it is the first step, or the second when an unsupported gene id puts the identifier converter first, and always ahead of the paging step. Rows of a ranking that is not a close call are unchanged.

### Changed

- Scores and ranks are unchanged. The scorer already scored a gene under every disease HPO links it to and kept the best one; the case in #132 is a data limit (HPO links NSD1 to Sotos syndrome, Weaver syndrome and two 5q35 copy-number syndromes, not to a Beckwith-Wiedemann presentation). Checked on HPO release 2026-09-01: 306 genome-wide rankings (top 30 genes, scores, best disease, margin) are identical before and after.

## [0.11.0] - 2026-11-20

### Added

- `score_genes_for_phenotypes` tells the caller when rank 1 cannot be trusted on score alone (#130). Every response, in every `response_mode`, carries `rank1_margin` (score of rank 1 minus rank 2 over the whole ranking, `null` with fewer than two ranked genes) and `close_call`; when the margin is below 0.05, `close_call` is `true` and `close_call_note` says which ranks are within the margin and to compare matched terms or gene-disease evidence before choosing. `close_call: false` does not confirm rank 1 (it is also false when nothing fits or only one gene is ranked). The flag follows the reported, rounded margin. The threshold was fixed on the tune split of an evaluation on 2,568 published cases (phenopacket-store 0.1.27, at most 5 cases per gene, 689 genes) and checked once on the confirm split: among 16-candidate rankings 4-5% are flagged and rank 1 is wrong in roughly 40-50% of them (the figure moves with the random draw of distractor genes), against about 1% of the unflagged; genome-wide 36% are flagged and rank 1 is wrong in 65% of them, against 4%.
- `score_genes_for_phenotypes` rows carry `matched_count` (input terms with a listed match on the best disease) in `compact` and richer modes. In `minimal` mode ranks 1-5 carry `matched_count` and `top_matches`, the one or two strongest pairs as `"<input HP id> = <disease term label> (f=<annotation frequency>)"`: `=` when the disease is annotated with the input term itself, `~` for a related term, `f=?` when HPO records no frequency. The reason for a lead (and a low-frequency match) is visible without a second call; lower ranks are not explained in `minimal` mode. Mean response size on 25 realistic 13-candidate queries: `minimal` 2,902 to 3,670 characters, `compact` 9,510 to 9,911.

### Fixed

- `score_genes_for_phenotypes`: `mica_hpo_id` of a matched pair no longer changes between process starts when two common ancestors have the same information content; the lowest HP id is reported. Scores were never affected.

### Changed

- `score_genes_for_phenotypes`: `limitations` states that `matched_terms` lists only pairs sharing at least half of the input term's information content and that weaker matches still add to a score (a row can score above 0 with `matched_count` 0).
- Scores and ranks are unchanged. The same evaluation tested stronger annotation-frequency weighting of forward matches, a higher default for annotations without a frequency, and a penalty for excluded phenotypes; none improved ranking (stronger frequency weighting lowered genome-wide top-1 by 3 to 13 points), so none ships. The port was also checked against the VarLens original: index and scores are identical.

## [0.10.0] - 2026-11-20

### Changed (BREAKING)

- `score_genes_for_phenotypes`: `unranked_candidate_genes` entries are now objects `{input_id, reason}` (were bare strings); `reason` is `unsupported_identifier` (Ensembl/HGNC/RefSeq id) or `not_rankable` (unknown symbol or NCBI id, or no HPO-annotated disease). When no entry is usable the `invalid_input` error names the accepted forms in `allowed_values` and the translation remedy in `hint`.
- `score_genes_for_phenotypes` accounts for every input HP id (#130 item 1): new `replaced_hpo_ids` (`{input_id, replaced_by, reason: obsolete_or_alt_id}`), and `ignored_hpo_ids` entries are now objects `{input_id, reason[, covered_by]}` (were bare strings) with `reason` `unknown_id`, `not_a_current_phenotype_term`, `no_disease_annotations`, `ancestor_of_scored_term` or `contradicts_present_term`. Scores are unchanged.
- Disease ids of an unsupported namespace are now an error (genefoundry-router#343): in `get_phenotypes_for_disease` and `get_genes_for_disease` an id of another ontology (`MONDO:…`, `DOID:…`) used to return an empty success and now returns `invalid_input` with `field: disease_id`, `allowed_values`; for the namespaces Mondo cross-references (MONDO, DOID, UMLS, MESH, NCIT, MEDGEN, SCTID, GARD) `_meta.next_commands[0]` is `mondo_map_cross_ontology(term=<input>, prefixes=["OMIM", "ORPHA"])`. A well-formed OMIM/ORPHA/DECIPHER id without annotations still returns an empty page.

### Changed

- Disease ids: `get_phenotypes_for_disease` and `get_genes_for_disease` accept the `Orphanet:` / `ORPHANET:` and `MIM:` spellings (normalised to `ORPHA:` / `OMIM:`; `Orphanet:648` used to return an empty page).
- Gene identifiers hpo-link cannot map now fail fast (#128). hpo-link has no Ensembl/HGNC/RefSeq mapping (HPO ships gene symbol + NCBI gene id only). `get_phenotypes_for_gene` and `get_diseases_for_gene` used to treat an Ensembl id (`ENSG…`, `ENST…`), a RefSeq accession (`NM_…`) or an `LRG_…` id as an unknown symbol and return a successful empty page; they now return `invalid_input` with `field: gene`, the accepted forms in `allowed_values` (symbol, `NCBIGene:<id>`, numeric NCBI id) and a `hint` to translate the id to a gene symbol first. A well-formed symbol without annotations still returns an empty page.
- Foreign identifiers name their converter (genefoundry-router#343). A rejected Ensembl gene id (`ENSG…`), RefSeq accession or `HGNC:n` now carries `_meta.next_commands[0] = hgnc_resolve_symbol(query=<input>)`; a `candidate_genes` list carries `hgnc_resolve_symbols_batch(queries=[<the unsupported inputs>])` (also on a mixed list that still ranks the usable entries), and the hints name both tools. A transcript id (`ENST…`) is called a transcript id and gets no converter call.
- `resolve_term` miss on an external id: the hint no longer points a phenotype-ontology id at `mondo_resolve_disease`. An `MP:` id says HPO cross-references only a few MP terms and there is no general MP-to-HPO mapping; other non-disease CURIEs say the id is not cross-referenced in the loaded release. The `not_found` no longer offers `resolve_xref` with the same id (that lookup already ran).
- `get_genes_for_phenotype` / `get_genes_for_disease`: the few genes HPO ships without a symbol (`-`) are listed last instead of first, so compact rows on the first page carry `gene_symbol`. Those genes are no longer merged into one pseudo-gene `-` in `score_genes_for_phenotypes`.

### Added

- `score_genes_for_phenotypes`: with `candidate_genes`, each ranked row echoes the caller's spelling as `input_id`.
- `score_genes_for_phenotypes`: `candidate_genes` accepts NCBI gene ids (`NCBIGene:6323` or `6323`), which HPO ships next to the symbol; the row echoes the id as `input_id`.
- Echoed caller text (`input_id` in `score_genes_for_phenotypes`, `query` in `resolve_terms_batch`) is stripped of control/bidi code points and length-capped.
- `resolve_terms_batch(queries, response_mode=)`: resolve up to 100 labels, synonyms, HP ids or xref CURIEs in one call (label → id and id → label), one row per input with its own outcome; a miss never fails the call. `resolve_term` points to it for 2 or more terms.
- The `get_phenotypes_for_gene` and `get_genes_for_phenotype` descriptions point to `score_genes_for_phenotypes` for several phenotypes and/or a candidate gene list at once.

## [0.9.0] - 2026-11-19

### Added

- `score_genes_for_phenotypes(hpo_ids, excluded_hpo_ids=, candidate_genes=, limit=, offset=, response_mode=)` (#126): one call ranks genes for a patient's HPO terms by disease-level Resnik similarity, ported from VarLens `779a6d25` (frequency-weighted forward/reverse match, S = 0.55*Fwd + 0.45*Rev, f0 = 1, tau = 1, no background correction; a gene takes its best disease). Each gene carries its rank, score, best disease and matched term pairs (query term, disease term, MICA id + IC). Excluded terms are reported as `conflicts` on the best disease and never change a score. `candidate_genes` restricts the ranking; symbols that cannot be ranked are listed in `unranked_candidate_genes`. The scoring index is built in-process from the shipped SQLite tables on first use (no schema or data change). Named with the canonical Tool-Naming v1 verb `score` (`rank` is not a canonical verb).

## [0.8.0] - 2026-11-19

### Added

- A free-text label miss (`not_found` from `resolve_term`, or a label passed to a term tool) now carries a static top-level `hint` pointing disease and syndrome names at `mondo_resolve_disease` (#124). The hint is fixed server text; the caller's query is still never reflected into the error path, and `_meta.next_commands` is unchanged.

### Fixed

- `resolve_term` exact-label precedence (mondo-link v0.9.0 rule): when a label hits several terms, the term with the unique strongest match type (primary > exact synonym > related/broad/narrow synonym) resolves, provided it is live; terms tied at the strongest type, or an obsolete winner, stay `ambiguous_query` (#124).

## [0.7.0] - 2026-11-19

### Added

- A free-text `resolve_term` miss (`not_found`) now types each close-match candidate per Response-Envelope §2a: `match_type: "fuzzy"`, `match: "weak"` (every miss candidate is a below-floor search guess, never a resolution) and the FTS `score` the server already ranked by (#121). `_meta.next_commands` still opens the top candidates with `get_term`.

### Notes

- No `search_terms` step and no `mondo_resolve_disease` chaining on the miss: this repo never reflects a free-text query into an error-path recovery argument (only HP ids and strict xref CURIEs), and `resolve_term` has no disease-vs-phenotype input branch to justify pointing a phenotype miss at the disease front door.

## [0.6.1] - 2026-11-19

### Changed

- Tool descriptions lead with what each tool returns (D1, Tool-Schema Documentation v1.1).

## [0.6.0] - 2026-11-18

### Added

- `resolve_term` text queries (label/synonym/fuzzy) now report `other_matches_count` — how many other terms the same text matches — and add a `search_terms` step to `_meta.next_commands` when it is > 0; the description states the contract (single best match; use `search_terms` to list every matching term) (#118).

## [0.5.0] - 2026-11-18

### Changed

- Upgrade FastMCP 3.4 → 4.2.2 and MCP SDK 1.x → 2.x; supports the 2026-07-28 sessionless protocol era alongside the legacy handshake.
- Not-found reflection guard Layer 3 ported to the SDK 2 low-level handler API (`get_request_handler`/`add_request_handler`); unknown resource/prompt errors keep JSON-RPC code -32602 via `MCPError(INVALID_PARAMS)`.

### Security

- Strip the caller-supplied method name that MCP SDK 2 echoes in METHOD_NOT_FOUND `data` (both protocol eras); scrub the SDK 2 `mcp.server.runner` log lines that echo it.

## [0.4.13] - 2026-11-13

### Changed

- Release built with genefoundry-router v0.10.17 reusable workflows (recovery/attestation fixes).
- CI: re-pin the reusable container CI/release workflows to genefoundry-router v0.10.17 (`2cd86e3`), picking up the release recovery-path (v0.10.14), validate-config evidence-predicate (v0.10.16), and recovery attestation / GHCR tag-race / partial-rerun fixes (v0.10.17).

## [0.4.12] - 2026-11-11

### Security

- Authlib 1.9.1 (critical + high/medium/low advisories, incl. GHSA for 1.9.0 fixes), dnspython 2.9.0 (CVE-2026-114605), fastmcp / fastmcp-slim 3.4.10, opentelemetry-api 1.45.1.

### Changed

- Image-content allowlist covers the new `beartype` 0.23 `hint/data` code modules (container-ci inspect-oci policy).
- Router reusable workflows re-pinned to v0.10.10 (fresh control ledger).
- Full `uv lock --upgrade` dependency sweep; GitHub Actions pins bumped (setup-uv v10.3.2, setup-python v7.1.0, codeql-action v4.39.1).

## [0.4.11] - 2026-10-20

### Security

- certifi 2026.10.19: drops emSign root CAs whose intermediate CA keys were compromised (critical).

### Changed

- Unify on Python 3.14 (requires-python, tooling, CI single-version matrix, router reusable workflows v0.10.5); cancel superseded PR runs; Dependabot no longer proposes Python minor jumps.

## [0.4.10] - 2026-10-20

### Security

- Upgrade `mcp` to 1.30.0 (fixes the open Dependabot alert) and raise the `mcp[cli]` floor to `>=1.30.0`.

### Changed

- Bump the Python dependency group (pydantic, pydantic-core, pydantic-settings, fastapi, mypy, ruff, typer, orjson and related packages).
- Bump GitHub Actions: `astral-sh/setup-uv` to v10.3.0, `github/codeql-action` to v4.38.3, and the GeneFoundry router reusable container workflows to `genefoundry-router` v0.10.4.

## [0.4.9] - 2026-10-03

- Bind runtime health and fleet admission to the verified HPO `db-v2026-09-01` release identity.
- Upgrade already materialized September data identities only after verifying the pinned SQLite bytes and metadata.
- Keep advertised cross-reference examples resolvable against supported HPO vocabularies.

## [0.4.8] - 2026-10-03

- Update PyJWT to 2.15.0 and Ruff to 0.16.9, preserving the grouped open action targets.
- Refresh the pinned Python 3.14 base image and router v0.9.3 reusable container workflows.
- Keep the production NPM overlay’s no-new-privileges setting unique across merged Compose files.


## [0.4.7] - 2026-09-18

- Consolidated Dependabot dependencies, GitHub Actions pins, and security updates.
- Adopted pre-built HPO database release `db-v2026-09-01`.
- Upgraded Debian base packages in container build for security hardening.

## [0.4.6] - 2026-09-02

- Deploy: declare the image's numeric uid:gid in docker/docker-compose.npm.yml so the fleet
  controller can deploy the service; a guard test keeps `user` out of the release Compose files.

## [0.4.5] - 2026-08-31

- Upgraded the prepared image's OpenSSL packages with APT's `--only-upgrade`
  mode, remediating CVE-2026-14456 without broadening the package set.

## [0.4.4] - 2026-08-31

- Raised bounded HPO release metadata parsing to 128 KiB and refreshed the
  pinned Python base, runtime dependencies, and immutable CI action families.

## [0.4.3] - 2026-08-10

Consolidated Dependabot maintenance release. No MCP, API or data-pipeline
behaviour change.

### Security

- Updated locked `cryptography` to 50.0.0, closing CVE-2026-69247 without
  weakening the container vulnerability gate.

### Changed

- Updated Uvicorn to 0.52.1, Typer to 0.27.1, FastMCP to 3.4.6 and Ruff to
  the current 0.16.x release.
- Updated both CodeQL phases together to v4.37.6 and both reusable container
  workflows to reviewed router v0.7.4.

## [0.4.2] - 2026-07-30

The container base moves to Python 3.14, together with the one file that has to
move with it. No runtime behaviour change; the MCP tool surface, response
envelopes and data pipeline are untouched.

### Changed

- **`docker/Dockerfile` is on `python:3.14-slim`** (`57cd7c3a`→`cea0e604`) in
  both the `builder` and `prepared` stages, and **`container-release.json`'s
  `data.image_allowlist` moves with it.** [0.4.1] stayed on 3.12 precisely
  because these are coupled, and they are: the base bump relocates the venv from
  `/opt/venv/lib/python3.12/…` to `…/python3.14/…`, so the three interpreter-
  versioned allowlist entries match nothing, the router's OCI content inspector
  sees three unexplained files under a `data/` directory, and the container gate
  rejects the image. That is why the Dockerfile-only Dependabot PR (#35) was red,
  and sibling `mgi-link` hit the same wall live.

  Verified against the actually built image rather than assumed, by running the
  router's own `container_release.py inspect-oci` over the real OCI layout: the
  3.12 allowlist returns `policy_violation` naming exactly those three denied
  paths; the 3.14 allowlist returns `pass` with all six entries matched.
- **CI now tests on the interpreter the image ships** —
  `.github/workflows/ci.yml` `python-version` `3.12`→`3.14`. The suite is green
  on 3.14 and on the declared 3.12 floor alike (555 tests, both).
- Added the `Programming Language :: Python :: 3.14` classifier.

### Notes

- **`requires-python` stays `>=3.12`, and with it ruff's `target-version =
  "py312"` and mypy's `python_version = "3.12"`.** Raising the floor to `>=3.14`
  is currently blocked *by the fleet's own container gate*, not by this package.
  The router's `_container-ci.yml` runs the caller repo's `uv lock --check` /
  `uv version` under a pinned `actions/setup-python` 3.12 and a pinned
  `astral-sh/setup-uv` 0.8.7, and uv 0.8.7's managed-download index offers no
  stable 3.14 — only `3.14.0rc1`, which does not satisfy `>=3.14`. A lock
  declaring `>=3.14` therefore fails with
  `No interpreter found for Python >=3.14`, observed on a real CI run of the
  sibling hgnc-link migration before its floor was reverted.

  Sibling `orphanet-link` appears to contradict this, but its `pyproject.toml`
  says `>=3.14` while its `uv.lock` still says `>=3.12` — the lock was never
  re-resolved, and uv 0.8.7's `uv lock --check` does not flag that drift. Its
  gate is green by accident and will turn red the next time anyone runs
  `uv lock` there. That state is deliberately not copied here.

  The three settings also have to agree with each other: at `py314` ruff
  rewrites `except (A, B):` to PEP 758 `except A, B:` and flags `UP043` on
  `AsyncGenerator[None, None]`, both of which are errors on 3.12 — so a `py314`
  target alongside a `>=3.12` floor would make the floor a lie.

  Once the router's container-CI pins move to a Python and a uv that know stable
  3.14, the floor and both tool targets can be raised in one commit.
- `uv.lock`'s only change is this package's own version stamp. No dependency
  version moved, and every compiled dependency (`uvloop`, `watchfiles`) already
  ships a cp314 wheel.

## [0.4.1] - 2026-07-30

Maintenance release. No runtime behaviour change; the MCP tool surface, response
envelopes and data pipeline are untouched.

### Added

- **Dependabot coverage — this repository had none.** There was no
  `.github/dependabot.yml`, so "0 open Dependabot PRs" reported the absence of a
  watcher rather than health: only Dependabot's config-free *security* updates ever
  landed here (that is where the lone `mcp` bump came from), while routine updates to
  Python dependencies, GitHub Actions and the digest-pinned container base were never
  proposed at all. Adds the fleet-standard four-ecosystem config — `uv` at `/`,
  `github-actions` at `/`, `docker` and `docker-compose` at `/docker` — on the shared
  weekly Monday Europe/Berlin schedule with staggered windows and a 5-PR limit.

### Changed

- **Lint policy is now pinned with `select` instead of `extend-select`.** ruff 0.16
  grows the implicit default rule set from 59 rules to 413, which under `extend-select`
  would have silently added ~350 rules this project never opted into. The rule list is
  unchanged and already supersets ruff's pre-0.16 default (`E4`/`E7`/`E9` + `F`), so the
  enforced policy is byte-identical — it is simply now decided here rather than upstream.
- **Swept the accumulated lockfile drift** (30 packages): `fastapi` 0.137.2 → 0.141.1,
  `uvicorn` 0.49.0 → 0.52.0, `mcp` 1.28.1 → 1.29.0, `fastmcp` 3.4.4 → 3.4.5, `mypy`
  2.1.0 → 2.3.0, `ruff` 0.15.18 → 0.16.0, `pytest` 9.1.0 → 9.1.1, `coverage` 7.14.1 →
  7.15.2, `typer` 0.26.7 → 0.27.0, `websockets` 16.0 → 17.0, `certifi` 2026.6.17 →
  2026.7.22, plus transitive updates. `pyproject` floors are deliberately
  minimum-supported bounds with upper caps and are left as they are.
- **Refreshed the `python:3.12-slim` base digest** to the current manifest list, picking
  up the Debian security rebuilds the un-watched pin had missed. Stays on the 3.12 line
  on purpose: `requires-python` is `>=3.12`, CI pins python-version `3.12`, and
  `container-release.json` hard-codes `opt/venv/lib/python3.12/...` paths.
- **Bumped the SHA-pinned GitHub Actions**: `actions/checkout` v7.0.0 → v7.0.1,
  `actions/setup-python` v6.3.0 → v7.0.0, `astral-sh/setup-uv` v8.2.0 → v9.0.0.

### Fixed

- **CodeQL was pinned to a tag object, not a commit.** `github/codeql-action@ed410739…`
  with a `# v4` comment is the annotated tag object for the *moving* `v4` tag; it
  dereferences to release **v4.35.3**. Dependabot cannot track a tag-object SHA, so the
  pin was both stale and invisible to tooling, and the `# v4` comment hid that. Repinned
  `init` and `analyze` to the real commit `f205ea1c…` = **v4.37.4**.
- **`CITATION.cff` reported version 0.3.6** while the project was at 0.4.0 — two releases
  behind. Synced to 0.4.1 with the correct `date-released`.

## [0.4.0] - 2026-07-15

MCP contract-hardening (issue #28 — a fleet audit reproduced five confirmed defects
twice each against the live public endpoint; a Codex review of PR #29 found two more live
silent-empty / false-mapping defects). Against the hardened Behaviour Conformance v1 gate
(router `791363c`, which now sees that a grouped payload with no count field is still a
collection), the fixed server is **CONFORMANT — 187 pass / 0 fail / 0 UNGATED /
2 inconclusive**, and `map_cross_ontology` is now actually exercised (no longer skipped).
Tool surface: **8,894t → 5,342t** (outputSchema 39% → 0%), `doc%` stays 100.

### Security

- **Production materializes HPO data in a hardened init sidecar (issue #23).** The sidecar
  downloads one reviewed immutable bundle, verifies its compressed digest, canonical expanded
  tree hash, and database metadata, then atomically selects it. The serving process waits for
  that success, mounts the reference read-only, and has no bootstrap, refresh, egress, or data
  write path.

### Fixed

- **Every error envelope now sets the MCP `isError: true` protocol flag (D3, the fleet's
  most widespread violation).** A returned dict can never set it, so every `success:false`
  envelope was delivered to the model as a *successful* call — a client branching on
  `isError`, as the protocol tells it to, saw nothing wrong. All 32 gate failures were this
  one bug. Fixed at the single envelope-construction chokepoint: `run_mcp_tool` now returns
  `ToolResult(structured_content=envelope, is_error=True)` on the error path (never a bare
  dict; never a `raise`, which would discard the structured envelope), and the three
  argument-binding error builders in the middleware set `is_error=True` too.
- **`search_terms` now ranks an exact primary-label / exact-synonym match on page 1 (D1).**
  BM25 document-length normalisation buried the exact term (e.g. HP:0001250 "Seizure", with
  many synonyms and a long definition) below its shorter, more-specific children; an agent
  taking the top hit annotated a proband with an over-specific/wrong HPO term. Both search
  paths now boost an exact `primary`/`exact_synonym` match above partial ones (relevance
  order preserved within each tier). "Seizure" now ranks #1 of 343.
- **Resolver candidates carry their `name` (D2).** `resolve_term` returned `ambiguous_query`
  / `not_found` candidates as bare HP ids with no label, at every response mode — forcing N
  extra `get_term` round trips to disambiguate. Candidates now carry `{hpo_id, name}`; the
  label is a trusted, DB-sourced provenance string (the same source every other tool
  surfaces `name` from) and is still code-point-scrubbed, so no injection vector is
  reintroduced.
- **`get_diseases_for_gene` now carries `disease_name` (D3/#3).** It returned bare disease
  CURIEs in every mode; the name is now LEFT-JOINed from the HPOA disease table.
- **Malformed `disease_id` / `gene` errors carry `allowed_values` and `hint` (D4/#4),** so
  the model learns what a valid value looks like without a capabilities round trip.
- **`resolve_term`'s obsolete-id documentation now matches its behaviour (D5):** an obsolete
  HP id resolves with `success:true`, `obsolete:true`, and its successor in `replaced_by`
  (the description previously promised `not_found`).
- **`map_cross_ontology` no longer silently zeroes on an unrecognised `prefixes`/`fields`
  value (PR #29 review).** An unknown prefix returned `mappings:{}` with `success:true`
  (a silent-empty), AND the filter uppercased the value while the DB stores mixed-case
  prefixes (`Fyler`, `ICD-10`) — so even a valid `prefixes=['Fyler']` matched nothing. Both
  `prefixes` and `fields` are now validated against the data-derived vocabulary and rejected
  with `invalid_input` (naming the valid values); a known prefix is canonicalised
  case-insensitively to its actual DB case, never uppercased. The same field-projection guard
  applies to `get_term`.
- **`resolve_xref` no longer fabricates a cross-ontology mapping from a foreign namespace
  (PR #29 review).** It matched only the object id and ignored the namespace, so
  `resolve_xref('__NONSENSE__:C0036572')` returned the real `UMLS:C0036572` term. A CURIE is
  now matched *within* its namespace; an unknown namespace is rejected with `invalid_input`,
  and `resolve_term`'s xref-resolution step no longer resolves a foreign-namespace CURIE.

### Changed

- Re-vendored the behaviour conformance gate from genefoundry-router `56db958`
  (`docs/conformance/behaviour.py` blob `c69801687`) so live MCP contract checks
  treat not-found example probes as inconclusive and keep empty auxiliary objects from hiding counted rows.

- **`error_code` is now the closed Response-Envelope v1 enum** (`invalid_input`, `not_found`,
  `ambiguous_query`, `upstream_unavailable`, `rate_limited`, `internal`). `data_unavailable`
  → `upstream_unavailable`, `internal_error` → `internal`, and the untrusted-text ceiling
  breach → `internal`. `McpToolError` is typed to the enum and its code is re-checked at
  runtime (severed to `internal` if off-contract). Capabilities/discovery prose updated to
  match.
- **`outputSchema` is suppressed on every tool** (`output_schema=None`) and
  `FastMCP(dereference_schemas=False)` — the discovery surface drops ~40% with no loss of
  `structuredContent` (every tool returns a dict envelope). `outputSchema` is optional in
  MCP and no model reads it.

### Added

- Vendored the Behaviour Conformance v1 gate (`tests/conformance/behaviour.py` +
  `test_behaviour_v1.py`, byte-identical from router `feat/mcp-contract-hardening-v1` at
  `791363c`) and wired the "Run behaviour probe" step into
  `.github/workflows/conformance.yml`. `tests/conformance/` is exempt from the per-file line
  budget (vendored files must stay byte-identical).

## [0.3.6] - 2026-07-14

### Changed

- **The NPM deployment pulls the released image instead of building from source.**
  `docker/docker-compose.npm.yml` carried `build:`, so a deploy rebuilt the image on the
  server even though CI had already published an attested, digest-addressable image to
  GHCR. It now requires `HPO_LINK_IMAGE` pinned to a digest and fails closed when it is
  unset. Nothing else in the overlay changed: `container_name`, the Compose project name,
  the healthcheck (including the long first-boot `start_period`), networks and volumes are
  all preserved, so the deployed topology and the persisted HPO SQLite database are
  untouched.

## [0.3.5] - 2026-07-13

### Fixed

- **Signed release evidence now states the data contract this service actually declares.**
  The reusable release workflow hardcoded `--contract data-independent` and a fixed
  `data_requirements: {"mode":"none"}`, so every published manifest claimed the image binds
  to no data at all — while `container-release.json` declares `data-bound` /
  `external-reference` against the immutable HPO database bundle (`db-v2026-06-23`,
  `sha256:d677a96efd8c274045241934c33b25dfb6fc9a6414c27bed7ae3334d05d4c9f6`). Because the
  evidence assembler returns early for a data-independent contract, the strongest assertion
  in the chain — that the definition evidence binds to the exact pinned artifact — was
  silently skipped. Re-pinning the container-release standard to
  `86b11f7ed062ed84dfddcbd309e34da88f3dae5b` sources the contract and the exact data
  identity from `container-release.json`, so the manifest states the real binding and the
  assertion runs. The v0.3.4 image and its attestations are sound; only its evidence
  understated the binding, and regenerating that evidence requires this patch re-release.

## [0.3.4] - 2026-07-13

### Fixed

- Re-pin the reusable container CI and container release callers to the
  corrected GeneFoundry router release standard
  (`58d011d9c72efe90337244342fdec703f2b5b4b9`), which repairs seven latent
  defects in the previously pinned revision that prevented the container
  release workflow from completing. Research use only.

## [0.3.3] - 2026-07-13

### Added

- Adopt the GeneFoundry router container-release standard with SHA-pinned
  reusable container CI/release callers, digest-only production image
  configuration, code-only Docker context controls, and complete OCI image
  labels.

## [0.3.2] - 2026-07-11

### Security (defense in depth)

- Guard FastMCP-core not-found reflection: the caller's own requested tool name,
  resource URI, and prompt name can no longer reflect caller-supplied prose (or
  control/zero-width/bidi/NUL code points) into any caller-visible error frame or
  server log. Adds a protocol-handler backstop (unknown-tool return path + unknown
  prompt `prompts/get`, which FastMCP core echoed as `Unknown prompt: '<name>'`) and
  extends the log-scrub filter to the `mcp.shared.session` request-validation records
  (root logger) that echoed a malformed/forbidden resource URI. Caller-visible
  responses were already fixed; this closes the residual prompt-name caller echo and
  the request-validation log leak. Research use only.

## [0.3.1] - 2026-07-11

### Security (defense in depth)

- Caller-visible error messages and structured fields are built from fixed/validated
  values (no exception/upstream prose) and sanitized of control/zero-width/bidi/NUL
  code points; the local DB path, decode failures, unknown tool names, and unknown
  resource URIs are no longer echoed or logged raw. Research use only.

## [0.3.0] - 2026-07-11

### Changed (BREAKING)

- **Response-Envelope Standard v1.1 untrusted-content fencing:** every externally
  sourced HPO free-text field now emits a typed `untrusted_text` object (`kind`,
  `text`, `provenance`, `raw_sha256`) instead of a bare string, so hosts can never
  confuse retrieved HPO ontology prose with instructions. Fenced surfaces:
  `get_term` `/definition` and `/comments/*`, and `search_terms`
  `/results/*/definition` and `/results/*/definition_snippet`. Clients reading
  these fields as plain strings (or a `comments` list of strings) must update to
  read `.text`. Defense in depth; research use only, not clinical decision support.

### Added

- `limit_exceeded` error code: exceeding a v1.1 untrusted-object/byte ceiling now
  returns an explicit typed limit error in the envelope (never a silent omission or
  a generic `internal_error`).

## [0.2.0] - 2026-07-10

### Security

- Enforce exact configurable Host and Origin allowlists across every HTTP
  route, with safe loopback defaults, wildcard rejection, explicit production
  proxy hosts, and native FastMCP protection in depth. FastMCP is upgraded to
  3.4.4 while preserving structured argument-validation error envelopes.

### Changed (BREAKING)

- Host and Origin admission is now default-deny outside the configured
  loopback values. Non-loopback and reverse-proxy deployments must list their
  exact public names in `HPO_LINK_ALLOWED_HOSTS` and browser origins, when
  used, in `HPO_LINK_ALLOWED_ORIGINS`.

## [0.1.4] - 2026-07-10

### Security

- Harden HPO source and prebuilt database acquisition with exact-host validated
  redirects, measured configurable bounds, release-bound manifests, strict
  SHA-256 and size verification, bounded decompression, SQLite validation, and
  atomic preservation of the previous database on failure.

## [0.1.3] - 2026-07-07

### Security

- **CORS credentials disabled on the unauthenticated boundary:** `allow_credentials`
  is now `False` (the backend holds no cookies/session), and a startup guard refuses
  to boot with the `allow_credentials=True` + wildcard-origin footgun.
- **No paths/URLs in log values:** the refresh, ingest builder, downloader, and
  service-adapter log events now emit the file basename / a stable identifier only
  (never the absolute filesystem path or the source URL), closing a
  deployment-layout info-leak surface.
- **`git_sha` is `None`, not the literal `"unknown"`, when unresolved:** `/health`
  and the `get_diagnostics` tool now surface a machine-readable null instead of a
  placeholder string when neither the env stamp nor `.git` resolves the commit.
- Adopt the GeneFoundry Container & Deployment Hardening Standard v1: digest-pinned
  base image, `.dockerignore`, read-only rootfs + tmpfs scratch + writable data
  volume, `cap_drop: ALL`, `no-new-privileges`, `init`, mem/cpu/pids limits on the
  base compose, a new expose-only `docker-compose.prod.yml`, and a CI container
  scan + SBOM workflow (Trivy). Also fetch the HPO OBO release over `https://`
  (scheme only; no checksum infra changes).

### Token-efficiency pass

- **Tiered `_meta` by `response_mode` (token tax):** the per-call `_meta` block is
  now sized to the requested verbosity instead of repeating everything on every
  call. `minimal` returns only `{tool, request_id}`; `compact` (default) keeps
  `next_commands` (workflow guidance) and `capabilities_version` (the warm-client
  cache key) but drops the `elapsed_ms` echo; `standard`/`full` add `elapsed_ms`.
  The universal `next_commands` invariant now holds for `compact` and richer;
  `minimal` is the explicit opt-out (still recorded server-side / via diagnostics).
- **Deduped `map_cross_ontology` targets:** multiple rows for the same target id
  (an OBO xref plus an SSSOM mapping, or two predicates) collapse into **one entry
  per `object_id`** carrying the strongest `predicate`/`origin` and a `predicates`
  list (only when >1) — mirroring the `resolve_xref` fix. The wasteful
  `source: null` of OBO xrefs is dropped. Fewer tokens, same information.
- **Cross-reference target labels:** cross-references now carry the target term's
  human-readable `name` when known (from the SSSOM `object_label`, persisted in a
  new `xref.object_label` column; schema v2). So `map_cross_ontology` /
  `get_disease.xrefs` answer "what *is* OMIM:182212" without a follow-up call;
  OBO-only targets simply omit `name`. The repository reads the column tolerantly,
  so an index built before v2 keeps working (label absent, no crash).
- **Value-vs-name errors disambiguated:** a wrong **type** on a known argument (e.g.
  `prefixes="OMIM"` instead of `["OMIM"]`) now reports the expected type with a
  concrete example (`expects an array, e.g. ["OMIM", "ORPHA"]`) and carries the
  shape in `allowed_values` — no longer dumping the list of valid argument *names*
  (which is reserved for genuinely unknown arguments).
- **`error_rate` noise suppressed:** `get_diagnostics.runtime.error_rate` is
  withheld (`null`) until the sample is meaningful (≥20 requests); raw
  `requests`/`errors` counts are always reported. A single early failure no longer
  reads as an alarming ratio.
- **Acronym resolution (verified + locked):** clinical acronyms that live as HPO
  synonyms resolve via the exact-synonym path regardless of case;
  regression coverage now guards the case-insensitive acronym path.

### Added

- **`_meta.unsafe_for_clinical_use` on every tool response:** every `_meta` block
  now carries `unsafe_for_clinical_use: true` — on both the success and the error
  path, at every `response_mode` including `minimal` (a universal invariant with no
  opt-out, unlike `next_commands`/`capabilities_version`/`elapsed_ms`). Purely
  additive to the response envelope: no restructuring, no version bump. Implements
  the fleet-wide Response-Envelope Standard v1 disclaimer decision (2026-07-03).
- **Acronym / fuzzy resolution:** `hpo_resolve_term` now falls back to a
  conservative FTS match (`match_type: "fuzzy"`) for a near-miss or acronym-like
  label with no exact id/xref/label match. It resolves only a clear single winner
  (absolute score floor + dominance over the runner-up); a near-tie returns
  `ambiguous_query` with candidates, and anything weaker returns `not_found` with
  suggestions. `hpo_get_term` stays strict (non-fuzzy) so record retrieval never
  silently guesses.
- **Batch tools:** resolve and get batch variants resolve/fetch up to 50 items in
  one round trip with **partial success** — each item returns its record or its own
  `ok=false`/`error_code`/`message`, and the call never fails wholesale (an
  over-cap call returns a single `invalid_input`).
- **Deploy-freshness guard:** `scripts/check_deployed_freshness.py` plus
  `make verify-deploy URL=<server>/diagnostics` fail a deploy whose live
  `build.git_sha` does not match local HEAD — the recurrence guard against
  shipping a green local tree whose fixes never reached the container.
- Regression coverage for the `ambiguous_query` path (a label shared by two
  distinct HPO terms), end-to-end through the facade envelope.

### Fixed

- **Output-schema leak (P0):** `hpo_get_term.xrefs` and
  `hpo_map_cross_ontology.mappings` are grouped-by-prefix objects but were
  declared as `array` in their `output_schema`, so FastMCP rejected the tool's
  own valid output and surfaced a raw `{...} is not of type 'array'` string
  instead of an envelope. Schemas now declare the grouped-object shape. A new
  `tests/unit/test_output_schemas.py` round-trips every tool's real output (all
  response modes + error cases) through its declared `output_schema`, so this
  class of drift fails CI.
- `hpo_resolve_xref.total` reported only the returned page size (never the full
  match count), so it could silently truncate without setting `truncated`; it now
  uses a true distinct-term count.
- **`hpo_resolve_xref` row/total mismatch:** a term reachable via several mapping
  rows for the same external id was returned once per row, so `returned` could
  exceed the distinct-term `total` and break a client paging off `total`. The
  reverse lookup now collapses to **one row per distinct HP term** (keeping its
  strongest predicate), so `returned <= total` always holds and offset-paging
  advances by whole terms.
- **`get_server_capabilities` missing `_meta.next_commands`:** the discovery root
  omitted `next_commands`, contradicting both the universal `_meta` invariant and
  its own `per_call_meta` contract (which lists `next_commands` as guaranteed). It
  now chains into the canonical `hpo_resolve_term` → record workflow plus a
  `get_diagnostics` freshness check.

### Changed

- **Documented batch cap:** `capabilities.limits` now advertises
  `max_batch_items` (50) alongside the search/closure/xref limits, sourced from a
  single `constants.MAX_BATCH_ITEMS` shared by the batch tools and the discovery
  surface — previously the cap was discoverable only by tripping it.

### Added

- **Forward pagination (P2):** `hpo_search_terms`, `hpo_get_term_ancestors`,
  `hpo_get_term_descendants`, and `hpo_resolve_xref` accept `offset=` and return
  `offset` + `next_offset`; when truncated, `_meta.next_commands` includes a
  ready-to-call forward-page step that advances `offset` without re-sending rows
  (alongside the existing widen step).
- **`capabilities_version` (P2):** a content hash of the discovery contract is
  echoed in every `_meta` (and in `get_server_capabilities`); a warm client diffs
  it to skip re-fetching capabilities while unchanged.
- **Sparse fieldsets (P2):** `hpo_get_term` and `hpo_map_cross_ontology` accept
  `fields=[...]` (top-level keys, or dotted into a group e.g. `xrefs.OMIM`);
  identity anchors are always returned.
- **Runtime metrics (P3):** `get_diagnostics` now returns a `runtime` block with
  request/error counts and latency percentiles (p50/p95/p99) from an in-process
  collector.

### Changed

- **Slimmer `hpo_search_terms` (P1):** compact (default) now returns
  `hp_id + name + score + definition_snippet` (≤140 chars); the full definition
  is reserved for `standard`/`full`, cutting tokens on the broadest-fan-out tool.
- **Answer-embedding `not_found` (P1):** a free-text label miss now attaches the
  closest search hits as `candidates` and chains `_meta.next_commands` straight to
  `hpo_get_term` on the top hit, instead of merely routing back to the search tool.

## [0.1.2] - 2026-07-03

### Fixed

- **MCP `serverInfo.version` advertises the package version, not FastMCP's.** The
  FastMCP facade was constructed without a `version=` argument, so an `initialize`
  handshake reported the FastMCP framework version (e.g. `3.4.2`) as
  `serverInfo.version` instead of the `hpo-link` package version. The facade now
  passes `version=__version__`, matching what `/health` already reports.
- **Single-source versioning.** `hpo_link.__version__` was a second hardcoded
  literal that had drifted below `pyproject.toml` (`0.1.0` vs `0.1.1`). It is now
  derived from the installed distribution metadata
  (`importlib.metadata.version`), so `pyproject.toml [project].version` is the one
  source of truth and `__version__`, the installed metadata, `/health`,
  `get_diagnostics`, and MCP `serverInfo` can no longer disagree. A new
  `tests/unit/test_version_single_source.py` guard locks the invariant.

## [0.1.0] - 2026-06-16

### Added

- Initial release of `hpo-link`, an MCP + REST server grounding phenotype work
  in the Human Phenotype Ontology (HPO).
- **Data plane:** conditional-GET downloader (ETag / Last-Modified) for the
  HPO OBO (`hp.json`) and HPOA (`phenotype.hpoa`) files via OBO PURLs and HPO
  GitHub releases; `fcntl` build lock; HPO JSON + HPOA parser with transitive
  `is_a` closure and top-grouping derivation; atomic SQLite builder
  (temp + `os.replace`) with a `meta` provenance table; `hpo-link-data`
  CLI (`build` / `refresh` / `status`).
- **Database:** terms, labels, synonyms, definitions, `is_a` closure, top
  groupings, and a cross-reference table with provenance and mapping predicate,
  plus HPOA gene↔phenotype and disease↔phenotype annotation tables, plus
  deprecated / `replaced_by` handling.
- **MCP plane:** 17 read-only tools — `get_server_capabilities`,
  `get_diagnostics`, `hpo_resolve_term`, `hpo_search_terms`, `hpo_get_term`,
  `hpo_get_term_ancestors`, `hpo_get_term_descendants`, `hpo_get_term_parents`,
  `hpo_get_term_children`, `hpo_resolve_xref`, `hpo_map_cross_ontology`,
  `hpo_get_phenotypes_for_gene`, `hpo_get_genes_for_phenotype`,
  `hpo_get_phenotypes_for_disease`, `hpo_get_diseases_for_phenotype`,
  `hpo_get_genes_for_disease`, `hpo_get_diseases_for_gene` — each with
  `output_schema`, `READ_ONLY_OPEN_WORLD` annotations, `response_mode`, and
  `_meta.next_commands`. 7-code structured error taxonomy returned via the
  envelope; `hpo://` discovery resources.
- **Server:** FastAPI + uvicorn unified server (`/health` + `/mcp`) and a stdio
  entry point (`mcp_server.py`) for Claude Desktop.
- Docs, Docker, CI workflow (`.github/workflows/ci.yml`), Makefile, and a
  `make ci-local` gate (ruff format/lint, 500-line budget, mypy strict, pytest
  with ≥80% coverage).
