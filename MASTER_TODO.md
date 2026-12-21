# HomePilot master checklist
- [x] GitHub access and existing README verified
- [x] Commit and test read-only Tuya provider (8 mocked unit tests passed; source blobs verified)
- [x] Correct regional endpoints and add connection diagnostics
- [ ] Verify Grid Connect OEM account linking and free API entitlements (requires owner-authorized Tuya project and linked UID)
- [ ] Discover actual linked devices and read status (mocked tests only)
- [ ] Secure authenticated remote MCP transport and free hosting
- [ ] Explicitly authorized device control with capability validation
- [ ] Tapo, WiZ and Google Home adapters

No live device access or paid resources provisioned. Direct Git clone unavailable in test sandbox; exact source reconstructed from connector reads and verified via Git blob hashes. Live Grid Connect compatibility is unverified.

- [x] Guided CLI setup and staged readiness diagnostics committed
- [x] Six additional mocked regression cases authored
- [x] Execute new regression suite
- [ ] Validate live account linking

- [x] Mobile-first Flask dashboard and authenticated read-only endpoints committed
- [x] Server-only credentials, fail-closed owner authentication and free entitlement gate
- [x] Four dashboard regression tests authored
- [x] Execute full suite including dashboard tests
- [x] Verify Vercel Hobby account eligibility
- [x] Verify production deployment READY and aliases
- [ ] Verify live HTTP owner authentication after Google OAuth configuration

## Validation and deployment checkpoint
- [x] Add GitHub Actions regression workflow for public repository with read-only permissions and no secrets.
- [x] Confirm completed CI results: runs 48777270592 and 48777299502 succeeded; latest job logs show 18/18 tests passed.
- [x] Authenticated Vercel user billing reports active Hobby plan; HomePilot project created with Flask framework and preview deployments disabled.
Local Flask installation failed (no available package index); GitHub clone also failed DNS. Production deployment dpl_BMkdkfhg3wN3BYfRSmTcDMWKG8hW READY at commit 7d4fd35; canonical alias https://homepilot-lovat.vercel.app; Vercel authentication enabled, no error/fatal runtime logs returned in 30-minute scan. Live HTTP security not independently verified; no share links created. Owner password and Tuya credentials remain unset; application fails closed.

## Google OIDC milestone
- [x] Replace Basic password with Google OIDC, PKCE, verified owner email, secure signed cookies and CSRF-protected logout.
- [x] Add five production environment variables (canonical URL set; actual OAuth credentials, session secret and owner email unset).
- [x] Expand regression suite to 25 tests; execution pending.
- [ ] Confirm CI passes before production release.
- [ ] Owner creates Google OAuth web client and configures exact redirect URI https://homepilot-lovat.vercel.app/auth/callback; securely fills credentials and authorized email.
- [ ] Verify real Google sign-in, wrong-account rejection and logout on production.
Legacy password variable is unused by new code; do not enable device writes. No paid resources provisioned.

## First-login ownership
- [x] Dedicated HomePilot Neon Free project created; singleton owner schema initialized.
- [x] Atomic owner claim bound to Google subject, one-time bootstrap token, pending-session expiry and CSRF protection implemented.
- [x] Dashboard regression coverage adapted to persistent owner checks.
- [ ] Verify expanded CI results and add database claim concurrency coverage.
- [ ] Configure restricted database connection, bootstrap token and session signing key securely in Vercel.
- [ ] Complete Google OAuth client registration and verify production sign-in readiness.
No owner has been claimed. Do not notify readiness until all prerequisites verified. No paid resources or device resets.

## Auth0 Google migration — 2026-12-11
- [x] Migrate OIDC to configured Auth0 tenant, Google connection, PKCE and verified issuer/subject; preserve atomic bootstrap and local CSRF logout. No existing owner records are migrated automatically.
- [x] Adapt dashboard tests and add wrong issuer, non-Google identity, missing ID token and invalid configuration cases.
- [ ] Confirm CI, configure AUTH0_ISSUER (HTTPS tenant URL with trailing slash), AUTH0_CLIENT_ID and AUTH0_CLIENT_SECRET securely on production; direct Google client credentials no longer used.
- [ ] Owner enables Google connection on HomePilot in Auth0; verify provider configuration and canonical callback.
- [ ] Verify restricted database credentials, concurrency, bootstrap and session key; production readiness and owner-only first sign-in. No owner claim performed.

