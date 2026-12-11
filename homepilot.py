"""Read-only HomePilot Tuya provider and local MCP server."""
import os, json, hmac, hashlib, time, urllib.request, urllib.parse

REGIONS = {"us":"https://openapi.tuyaus.com","eu":"https://openapi.tuyaeu.com","cn":"https://openapi.tuyacn.com","in":"https://openapi.tuyain.com","ue":"https://openapi-ueaz.tuyaus.com","we":"https://openapi-weaz.tuyaeu.com","sg":"https://openapi-sg.iotbing.com"}

def sign(secret, client_id, token, timestamp, method, path, body):
    digest = hashlib.sha256(body).hexdigest()
    message = client_id + token + timestamp + method + "\n" + digest + "\n\n" + path
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest().upper()

class Tuya:
    def __init__(self):
        self.id = os.environ.get("TUYA_CLIENT_ID", "").strip()
        self.secret = os.environ.get("TUYA_CLIENT_SECRET", "").strip()
        self.region = os.environ.get("TUYA_REGION", "").strip()
        if not self.id or not self.secret:
            raise ValueError("Configure Tuya project client ID and secret securely")
        if self.region not in REGIONS:
            raise ValueError("Invalid or missing Tuya region")
        self.base = REGIONS[self.region]
        self.token = ""

    def request(self, path):
        if not path.startswith("/v1.0/"):
            raise ValueError("Unsupported API path")
        t = str(int(time.time()*1000))
        headers = {"client_id":self.id,"t":t,"sign":sign(self.secret,self.id,self.token,t,"GET",path,b""),"sign_method":"HMAC-SHA256"}
        if self.token:
            headers["access_token"] = self.token
        with urllib.request.urlopen(urllib.request.Request(self.base+path,headers=headers,method="GET"),timeout=15) as response:
            result = json.load(response)
        if not result.get("success"):
            raise RuntimeError("Tuya rejected request: "+str(result.get("code","unknown")))
        return result["result"]

    def connect(self):
        self.token = self.request("/v1.0/token?grant_type=1")["access_token"]
        return self

    def devices(self):
        uid = os.environ.get("TUYA_USER_ID", "").strip()
        if not uid:
            raise ValueError("Link an app account and configure its Tuya UID")
        result = self.request(f"/v1.0/users/{urllib.parse.quote(uid,safe='')}/devices")
        if not isinstance(result, list) or any(not isinstance(d, dict) or not isinstance(d.get("id"), str) for d in result):
            raise RuntimeError("Unexpected device discovery response")
        return result

def public_device(device):
    return {k:device[k] for k in ("id","name","category","online") if k in device}

def permitted(client, device_id):
    if not any(d.get("id")==device_id for d in client.devices()):
        raise ValueError("Device not linked to configured account")
    return urllib.parse.quote(device_id,safe="")

def connection_check():
    """Check configuration, cloud authentication and linked device count without exposing secrets."""
    try:
        client = Tuya()
        client.connect()
        devices = client.devices()
        return {"authenticated": True, "device_count": len(devices), "state": "ready" if devices else "no_linked_devices"}
    except ValueError as exc:
        return {"state": "configuration_required", "reason": str(exc)}
    except Exception:
        return {"state": "cloud_check_failed", "reason": "Verify region, API entitlement and account linking"}

def list_devices():
    """List linked devices without local keys or credentials."""
    return [public_device(d) for d in Tuya().connect().devices()]

def device_status(device_id: str):
    """Read status of a linked device."""
    c=Tuya().connect()
    return c.request(f"/v1.0/devices/{permitted(c,device_id)}/status")

def device_functions(device_id: str):
    """Read supported device functions for compatibility review."""
    c=Tuya().connect()
    return c.request(f"/v1.0/devices/{permitted(c,device_id)}/functions")

if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP
    mcp=FastMCP("HomePilot")
    for tool in (connection_check,list_devices,device_status,device_functions):
        mcp.tool()(tool)
    mcp.run(transport="stdio")
