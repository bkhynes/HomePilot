import hashlib
import unittest
from unittest.mock import patch
from app import app

TOKEN = "a" * 43
SUBJECT = "https://mock.auth0.com/#google-oauth2|owner"
ENV = {"AUTH0_ISSUER": "https://mock.auth0.com/", "AUTH0_CLIENT_ID": "mock",
       "AUTH0_CLIENT_SECRET": "mock", "DATABASE_URL": "mock",
       "AUTH_BASE_URL": "https://example.test", "HOMEPILOT_MCP_ENABLED": "true",
       "HOMEPILOT_MCP_TOKEN_SHA256": hashlib.sha256(TOKEN.encode()).hexdigest(),
       "HOMEPILOT_MCP_OWNER_SUBJECT": SUBJECT}
HEADERS = {"Authorization": "Bearer " + TOKEN, "Accept": "application/json, text/event-stream"}


class RemoteMCPTests(unittest.TestCase):
    def setUp(self):
        for p in (patch.dict("os.environ", ENV, clear=True),
                  patch.dict(app.config, {"SECRET_KEY": "x"*40, "SERVER_NAME": "example.test"}),
                  patch("app.owner_subject", return_value=SUBJECT)):
            p.start()
            self.addCleanup(p.stop)
        self.client = app.test_client()

    def rpc(self, method, params=None, headers=None, **kwargs):
        return self.client.post("/mcp", base_url="https://example.test",
                                headers=HEADERS if headers is None else headers,
                                json={"jsonrpc": "2.0", "id": 1, "method": method,
                                      "params": params or {}}, **kwargs)

    def test_disabled_and_bad_token(self):
        with patch.dict("os.environ", {"HOMEPILOT_MCP_ENABLED": "false"}):
            self.assertEqual(self.rpc("tools/list").status_code, 503)
        self.assertEqual(self.rpc("tools/list", headers={}).status_code, 401)
        self.assertEqual(self.rpc("tools/list", headers={"Authorization": "Bearer " + "b"*43}).status_code, 401)

    def test_owner_binding_and_storage_error(self):
        for owner in (None, SUBJECT+"-other"):
            with patch("app.owner_subject", return_value=owner):
                self.assertEqual(self.rpc("tools/list").status_code, 403)
        with patch("app.owner_subject", side_effect=RuntimeError("private db")):
            response = self.rpc("tools/list")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(b"private db", response.data)

    def test_origin_and_host(self):
        self.assertEqual(self.rpc("tools/list", headers=dict(HEADERS, Origin="https://evil.test")).status_code, 403)
        response = self.client.post("/mcp", base_url="https://evil.test", headers=HEADERS, json={})
        self.assertEqual(response.status_code, 421)

    def test_protocol_and_allowlist(self):
        result = self.rpc("initialize", {"protocolVersion": "2025-06-18"}).json["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        response = self.rpc("tools/list")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual({t["name"] for t in response.json["result"]["tools"]},
                         {"connection_check", "list_devices", "device_details"})
        self.assertEqual(self.rpc("tools/call", {"name": "set_device"}).json["error"]["code"], -32602)
        self.assertEqual(self.rpc("tools/list", headers=dict(HEADERS, **{"MCP-Protocol-Version": "invalid"})).status_code, 400)

    @patch("remote_mcp.device_details")
    def test_validation_and_notification_never_dispatch(self, details):
        for value in ("", "  ", ".", "..", "a"*257, "\x00", "\ud800", 1, ["x"]):
            self.assertEqual(self.rpc("tools/call", {"name": "device_details", "arguments": {"device_id": value}}).json["error"]["code"], -32602)
        response = self.client.post("/mcp", base_url="https://example.test", headers=HEADERS,
            json={"jsonrpc":"2.0", "method":"tools/call", "params":{"name":"device_details","arguments":{"device_id":"valid"}}})
        self.assertEqual(response.status_code, 202)
        details.assert_not_called()

    @patch("homepilot.Tuya")
    def test_free_gate(self, provider):
        response = self.rpc("tools/call", {"name": "list_devices"})
        self.assertTrue(response.json["result"]["isError"])
        self.assertIn(b"Free entitlement not confirmed", response.data)
        provider.assert_not_called()

    @patch("remote_mcp.device_details")
    def test_read_and_redact(self, details):
        params = {"name": "device_details", "arguments": {"device_id": "valid"}}
        details.return_value = {"status": [], "functions": []}
        self.assertFalse(self.rpc("tools/call", params).json["result"]["isError"])
        details.assert_called_once_with("valid")
        details.side_effect = RuntimeError("private credential")
        response = self.rpc("tools/call", params)
        self.assertTrue(response.json["result"]["isError"])
        self.assertNotIn(b"private credential", response.data)

    def test_no_cookie_or_query_token_auth(self):
        with self.client.session_transaction(base_url="https://example.test") as session:
            session["owner"] = {"iss": ENV["AUTH0_ISSUER"], "sub": "google-oauth2|owner", "email_verified": True}
        response = self.client.post("/mcp?token="+TOKEN, base_url="https://example.test",
                                    json={"jsonrpc":"2.0","id":1,"method":"tools/list"})
        self.assertEqual(response.status_code, 401)

    def test_transport_restrictions(self):
        self.assertEqual(self.client.get("/mcp", base_url="https://example.test", headers=HEADERS).status_code, 405)
        self.assertEqual(self.client.post("/mcp", base_url="https://example.test", headers=HEADERS, data="x").status_code, 415)
        self.assertEqual(self.rpc("ping", headers=dict(HEADERS, **{"Mcp-Session-Id": "unexpected"})).status_code, 400)
        self.assertEqual(self.rpc("ping", {"padding":"x"*17000}).status_code, 413)
