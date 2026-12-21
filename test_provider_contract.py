"""Provider-neutral fixtures exercise the shared owner-scoped read boundary."""
import unittest
from unittest.mock import Mock, patch
import homepilot

@patch.dict("os.environ", {"HOMEPILOT_FREE_CONFIRMED": "true"})
class ProviderContractTests(unittest.TestCase):
    def setUp(self):
        self.provider = Mock(spec=homepilot.ReadOnlyProvider)
        self.provider.devices.return_value = [{"id": "lamp/1", "name": "Fixture", "local_key": "private"}]
        self.provider.status.return_value = [{"code": "on", "value": True, "token": "private"}]
        self.provider.functions.return_value = [{"code": "on", "type": "Boolean", "secret": "private"}]
        patcher = patch("homepilot.connect_provider", return_value=self.provider)
        self.connect = patcher.start()
        self.addCleanup(patcher.stop)

    def test_read_only_capabilities_and_single_session(self):
        self.assertEqual(homepilot.device_details("lamp/1"), {
            "device": {"id": "lamp/1", "name": "Fixture"},
            "status": [{"code": "on", "value": True}],
            "functions": [{"code": "on", "type": "Boolean"}]})
        self.connect.assert_called_once_with()
        self.provider.devices.assert_called_once_with()
        self.provider.status.assert_called_once_with("lamp/1")
        self.provider.functions.assert_called_once_with("lamp/1")
        self.assertFalse(hasattr(homepilot.ReadOnlyProvider, "write"))
        self.assertFalse(hasattr(homepilot.ReadOnlyProvider, "request"))

    def test_inventory_and_individual_capabilities(self):
        self.assertEqual(homepilot.list_devices(), [{"id": "lamp/1", "name": "Fixture"}])
        self.assertEqual(homepilot.connection_check(), {"authenticated": True, "device_count": 1, "state": "ready"})
        self.assertEqual(homepilot.device_status("lamp/1"), [{"code": "on", "value": True}])
        self.assertEqual(homepilot.device_functions("lamp/1"), {"functions": [{"code": "on", "type": "Boolean"}]})

    def test_invalid_inventory_fails_closed_for_all_reads(self):
        for invalid in (None, {}, [{"id": "lamp/1"}, None], [{"id": "lamp/1"}, {"id": ".."}],
                        [{"id": "lamp/1"}, {"id": "other"}, {"id": "other"}]):
            with self.subTest(inventory=invalid):
                self.provider.devices.return_value = invalid
                for operation in (homepilot.list_devices, lambda: homepilot.device_details("lamp/1"),
                                  lambda: homepilot.device_status("lamp/1"), lambda: homepilot.device_functions("lamp/1")):
                    with self.assertRaises(homepilot.ProviderReadError):
                        operation()
                self.assertEqual(homepilot.connection_check()["state"], "cloud_check_failed")
        self.provider.status.assert_not_called()
        self.provider.functions.assert_not_called()

    def test_exact_identifier_and_unlinked_no_capability_reads(self):
        for identifier in ("lamp", "Lamp/1", "lamp%2F1"):
            with self.assertRaises(homepilot.DeviceNotLinked):
                homepilot.device_details(identifier)
        self.provider.status.assert_not_called()
        self.provider.functions.assert_not_called()

    def test_entitlement_and_invalid_identifier_precede_connection(self):
        with patch.dict("os.environ", {"HOMEPILOT_FREE_CONFIRMED": "false"}):
            for operation in (homepilot.list_devices, lambda: homepilot.device_details("lamp/1")):
                with self.assertRaises(homepilot.FreeEntitlementRequired):
                    operation()
            self.assertEqual(homepilot.connection_check()["state"], "free_entitlement_required")
        with self.assertRaises(homepilot.DeviceNotLinked):
            homepilot.device_details("..")
        self.connect.assert_not_called()

    def test_malformed_property_payloads_fail_closed(self):
        # Unvalidated nested metadata, duplicate codes and non-finite numbers
        # must never be returned to dashboard or MCP callers.
        invalid_status = (
            [{"code": "on", "value": {"local_key": "synthetic-private"}}],
            [{"code": "on", "value": ["synthetic-private"]}],
            [{"code": "on", "value": float("inf")}],
            [{"code": "on", "value": True}, {"code": "on", "value": False}],
            [{"code": "on", "value": "\ud800"}],
        )
        for rows in invalid_status:
            with self.subTest(rows=repr(rows)):
                self.provider.status.return_value = rows
                with self.assertRaises(homepilot.ProviderReadError):
                    homepilot.device_status("lamp/1")
                with self.assertRaises(homepilot.ProviderReadError):
                    homepilot.device_details("lamp/1")
        self.provider.functions.assert_not_called()
        for row in (
            {"code": "on", "values": {"token": "synthetic-private"}},
            {"code": "on", "desc": ["synthetic-private"]},
            {"code": "on", "name": 42},
        ):
            self.provider.functions.return_value = [row]
            with self.assertRaises(homepilot.ProviderReadError):
                homepilot.device_functions("lamp/1")

    def test_valid_scalar_property_values_and_schema_text_survive(self):
        self.provider.status.return_value = [
            {"code": "on", "value": True}, {"code": "temp", "value": 21.5},
            {"code": "mode", "value": "auto"}, {"code": "level", "value": 50},
            {"code": "optional", "value": None},
        ]
        self.provider.functions.return_value = [
            {"code": "level", "type": "Integer", "values": '{"min":0,"max":100}',
             "name": "Level", "desc": "Brightness", "ignored": "synthetic-private"}
        ]
        self.assertEqual(homepilot.device_status("lamp/1"), self.provider.status.return_value)
        self.assertEqual(homepilot.device_functions("lamp/1"), {"functions": [
            {"code": "level", "type": "Integer", "values": '{"min":0,"max":100}',
             "name": "Level", "desc": "Brightness"}
        ]})

    def test_malformed_capabilities_and_provider_errors_are_redacted(self):
        self.provider.status.return_value = [{"token": "private"}]
        with self.assertRaises(homepilot.ProviderReadError) as error:
            homepilot.device_details("lamp/1")
        self.assertNotIn("private", str(error.exception))
        self.provider.functions.assert_not_called()
        self.provider.functions.side_effect = RuntimeError("private provider token")
        with self.assertRaises(homepilot.ProviderReadError) as error:
            homepilot.device_functions("lamp/1")
        self.assertNotIn("private provider token", str(error.exception))


if __name__ == "__main__":
    unittest.main()
