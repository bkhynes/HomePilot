# HomePilot master checklist
- [x] GitHub access and existing README verified
- [x] Commit and test read-only Tuya provider (8 mocked unit tests passed; source blobs verified)
- [x] Correct regional endpoints and add connection diagnostics
- [ ] Verify Grid Connect OEM account linking and free API entitlements (requires owner-authorized Tuya project and linked UID)
- [ ] Discover actual linked devices and read status (mocked tests only)
- [ ] Secure authenticated remote MCP transport and free hosting
- [ ] Explicitly authorized device control with capability validation
- [ ] Tapo, WiZ and Google Home adapters

No live access, paid resources or deployment performed. Direct Git clone unavailable in test sandbox; exact source reconstructed from connector reads and verified via Git blob hashes. Live Grid Connect compatibility is unverified.

- [x] Guided CLI setup and staged readiness diagnostics committed
- [x] Six additional mocked regression cases authored
- [ ] Execute new regression suite and validate live account linking

- [x] Mobile-first Flask dashboard and authenticated read-only endpoints committed
- [x] Server-only credentials, fail-closed owner authentication and free entitlement gate
- [x] Four dashboard regression tests authored
- [ ] Execute full suite including dashboard tests
- [ ] Verify actual Vercel Hobby account eligibility and deploy after validation
