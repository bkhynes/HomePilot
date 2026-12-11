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

## Mobile dashboard
Install requirements and run `flask --app app run` locally. Owner username is `owner`; set a unique random HOMEPILOT_PASSWORD of at least 24 characters in the server environment. Use HTTPS for remote access; never expose local HTTP publicly. Set Tuya credentials in the server environment only. Confirm free entitlement before setting HOMEPILOT_FREE_CONFIRMED=true. Vercel Hobby supports personal Flask projects within quotas; import this repository only into a verified free Hobby account. No deployment has been performed. Remote MCP remains separate.