### Auth0 validation checkpoint — 2026-12-11
- [x] Regression run 48811510617 passed for commit 99f4d8c; Vercel production deployment dpl_CY3L9CzJRw7M3uY9jAWuazHiCxL8 READY at the same commit.
- [x] Auth0 HomePilot callback and logout URLs verified; owner reports Google connection enabled. Membership not independently exposed by connector.
- [ ] Shared Google connection uses Auth0 development keys (owner dashboard evidence); production Google provider credentials require owner-managed configuration without disrupting existing applications.
- [ ] Vercel production inventory lacks AUTH0_ISSUER, AUTH0_CLIENT_ID, AUTH0_CLIENT_SECRET, DATABASE_URL and OWNER_BOOTSTRAP_TOKEN. AUTH_SECRET exists but validity unverified. Obtain credentials via secure owner configuration; do not expose in chat or source.
- [x] Scheduled HomePilot development instructions updated for Auth0 architecture. First sign-in remains blocked; no owner claim performed.

### Restricted production database checkpoint — 2026-12-11
- [x] Verified existing HomePilot Neon organization is Free; created dedicated non-admin homepilot_runtime role with SELECT and INSERT on singleton owner table. Runtime probe verified UPDATE, DELETE and TRUNCATE denied; owner count remains zero.
- [x] Provisioned production-only sensitive DATABASE_URL using restricted runtime role; configured HomePilot AUTH0_CLIENT_ID from verified registration without disclosing secrets.
- [ ] Owner configures AUTH0_ISSUER, AUTH0_CLIENT_SECRET, OWNER_BOOTSTRAP_TOKEN and verifies AUTH_SECRET securely. Shared Google connection production keys still require owner-controlled configuration; do not alter other applications.
- [ ] Verify production environment, redeploy coherent configuration milestone and test first-login readiness without claiming owner. Database concurrency test still pending.

