"""Read-only HomePilot Tuya provider and local MCP server."""
import os, json, hmac, hashlib, time, urllib.request, urllib.parse

REGIONS = {"us":"https://openapi.tuyaus.com","eu":"https://openapi.tuyaeu.com","cn":"https://openapi.tuyacn.com","in":"https://openapi.tuyain.com","ue":"https://openapi-ueaz.tuyaus.com","we":"https://openapi-weaz.tuyaeu.com","sg":"https://openapi-sg.iotbing.com"}

def sign(secret, client_id, token, timestamp, method, path, body):
    digest = hashlib.sha256(body).hexdigest()
    message = client_id + token + timestamp + method + "\n" + digest + "\n\n" + path
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest().upper()

class FreeEntitlementRequired(RuntimeError):
    """The owner has not confirmed free API entitlement."""

class ProviderReadError(RuntimeError):
    """A safe, non-sensitive provider read failure."""

def free_entitlement_confirmed():
    return os.environ.get("HOMEPILOT_FREE_CONFIRMED") == "true"

def require_free_entitlement():
    if not free_entitlement_confirmed():
        raise FreeEntitlementRequired("Confirm free API entitlement before accessing devices")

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
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base+path,headers=headers,method="GET"),timeout=15) as response:
                result = json.load(response)
        except Exception:
            raise ProviderReadError("Tuya request failed") from None
        if not isinstance(result, dict) or result.get("success") is not True or "result" not in result:
            raise ProviderReadError("Tuya rejected request or returned an invalid response")
        return result["result"]

    def connect(self):
        result = self.request("/v1.0/token?grant_type=1")
        if not isinstance(result, dict) or not isinstance(result.get("access_token"), str) or not result["access_token"]:
            raise ProviderReadError("Tuya returned an invalid authentication response")
        self.token = result["access_token"]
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

class DeviceNotLinked(ValueError):
    """Requested device is not in the configured account inventory."""

def linked_device(client, device_id):
    for device in client.devices():
        if device.get("id") == device_id:
            return device
    raise DeviceNotLinked("Device not linked to configured account")

def permitted(client, device_id):
    linked_device(client, device_id)
    return urllib.parse.quote(device_id,safe="")

def connection_check():
    """Check configuration, cloud authentication and linked device count without exposing secrets."""
    if not free_entitlement_confirmed():
        return {"state": "free_entitlement_required", "reason": "Confirm free API entitlement in the provider portal"}
    try:
        client = Tuya()
        client.connect()
        devices = client.devices()
        return {"authenticated": True, "device_count": len(devices), "state": "ready" if devices else "no_linked_devices"}
    except ValueError:
        return {"state": "configuration_required", "reason": "Configure project credentials, region and linked account securely"}
    except Exception:
        return {"state": "cloud_check_failed", "reason": "Verify region, API entitlement and account linking"}

def provider_read(operation):
    """Shared read boundary for the dashboard and MCP; never return raw provider exceptions."""
    require_free_entitlement()
    try:
        return operation(Tuya().connect())
    except DeviceNotLinked:
        raise DeviceNotLinked("Device not linked to configured account") from None
    except Exception:
        raise ProviderReadError("Device provider read failed; check configuration and connection") from None

def project_properties(rows, fields):
    if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("code"), str) or not row["code"] for row in rows):
        raise ProviderReadError("Unexpected device property response")
    return [{key: row[key] for key in fields if key in row} for row in rows]

def read_status(client, path):
    return project_properties(client.request(path + "/status"), ("code", "value"))

def read_functions(client, path):
    schema = client.request(path + "/functions")
    if not isinstance(schema, dict):
        raise ProviderReadError("Unexpected device functions response")
    return project_properties(schema.get("functions"), ("code", "name", "type", "values", "desc"))

def list_devices():
    """List linked devices without local keys or credentials."""
    return provider_read(lambda client: [public_device(d) for d in client.devices()])

def device_status(device_id: str):
    """Read status of a linked device."""
    return provider_read(lambda client: read_status(client, "/v1.0/devices/" + permitted(client, device_id)))

def device_functions(device_id: str):
    """Read supported device functions for compatibility review."""
    return provider_read(lambda client: {"functions": read_functions(client, "/v1.0/devices/" + permitted(client, device_id))})

def device_details(device_id: str):
    """Read linked-device details with one authenticated provider connection."""
    def read(client):
        device = linked_device(client, device_id)
        path = "/v1.0/devices/" + urllib.parse.quote(device_id, safe="")
        return {"device": public_device(device), "status": read_status(client, path),
                "functions": read_functions(client, path)}
    return provider_read(read)

if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP
    mcp=FastMCP("HomePilot")
    for tool in (connection_check,list_devices,device_status,device_functions,device_details):
        mcp.tool()(tool)
    mcp.run(transport="stdio")
