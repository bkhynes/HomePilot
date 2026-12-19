# HomePilot
Home Smart Device Management

Read-only Grid Connect/Tuya integration prototype. Python 3.12 (pinned for CI and Vercel; use 3.12 locally).

## Setup (no device resets)
1. Visit https://platform.tuya.com/ and create a Smart Home cloud project only if free entitlements are available. Do not purchase services.
2. Check Devices > Link App Account for an authorized way to link your existing Grid Connect OEM account. Do not reset or migrate devices if unsupported.
3. Configure TUYA_CLIENT_ID, TUYA_CLIENT_SECRET, TUYA_USER_ID (linked account UID) and TUYA_REGION as environment variables in a secure runtime. Never commit them. Region codes: us, ue, eu, we, cn, in, sg; match the actual project region.
4. After verifying free API entitlement, set HOMEPILOT_FREE_CONFIRMED=true in the secure runtime. Install requirements and run `python homepilot.py` for local stdio MCP. `connection_check` reports configuration/authentication/discovery readiness; `list_devices`, `device_status`, `device_functions` and `device_details` are read-only. Every public provider read fails closed until entitlement is explicitly confirmed; the guided CLI check also accepts a one-time explicit --confirm-free flag. The internal read-only provider contract centralizes inventory validation, exact linked-device scope and capability field projection; only the existing Tuya adapter is enabled. Additional providers require separate explicit compatibility validation. Signed Tuya reads reject redirects, cap responses at 4 MiB, and reject malformed or ambiguous linked-device identifiers before scoped reads.
5. Run `python -m unittest -v` for mocked regression tests. No live credentials required.

Official docs: https://developer.tuya.com/en/docs/iot/api-request?id=Ka4a8uuo1j4t4 and https://support.tuya.com/en/help/_detail/Kahgo5wqj4f2y . OEM app authorization and permanent free access are not guaranteed. A disabled-by-default remote MCP foundation is available; live remote acceptance and device control remain outstanding. See MASTER_TODO.md.

## Guided setup
Run `python setup_wizard.py` to see the guide; `python setup_wizard.py --check --confirm-free` checks live readiness only after you confirm free entitlement. No secrets are collected or saved. OEM linking may require vendor authorization; do not migrate or reset existing devices. Local access is a future fallback requiring legitimate keys and a local runtime.

## Mobile dashboard and Google sign-in

The dashboard uses Auth0 Google OIDC with PKCE, issuer-bound identity and persistent singleton ownership. The previous direct Google OAuth and password setup instructions are obsolete. Use the existing HomePilot Auth0 application and its authorized Google connection. The exact callback is https://homepilot-lovat.vercel.app/auth/callback and the canonical application origin is https://homepilot-lovat.vercel.app.

Production configuration is managed securely in the existing Vercel project: AUTH0_ISSUER, AUTH0_CLIENT_ID, AUTH0_CLIENT_SECRET, AUTH_SECRET, AUTH_BASE_URL, DATABASE_URL and OWNER_BOOTSTRAP_TOKEN. Never commit, log or transmit secret values. The restricted database role must be able to read and atomically insert the singleton owner, not modify or delete it. Only the intended owner may complete the first-login bootstrap; subsequent sign-in must match the registered issuer and subject. Do not claim ownership during automated checks. Owner-managed production Google provider credentials remain outstanding; do not modify shared Auth0 connections or other applications.

Google sign-in does not authorize Grid Connect. Keep HOMEPILOT_FREE_CONFIRMED=false until free entitlement is verified, and keep provider credentials separate and server-side. No device resets, migrations or unauthorized writes.

## Development and production releases

Track active dependencies and acceptance gates in [issue #1](https://github.com/bkhynes/HomePilot/issues/1); retain historical evidence in MASTER_TODO.md.

- Complete one coherent dependency-ordered implementation batch before building or deploying. Regression CI runs on main with an isolated PostgreSQL service and no production credentials. Check successful Regression workflow execution for the exact commit SHA before any manual deployment.
- The repository opts out of automatic Git deployments with git.deploymentEnabled=false. A project-level Ignored Build Step has also been requested to skip builds unless the Regression workflow reports success for the commit; its effective behavior is not yet verified.
- Use only the existing HomePilot Vercel production project. No previews, staging, paid resources or duplicate projects. Deploy the validated exact SHA explicitly, verify READY, canonical alias and deployed SHA, then perform non-mutating runtime smoke checks.
- If the gate fails or cannot be verified, do not release application source. A READY deployment or passing mocked tests alone does not establish live owner sign-in or device compatibility.

## Owner-authorized remote MCP (HP-04 foundation)

The existing canonical production `/mcp` endpoint implements stateless Streamable HTTP with JSON responses and only three read-only tools. It is disabled by default. After successful owner bootstrap, live free-entitlement verification and explicit owner approval, configure `HOMEPILOT_MCP_OWNER_SUBJECT` to the exact registered issuer#subject, `HOMEPILOT_MCP_TOKEN_SHA256` to the lowercase SHA-256 digest of a new high-entropy URL-safe bearer token (at least 32 random bytes), and `HOMEPILOT_MCP_ENABLED=true` in the existing secure runtime. Keep the raw token only in the explicitly authorized client's secure credential store; never send it via query parameters or commit it. Rotation or disabling revokes access after configuration deployment. The server checks the singleton owner on every authenticated request, refuses foreign origins, and uses the existing free-entitlement boundary. No browser-cookie authorization, remote owner claim, write tools, sessions, SSE stream or automatic enablement. Remote client compatibility and live linked-device acceptance still require owner-led verification.
