"""Read-only HomePilot Tuya provider and local MCP server."""
import os, json, hmac, hashlib, time, urllib.request, urllib.parse

REGIONS = {"us","eu","cn","in","ue","we","sg"}

def sign(secret, client_id, token, timestamp, method, path, body):
    digest = hashlib.sha256(body).hexdigest()
    message = client_id + token + timestamp + method + "\n" + digest + "\n\n" + path
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest().upper()

class Tuya:
    def __init__(self):
        self.id = os.environ["TUYA_CLIENT_ID"]
        self.secret = os.environ["TUYA_CLIENT_SECRET"]
        self.region = os.environ["TUYA_REGION"]
        if self.region not in REGIONS:
            raise ValueError("Invalid or missing Tuya region")
        self.base = f"https://openapi.tuya{self.region}.com"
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
        uid = urllib.parse.quote(os.environ["TUYA_USER_ID"],safe="")
        return self.request(f"/v1.0/users/{uid}/devices")

def public_device(device):
    return {k:device[k] for k in ("id","name","category","online") if k in device}

def permitted(client, device_id):
    if not any(d.get("id")==device_id for d in client.devices()):
        raise ValueError("Device not linked to configured account")
    return urllib.parse.quote(device_id,safe="")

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
    for tool in (list_devices,device_status,device_functions):
        mcp.tool()(tool)
    mcp.run(transport="stdio")
