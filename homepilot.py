"""Read-only HomePilot Tuya provider and local MCP server."""
import os, json, hmac, hashlib, time, urllib.request, urllib.parse, urllib.error

MAX_PROVIDER_RESPONSE_BYTES = 4 * 1024 * 1024

class _NoProviderRedirects(urllib.request.HTTPRedirectHandler):
    """Never forward provider authentication headers to a redirect target."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def _open_provider(request, *, timeout):
    try:
        return urllib.request.build_opener(_NoProviderRedirects()).open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        # urllib exposes the rejected response as a file-like exception; close it.
        error.close()
        raise

def _reject_non_json_constant(value):
    raise ValueError("Non-finite provider JSON number")

def valid_device_id(value):
    """One scope predicate for all dashboard, local and remote read paths."""
    return (isinstance(value, str) and 0 < len(value) <= 256 and bool(value.strip())
            and value not in (".", "..")
            and all(ord(c) >= 32 and ord(c) != 127 and not 0xD800 <= ord(c) <= 0xDFFF for c in value))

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
            with _open_provider(urllib.request.Request(self.base+path,headers=headers,method="GET"),timeout=15) as response:
                body = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
                if len(body) > MAX_PROVIDER_RESPONSE_BYTES:
                    raise ProviderReadError("Provider response too large")
                result = json.loads(body, parse_constant=_reject_non_json_constant)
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
        if not isinstance(result, list) or any(not isinstance(d, dict) or not valid_device_id(d.get("id")) for d in result):
            raise ProviderReadError("Unexpected device discovery response")
        if len({d["id"] for d in result}) != len(result):
            raise ProviderReadError("Ambiguous device discovery response")
        return result

def public_device(device):
    """Project only validated scalar inventory fields, never nested provider metadata."""
    if not isinstance(device, dict) or not valid_device_id(device.get("id")):
        raise ProviderReadError("Unexpected device discovery response")
    result = {"id": device["id"]}
    for key in ("name", "category"):
        if isinstance(device.get(key), str):
            result[key] = device[key]
    if type(device.get("online")) is bool:
        result["online"] = device["online"]
    return result

class DeviceNotLinked(ValueError):
    """Requested device is not in the configured account inventory."""

def linked_device(client, device_id):
    if not valid_device_id(device_id):
        raise DeviceNotLinked("Device not linked to configured account")
    matches = [device for device in client.devices() if device.get("id") == device_id]
    if len(matches) > 1:
        raise ProviderReadError("Ambiguous device discovery response")
    if not matches:
        raise DeviceNotLinked("Device not linked to configured account")
    return matches[0]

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

def provider_device_read(device_id, operation):
    """Recheck entitlement and identifier before opening a scoped provider session."""
    require_free_entitlement()
    if not valid_device_id(device_id):
        raise DeviceNotLinked("Device not linked to configured account")
    def read(client):
        device = linked_device(client, device_id)
        path = "/v1.0/devices/" + urllib.parse.quote(device_id, safe="")
        return operation(client, device, path)
    return provider_read(read)

def device_status(device_id: str):
    """Read status of a linked device."""
    return provider_device_read(device_id, lambda client, device, path: read_status(client, path))

def device_functions(device_id: str):
    """Read supported device functions for compatibility review."""
    return provider_device_read(device_id, lambda client, device, path: {"functions": read_functions(client, path)})

def device_details(device_id: str):
    """Read linked-device details with one authenticated provider connection."""
    return provider_device_read(device_id, lambda client, device, path: {
        "device": public_device(device), "status": read_status(client, path),
        "functions": read_functions(client, path)})

if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP
    mcp=FastMCP("HomePilot")
    for tool in (connection_check,list_devices,device_status,device_functions,device_details):
        mcp.tool()(tool)
    mcp.run(transport="stdio")
