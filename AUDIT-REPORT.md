# Commercial-quality audit — Projects 01 and 02

## Scope
Review of the repository scripts, tests and customer documentation. This is a code/test hardening pass, not a penetration test or production certification.

## Changes in this branch

### Project 01 — Data Cleaner
- Duplicate removal is explicit opt-in; repeated legitimate records are preserved by default.
- Source DataFrame is copied; source files are never modified.
- Row accounting is checked: read = written + rejected + explicitly removed duplicates.
- Formula-like text is neutralised in CSV/XLSX exports.
- Existing output files are protected unless `--overwrite` is supplied.
- Individual tabular outputs use temporary-file replacement.
- Regression tests cover duplicate policy, reconciliation, formula-like values, overwrite behaviour and source immutability.

### Project 02 — Public Website Extractor
- Blocks embedded URL credentials and non-standard ports.
- Checks DNS answers for globally routable addresses before requests.
- Disables automatic redirects and validates redirect targets.
- Restricts pagination to the original hostname.
- Adds response-size, timeout, page-count and redirect limits.
- Preserves repeated records instead of deduplicating on potentially non-unique selected fields.
- Refuses empty extraction/export and protects existing outputs.
- Neutralises formula-like exported text.
- Regression tests cover URL validation, private destinations, cross-domain pagination, empty selectors and export safety.

## Remaining production gates

1. **Network isolation:** DNS checks cannot fully prevent DNS rebinding because the HTTP client performs its own resolution. A hosted service must enforce outbound network policy at the egress proxy/firewall and should use an explicit customer-approved domain allowlist.
2. **Robots and legal scope:** the scraper documents the requirement but does not automatically fetch/enforce robots.txt or interpret website terms. Add an explicit policy module before unattended commercial crawling.
3. **Atomic job bundles:** individual outputs are protected, but multiple files and the summary are not one transaction. A crash can leave a partial job. Production should stage artifacts in a job-specific temporary directory, validate them, then publish a completed manifest/bundle.
4. **Customer-data lifecycle:** these CLI tools do not provide authenticated uploads, tenant isolation, encryption-at-rest configuration, retention/deletion workflows or backup/restore.
5. **Resilience:** retries/backoff, resumable page checkpoints, structured per-page failure records and graceful cancellation are not implemented. A failed scrape fails the run rather than publishing a partial-success report.
6. **Excel compatibility:** test XLSX outputs in target spreadsheet applications and validate Excel row/cell limits for large files.
7. **Operational proof:** run tests and both sample commands in a clean Codespace after checking out this branch. The GitHub file editor cannot execute Python, so passing tests must not be claimed until that run completes.

## Release decision

**Conditional pass for portfolio demonstration; not approved for unattended production processing yet.** The safer defaults and expanded regression coverage improve both projects. Complete the remaining production gates before promising enterprise-grade handling, uptime or security.

## Verification feedback and corrective follow-up

The first Codespaces run exposed a double-escaped email regular expression that rejected every address. This has been corrected to use whitespace-aware matching. The scraper's DNS unit test was also masked by a global test fixture that replaced the DNS validator; the fixture is now scoped only to tests using mocked HTTP responses, allowing the private-address test to exercise the real validator. The live Books to Scrape sample completed three pages and returned 60 records in the user's run.

**Re-run status:** corrective commits have been pushed, but the full suite has not yet been rerun after these fixes. Do not treat the audit as fully verified until the updated suite and cleaner sample report pass in Codespaces.