### First-login configuration checkpoint — 2026-12-11
- [x] Configured production AUTH0_ISSUER and AUTH0_CLIENT_SECRET, replaced undersized AUTH_SECRET with a cryptographically random signing key, and generated OWNER_BOOTSTRAP_TOKEN (encrypted, accessible in the owner's Vercel dashboard only). Prior missing-variable entries are historical and superseded.
- [x] Added isolated PostgreSQL CI concurrency test for the real singleton owner claim: eight contenders, exactly one winner, wrong token and subsequent claim rejection. Updated example configuration to Auth0. No production owner writes.
- [ ] Verify new regression run (including concurrency test), canonical deployment and runtime authentication redirect. Shared Google connection still uses Auth0 development keys per owner dashboard evidence; production provider credentials require owner-managed Google configuration. No owner claimed. No paid resources or new persistent environments.

### HomePilot design and sign-in recovery — 2026-12-12
- [x] Auth0 application logs confirm successful Google login and authorization code exchange; development-key warning is not the immediate failure. Root cause of subsequent HomePilot callback exception remains unverified.
- [x] CI run 48817828175 passed all 31 tests including real database concurrency; canonical deployment dpl_Hp4Kd9KvU4idc5JPWcpVFrRYbCpT READY.
- [x] Implement common responsive HomePilot design system across login, first-owner setup, dashboard and callback error states; maintain all owner safeguards and read-only controls.
- [x] Add explicit OIDC nonce, stage-specific redacted callback diagnostics and four additional regression cases. No shared Auth0 changes, no owner claim.
- [ ] Verify CI, canonical production deployment, visual appearance and actual owner retry. Diagnose HP-TOKEN or HP-STORAGE if callback fails; do not claim resolution without live evidence.

### HP-TOKEN recovery — 2026-12-12
- [x] Production owner retry at 02:24 AWST confirmed HP-TOKEN, exception masked as other. CI 48835600702 passed and deployment dpl_4HsUU9UbarbTSKKNBHD39yiZphMR READY at d8fd6b8, but live authentication failed.
- [x] Preserve Authlib validation and fail-closed checks; accept mapping claim objects and log sanitized exception class identifiers only, with regression cases for redaction and unexpected response types.
- [ ] Validate CI and production deployment; identify actual token exception from live evidence. Root cause not yet confirmed; do not claim first-login readiness. Shared Google production keys remain outstanding.

### Priority 1 signing-key recovery
- [x] Owner retry 02:40 AWST reproduced InvalidKeyIdError on production 4b9eaf0. Auth0 HomePilot callback and code grant configuration verified.
- [x] Replace implicit key selection with explicit RS256 verification against a fresh issuer-bound JWKS, retaining Authlib state, PKCE and OIDC claim validation. Add signed-token regression coverage. No shared settings changed.
- [ ] Verify CI, production and owner retry. Non-RS256 tokens or absent issuer keys remain rejected; if encountered, confirm HomePilot-specific signing configuration with owner. Google production provider keys still outstanding.

### First-login readiness hardening
- [x] CI run 48853018379 passed 45 tests, including signed-token cases; canonical production dpl_5nJb2LNtQvrBmBj8KHqB7M1K5JgK READY at 3713048. Production inventory confirms all required variable names present; values not retrieved. No newer callback error observed in the checked window; live owner sign-in remains unverified.
- [x] Fail closed before first-owner registration if the bootstrap secret is missing or undersized, without blocking an existing owner. Add real Authlib registration, signed callback, PKCE and state replay regression coverage.
- [ ] Validate this batch in CI and production. Owner retry and production Google provider credentials remain outstanding; do not claim readiness or bind an owner on behalf of the user.

### Priority 1 confidential-client signing compatibility
- [x] CI 48853432619 succeeded and production dpl_8vgLKSgKFqjnaTq3zuLaAW8iQxHM READY at d702e27. Owner retry 03:00 AWST still failed InvalidTokenError; algorithm mismatch is a plausible cause, not yet independently confirmed. Auth0 application signing configuration is not exposed by available admin tools.
- [x] Implement separate RS256 tenant JWKS and HS256 confidential-client secret signature verification paths for authorization-code ID tokens only. Never retry a signature under another algorithm; reject unsigned, unsupported, unknown-key and wrong-secret tokens. Preserve issuer, audience, nonce, expiry and owner checks. Add eight regression cases.
- [ ] Verify CI and canonical deployment; live owner sign-in remains unverified. Prefer Auth0 application-specific RS256 configuration and owner-managed production Google provider credentials. Do not change shared connections or claim owner identity.

### Signing regression recovery — 03:23 AWST
- [x] CI 48853773485 ran 56 tests with one error: PyJWT rejected the adversarial JWK-shaped HMAC key during test token construction, before the application verifier was exercised. All other cases including legitimate HS256 and singleton concurrency passed.
- [x] Construct the malicious test token independently using standard-library HMAC so the actual verifier must reject it; no production validation weakened.
- [ ] Verify replacement CI and production. Vercel automatically published 0315507 despite failing GitHub CI; READY alone is not a validation gate. No new callback observed after that release. Shared Google production credentials and live owner verification remain outstanding.

### Validated production release gate — 2026-12-12
- [x] Replacement regression run 48857801629 succeeded; canonical production dpl_EfThbJf3WbmR8gUJYKcfr2Phijdk READY at 1c544d0.
- [x] Add repository Vercel Git deployment opt-out to prevent automatic publication of unvalidated pushes. Explicit production deployment must use the exact main SHA after successful Regression workflow, with no preview or staging.
- [ ] Confirm opt-out takes effect, validate this commit, and verify exact-SHA manual production deployment. If automatic publication persists, stop further source releases until the project-level gate is resolved.
- [ ] Owner-managed production Google credentials and live authentication remain outstanding. No owner claim or shared Auth0 changes.

### HP-01 manual release and HP-03 independent read-only batch — 2026-12-13 AWST
- [x] Canonical production exact-SHA manual release validated at 1ae468b (Regression 49015895291, 56/56 passed; deployment dpl_7djUhc9uf8gnRTT7Ktmfmdk4ajP3 READY). No automatic deployment was observed for that SHA before manual release. README reconciled to Auth0. Project Ignored Build Step update accepted but effective saved value is not exposed; retain repository Git opt-out and require exact-SHA passing CI before every explicit release.
- [x] Implement owner-only, entitlement-gated read-only device detail page/API; reuse one provider connection for scoped status and capabilities, project allowed fields and redact errors. Add focused provider and dashboard regressions.
- [ ] Verify this batch's exact-SHA CI, explicit canonical production release, runtime smoke, and owner-led live login. No production owner claim or device writes.
- [ ] Real Grid Connect account linking and free entitlement remain unverified; owner-managed Google provider credentials remain outstanding. Follow issue #1 for dependency order.

### HP-03 shared provider boundary — 2026-12-16 AWST
- [x] Prior functional release 8e5eb96 verified: Regression 49016150838 success (64/64), canonical deployment dpl_BZWm4877tMtafar9QjiysPnaukaW READY. Two previous exact-SHA manual releases succeeded with no automatic deployment observed before CI completion; project setting readback remains unavailable.
- [x] Enforce confirmed free entitlement across all public device reads, including local MCP. Share filtered status/capability parsing and redact provider exceptions; retain the explicitly authorized guided setup check and add local read-only device details tool. Add mocked regressions for all read entrypoints and malformed provider responses.
- [ ] Verify new exact-SHA CI, absence of unintended deployments, explicit production release and runtime smoke. Live owner sign-in, actual free Grid Connect access and owner-authorized remote MCP configuration remain outstanding.

### HP-04 independent remote MCP foundation — 2026-12-16 AWST
- [x] Prior release 5c6db47 confirmed READY at canonical production, Regression 49757613346 successful; checked-in Git deployment opt-out retained. Previous live owner and provider acceptance remains blocked.
- [x] Implement opt-in stateless JSON remote MCP transport with dedicated hashed bearer credential, exact registered-owner binding, origin/host checks, read-only allowlist, entitlement reuse, safe failures and focused tests. No remote credential configured or owner claim performed.
- [ ] Verify exact-SHA regression CI and production release; verify remote endpoint disabled in production, then owner-led authorization and live read-only client interoperability after HP-02/03 acceptance. No device writes or paid resources.

### Batch 1 — independent shared provider safety — 2026-12-19 AWST
- [x] Reconfirmed exact previous main 4890b07, successful Regression 49795651116, READY production dpl_3BWBtcMD4Zwf4bNxHMh4zqiQdYEz and independently matching canonical alias. Repository automatic Git deployments disabled; project-level effective setting remains unexposed.
- [x] Fix proven signed-header redirect forwarding in Tuya read transport: reject all redirect responses, retain GET-only requests and redacted failures; bound response bytes (4 MiB) and reject non-finite JSON. Share strict identifier validation across owner dashboard, local provider reads and remote MCP; reject malformed/ambiguous linked inventories before reading scoped device routes, project only scalar inventory display fields. No new provider or control operation.
- [x] Reproduced redirect following across 301/302/303/307/308 and nested metadata exposure against original source with loopback-only synthetic credentials; both corrected. Seven new provider tests, existing dashboard/remote rejection cases extended; 29/29 actual Python 3.12.16 provider/setup tests passed, Python compile of web/MCP routes/tests passed. First candidate exact-SHA Regression 50415390552 passed 84/84, including web/MCP and real PostgreSQL concurrency. CI emitted a ResourceWarning for rejected HTTPError responses; added explicit close and targeted regression before any build/deployment. Corrective full CI remains mandatory; local web dependencies unavailable. No live credentials, device access, writes or paid resources.
- [x] Corrective exact SHA 84e372fa82c623d63e34a38f0fffe983ba8c9cb5 passed Regression 50415610819, 85/85, including the response-close regression and no ResourceWarning. No automatic production deployment observed before or during either candidate CI; only final SHA explicitly deployed. Production dpl_2MbRiyg5i9mKRqKgdvSd79QquHju READY; canonical homepilot-lovat.vercel.app independently mapped to exact deployment. Browser visibly confirmed login page and expected owner-required /api/devices and disabled /mcp responses; numeric HTTP status/headers not independently observable, direct curl timed out. Exact-deployment error/fatal runtime logs returned no matches 23:54:14Z–00:09:14Z. No credential, owner, device or paid-resource changes.
- [ ] Follow issue #1 logical batches 2–6 and release-only-after-completion policy. Live owner sign-in, verified free OEM entitlement, remote authorization, controls and adapter acceptance remain open. Project-level ignored-build effective readback still unavailable. Independently actionable next release-control follow-up: align test/build Python runtime (Vercel default 3.12; CI 3.14; build warning about unpinned Python), group with next coherent batch and avoid a duplicate release for documentation.

### 2026-12-19 AWST — independent HP-06 contract / HP-01 runtime parity batch
- [x] Establish internal `ReadOnlyProvider` contract and the existing Tuya adapter; centralize whole-inventory validation (including duplicates unrelated to the requested device), exact linked-ID scope, field projection, entitlement and safe errors. Explicitly no supported-provider selection, new adapters, writes, remote activation or live account changes. Add six fixture-only contract regressions and preserve signed GET transport tests.
- [x] Pin Python 3.12 in `.python-version` and immutable setup-python action; enforce CI minor-version check. Targeted local 35/35 on 3.12.16, exact source [934de4d](https://github.com/bkhynes/HomePilot/commit/934de4dbf4bcd5df899fe2980e1dc7e8c112bedb), [Regression 50416615794](https://github.com/bkhynes/HomePilot/actions/runs/50416615794) 91/91 on Python 3.12.16 including real PostgreSQL singleton concurrency, no ResourceWarning or skips observed. No automatic deployment observed through exact-SHA CI.
- [x] One explicit manual production deploy dpl_gQ7f6fPYLm4LiR1rGNnr9BoXFTJu READY with independently confirmed canonical homepilot-lovat.vercel.app alias. Build log confirms configured ignored-build check executed against Regression and Python 3.12 selected from .python-version; project-setting readback and failed-CI behavior not independently tested. Visible browser smoke: Sign in · HomePilot; /api/devices Owner authentication required; /mcp Remote MCP is not enabled. Browser does not independently expose numeric HTTP status or headers. Exact-deployment error/fatal logs returned no matches 00:02:17Z–00:17:17Z. No owner claim, provider call, device change, credential change, paid resource, or share link.
- [ ] HP-06 live Tapo/WiZ/Google Home adapters remain conditional on legitimate independent access/cost and compatibility evidence; HP-02/03 owner-led login, free entitlement and real linked inventory/status/functions are the next priority. HP-04 explicit remote authorization and HP-05 controls remain gated. Do not build or deploy documentation-only checkpoint; do not repeat completed runtime parity or mocked contract work.

### 2026-12-21 AWST — independent read-boundary / logout correction
- [x] Reproduced unsafe nested property projection, contradictory duplicate JSON keys, exponent overflow and duplicate property identifiers with synthetic fixtures. Tighten shared read projection to finite JSON scalar status values and textual capability schemas (including Tuya's JSON-encoded schema strings); reject malformed or ambiguous property rows rather than exposing arbitrary nested metadata. Exclude malformed Unicode display text. No changes to entitlement, inventory scope, provider selection or read-only operations.
- [x] Correct locally demonstrated non-ASCII logout-CSRF comparison exception and reject ambiguous duplicate form inputs; preserve session and fail closed on malformed requests. No token verification, shared Auth0 configuration or owner claim changes.
- [x] Added four regression cases; before correction the provider regressions failed against original source. Python 3.12.16 local provider/contract/setup suite passed 38/38 and source compiled. Dashboard/OIDC/remote MCP/PostgreSQL regressions require exact-SHA CI (local Flask/Authlib/requests/psycopg dependencies unavailable). No real device access or paid services.
- [ ] Verify full Regression workflow on exact main candidate, ensure no unintended auto-publication, and only then consider a single coherent manual production release. Live repeat/wrong-account login, logout/mobile, production Google credentials, free OEM entitlement/linking, actual device acceptance and explicitly authorized MCP/controls remain gated. Structured non-scalar provider values require a verified safe adapter-specific projection before support.
