"""Guided read-only account setup; never collects or persists credentials."""
import os
from homepilot import Tuya

def setup_status(entitlement_confirmed: bool=False):
    """Return staged readiness and safe next action, without returning secrets."""
    if not entitlement_confirmed:
        return {"stage":"free_entitlement","next":"Confirm free API access in Tuya portal. Stop if payment is required."}
    try:
        client=Tuya()
    except ValueError:
        return {"stage":"project_configuration","next":"Configure project client ID, secret and matching region in secure runtime."}
    try:
        client.connect()
    except Exception:
        return {"stage":"project_authentication","next":"Check project credentials, region and API entitlement."}
    if not os.environ.get("TUYA_USER_ID","").strip():
        return {"stage":"account_linking","next":"Use authorized OEM account linking if available. Do not reset devices."}
    try:
        devices=client.devices()
    except Exception:
        return {"stage":"discovery_failed","next":"Check account authorization and device API permission."}
    if not devices:
        return {"stage":"no_devices","next":"Verify linked account and OEM compatibility; keep existing pairings."}
    return {"stage":"discovered","device_count":len(devices),"next":"Review read-only inventory and status."}

def setup_guide():
    """Return the ordered account setup instructions."""
    return {"portal":"https://platform.tuya.com/","steps":[
        "Confirm free Smart Home cloud project entitlement.",
        "Match the data center to the existing app account.",
        "Check Devices > Link App Account for supported OEM authorization.",
        "If Grid Connect cannot authorize, stop and investigate vendor support or authorized local keys.",
        "Configure project credentials and linked UID in secure runtime, never in chat or git.",
        "Run setup_status with entitlement_confirmed=true to check readiness."
    ],"alternatives":["Request OEM support from vendor","Local integration with legitimately obtained keys"],"device_writes":False}

if __name__=="__main__":
    import argparse,json
    p=argparse.ArgumentParser(description="HomePilot guided account setup")
    p.add_argument("--check",action="store_true")
    p.add_argument("--confirm-free",action="store_true")
    args=p.parse_args()
    print(json.dumps(setup_status(args.confirm_free) if args.check else setup_guide(),indent=2))
