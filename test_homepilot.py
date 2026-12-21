import unittest
import threading
import io
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock, patch
import homepilot

@patch.dict("os.environ", {"HOMEPILOT_FREE_CONFIRMED": "true"})
class SafetyTests(unittest.TestCase):
    def test_filter(self):
        self.assertEqual(homepilot.public_device({"id":"a","local_key":"secret","online":True}),{"id":"a","online":True})
    def test_inventory_projection_rejects_nested_provider_metadata(self):
        result = homepilot.public_device({"id":"fixture","name":{"local_key":"hidden"},
                                         "category":["hidden"],"online":{"token":"hidden"}})
        self.assertEqual(result, {"id":"fixture"})
        self.assertEqual(homepilot.public_device({"id":"fixture","name":"\ud800"}), {"id":"fixture"})
        with self.assertRaises(homepilot.ProviderReadError):
            homepilot.public_device({"id":".."})

    def test_scope(self):
        c=Mock()
        c.devices.return_value=[{"id":"a/b"}]
        self.assertEqual(homepilot.permitted(c,"a/b"),"a%2Fb")
        with self.assertRaises(ValueError):
            homepilot.permitted(c,"other")
    def test_signing(self):
        a=homepilot.sign("secret","client","","123","GET","/v1.0/token?grant_type=1",b"")
        self.assertEqual(len(a),64)
        self.assertNotEqual(a,homepilot.sign("secret","client","token","123","GET","/v1.0/token?grant_type=1",b""))
    @patch.dict("os.environ",{"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"invalid"})
    def test_region(self):
        with self.assertRaises(ValueError):
            homepilot.Tuya()
    @patch.dict("os.environ",{"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    @patch("homepilot._open_provider")
    def test_request_is_get(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value=b'{"success":true,"result":[]}'
        homepilot.Tuya().request("/v1.0/example")
        self.assertEqual(urlopen.call_args.args[0].get_method(),"GET")
    @patch.dict("os.environ",{"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"sg"})
    def test_singapore_endpoint(self):
        self.assertEqual(homepilot.Tuya().base,"https://openapi-sg.iotbing.com")
    @patch.dict("os.environ",{"TUYA_CLIENT_ID":"","TUYA_CLIENT_SECRET":"","TUYA_REGION":"us","HOMEPILOT_FREE_CONFIRMED":"true"},clear=True)
    def test_missing_credentials(self):
        self.assertEqual(homepilot.connection_check()["state"],"configuration_required")
    @patch("homepilot.Tuya")
    def test_empty_discovery(self, provider):
        provider.return_value.connect.return_value.devices.return_value=[]
        self.assertEqual(homepilot.connection_check(),{"authenticated":True,"device_count":0,"state":"no_linked_devices"})
    @patch("homepilot.Tuya")
    def test_device_details_filters_and_uses_one_connection(self, provider):
        client=provider.return_value.connect.return_value
        client.devices.return_value=[{"id":"a/b","name":"Lamp","local_key":"hidden"}]
        client.request.side_effect=[[{"code":"switch","value":True,"secret":"hidden"}],
                                    {"functions":[{"code":"switch","type":"Boolean","secret":"hidden"}]}]
        result=homepilot.device_details("a/b")
        self.assertEqual(result,{"device":{"id":"a/b","name":"Lamp"},
            "status":[{"code":"switch","value":True}],"functions":[{"code":"switch","type":"Boolean"}]})
        provider.return_value.connect.assert_called_once_with()
        client.devices.assert_called_once_with()
        self.assertEqual([x.args[0] for x in client.request.call_args_list],
                         ["/v1.0/devices/a%2Fb/status","/v1.0/devices/a%2Fb/functions"])
    @patch("homepilot.Tuya")
    def test_device_details_rejects_unlinked_before_requests(self, provider):
        client=provider.return_value.connect.return_value
        client.devices.return_value=[{"id":"linked"}]
        with self.assertRaises(homepilot.DeviceNotLinked):
            homepilot.device_details("unlinked")
        client.request.assert_not_called()
    @patch("homepilot.Tuya")
    def test_device_details_rejects_invalid_provider_shape(self, provider):
        client=provider.return_value.connect.return_value
        client.devices.return_value=[{"id":"linked"}]
        client.request.side_effect=[[{"value":1}],{"functions":[]}]
        with self.assertRaises(RuntimeError):
            homepilot.device_details("linked")

    @patch("homepilot.Tuya")
    def test_public_reads_fail_closed_without_free_confirmation(self, provider):
        for setting in ("", "false", "TRUE", "1"):
            with self.subTest(setting=setting), patch.dict("os.environ", {"HOMEPILOT_FREE_CONFIRMED": setting}):
                self.assertEqual(homepilot.connection_check()["state"], "free_entitlement_required")
                for operation in (homepilot.list_devices, lambda: homepilot.device_status("a"),
                                  lambda: homepilot.device_functions("a"), lambda: homepilot.device_details("a")):
                    with self.assertRaises(homepilot.FreeEntitlementRequired):
                        operation()
        provider.assert_not_called()

    @patch("homepilot.Tuya")
    def test_individual_reads_project_fields_and_enforce_scope(self, provider):
        client = provider.return_value.connect.return_value
        client.devices.return_value = [{"id": "a/b"}]
        client.request.side_effect = [
            [{"code": "switch", "value": False, "local_key": "private"}],
            {"functions": [{"code": "switch", "type": "Boolean", "secret": "private"}], "token": "private"}
        ]
        self.assertEqual(homepilot.device_status("a/b"), [{"code": "switch", "value": False}])
        self.assertEqual(homepilot.device_functions("a/b"), {"functions": [{"code": "switch", "type": "Boolean"}]})
        client.request.reset_mock()
        for operation in (homepilot.device_status, homepilot.device_functions):
            with self.assertRaises(homepilot.DeviceNotLinked):
                operation("other")
        client.request.assert_not_called()

    @patch("homepilot.Tuya")
    def test_public_errors_do_not_include_provider_details(self, provider):
        provider.return_value.connect.side_effect = ValueError("secret access token")
        self.assertNotIn("secret access token", str(homepilot.connection_check()))
        for operation in (homepilot.list_devices, lambda: homepilot.device_status("a"),
                          lambda: homepilot.device_functions("a"), lambda: homepilot.device_details("a")):
            with self.assertRaises(homepilot.ProviderReadError) as error:
                operation()
            self.assertNotIn("secret access token", str(error.exception))

    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    @patch("homepilot._open_provider")
    def test_provider_rejects_malformed_response_and_redacts_error(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        for body in (b'[]', b'{"success":true}', b'{"success":false,"code":"private token"}'):
            response.read.return_value = body
            with self.assertRaises(homepilot.ProviderReadError) as error:
                homepilot.Tuya().request("/v1.0/example")
            self.assertNotIn("private token", str(error.exception))
        urlopen.side_effect = RuntimeError("private network detail")
        with self.assertRaises(homepilot.ProviderReadError) as error:
            homepilot.Tuya().request("/v1.0/example")
        self.assertNotIn("private network detail", str(error.exception))

    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    @patch.object(homepilot.Tuya, "request")
    def test_invalid_token_response_rejected(self, request):
        for response in ([], {}, {"access_token": ""}, {"access_token": 42}):
            request.return_value = response
            with self.assertRaises(homepilot.ProviderReadError):
                homepilot.Tuya().connect()


    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    def test_signed_transport_never_follows_redirects(self):
        # A loopback-only fixture: no actual provider requests or real credentials.
        seen = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                seen.append((self.path, self.headers.get("access_token"), self.headers.get("sign")))
                if self.path.startswith("/v1.0/redirect/"):
                    self.send_response(int(self.path.rsplit("/", 1)[-1]))
                    self.send_header("Location", "/v1.0/target")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"success":true,"result":[]}')
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                client = homepilot.Tuya()
                client.base = "http://127.0.0.1:" + str(server.server_port)
                client.token = "fixture-token"
                for status in (301, 302, 303, 307, 308):
                    with self.subTest(status=status), self.assertRaises(homepilot.ProviderReadError):
                        client.request("/v1.0/redirect/" + str(status))
                self.assertEqual([row[0] for row in seen], ["/v1.0/redirect/" + str(s) for s in (301, 302, 303, 307, 308)])
                self.assertTrue(all(row[1] == "fixture-token" and len(row[2]) == 64 for row in seen))
                self.assertEqual(client.request("/v1.0/target"), [])
            finally:
                server.shutdown()
                thread.join(timeout=2)

    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    @patch("homepilot.urllib.request.build_opener")
    def test_rejected_http_response_is_closed(self, build_opener):
        stream = io.BytesIO(b"private data")
        error = urllib.error.HTTPError("https://example.invalid/", 302, "private redirect", {}, stream)
        build_opener.return_value.open.side_effect = error
        with self.assertRaises(homepilot.ProviderReadError) as raised:
            homepilot.Tuya().request("/v1.0/example")
        self.assertTrue(stream.closed)
        self.assertNotIn("private redirect", str(raised.exception))

    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    @patch("homepilot._open_provider")
    def test_bounded_strict_provider_json(self, open_provider):
        response = open_provider.return_value.__enter__.return_value
        client = homepilot.Tuya()
        with patch.object(homepilot, "MAX_PROVIDER_RESPONSE_BYTES", 32):
            response.read.return_value = b"x" * 33
            with self.assertRaises(homepilot.ProviderReadError):
                client.request("/v1.0/example")
            response.read.assert_called_once_with(33)
        for constant in (b"NaN", b"Infinity", b"-Infinity"):
            response.read.return_value = b'{"success":true,"result":' + constant + b'}'
            with self.assertRaises(homepilot.ProviderReadError):
                client.request("/v1.0/example")

    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us"})
    @patch("homepilot._open_provider")
    def test_provider_rejects_overflow_and_duplicate_json_members(self, open_provider):
        response = open_provider.return_value.__enter__.return_value
        client = homepilot.Tuya()
        for body in (
            b'{"success":true,"result":1e999}',
            b'{"success":true,"result":[{"value":-1e999}]}',
            b'{"success":false,"success":true,"result":[]}',
            b'{"success":true,"result":[{"id":"one","id":"two"}]}',
        ):
            response.read.return_value = body
            with self.subTest(body=body), self.assertRaises(homepilot.ProviderReadError):
                client.request("/v1.0/example")
        response.read.return_value = b'{"success":true,"result":[1.25,-2.5e3]}'
        self.assertEqual(client.request("/v1.0/example"), [1.25,-2500.0])

    @patch("homepilot.Tuya")
    def test_malformed_identifier_never_connects(self, provider):
        for bad in ("", "  ", ".", "..", "a"*257, "\x00", "\x7f", "\ud800", 42, None):
            with self.subTest(bad=repr(bad)):
                self.assertFalse(homepilot.valid_device_id(bad))
                for operation in (homepilot.device_status, homepilot.device_functions, homepilot.device_details):
                    with self.assertRaises(homepilot.DeviceNotLinked):
                        operation(bad)
        provider.assert_not_called()
        self.assertTrue(homepilot.valid_device_id("a/b"))

    @patch("homepilot.Tuya")
    def test_ambiguous_inventory_never_reads_device_routes(self, provider):
        client = provider.return_value.connect.return_value
        client.devices.return_value = [{"id":"same"},{"id":"same"}]
        for operation in (homepilot.device_status, homepilot.device_functions, homepilot.device_details):
            with self.assertRaises(homepilot.ProviderReadError):
                operation("same")
        client.request.assert_not_called()

    @patch.dict("os.environ", {"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"us","TUYA_USER_ID":"fixture"})
    @patch.object(homepilot.Tuya, "request")
    def test_discovery_rejects_invalid_and_duplicate_ids(self, request):
        for rows in ([{"id":""}], [{"id":".."}], [{"id":"same"},{"id":"same"}], [{"id":"x"*257}]):
            request.return_value = rows
            with self.assertRaises(homepilot.ProviderReadError):
                homepilot.Tuya().devices()

if __name__=="__main__":
    unittest.main()
