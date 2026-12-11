# HomePilot
Home Smart Device Management

Read-only Grid Connect/Tuya integration prototype. Python 3.11+.

## Setup (no device resets)
1. Visit https://platform.tuya.com/ and create a Smart Home cloud project only if free entitlements are available. Do not purchase services.
2. Check Devices > Link App Account for an authorized way to link your existing Grid Connect OEM account. Do not reset or migrate devices if unsupported.
3. Configure TUYA_CLIENT_ID, TUYA_CLIENT_SECRET, TUYA_USER_ID (linked account UID) and TUYA_REGION as environment variables in a secure runtime. Never commit them. Region codes: us, ue, eu, we, cn, in, sg; match the actual project region.
4. Install requirements and run `python homepilot.py` for local stdio MCP. `connection_check` reports configuration/authentication/discovery readiness; `list_devices`, `device_status`, `device_functions` are read-only.
5. Run `python -m unittest -v` for mocked regression tests. No live credentials required.

Official docs: https://developer.tuya.com/en/docs/iot/api-request?id=Ka4a8uuo1j4t4 and https://support.tuya.com/en/help/_detail/Kahgo5wqj4f2y . OEM app authorization and permanent free access are not guaranteed. Hosted MCP and device control are not implemented. See MASTER_TODO.md.

## Guided setup
Run `python setup_wizard.py` to see the guide; `python setup_wizard.py --check --confirm-free` checks live readiness only after you confirm free entitlement. No secrets are collected or saved. OEM linking may require vendor authorization; do not migrate or reset existing devices. Local access is a future fallback requiring legitimate keys and a local runtime.

## Mobile dashboard and Google sign-in
Google OIDC replaces the old owner password. Create a Google Cloud OAuth Web application with exact authorized redirect URI https://homepilot-lovat.vercel.app/auth/callback. Configure consent and test-user access for your own account. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, ALLOWED_EMAIL (owner's verified email), AUTH_SECRET (at least 32 characters, generated securely e.g. python -c "import secrets; print(secrets.token_urlsafe(48))") and AUTH_BASE_URL=https://homepilot-lovat.vercel.app directly in Vercel Production settings. Never commit secrets. The dashboard fails closed until all are configured. Use HTTPS and canonical origin. Google login does not authorize Grid Connect; Tuya credentials remain separate. Keep HOMEPILOT_FREE_CONFIRMED=false until verified. No paid services required for this design. Remote MCP remains separate.
