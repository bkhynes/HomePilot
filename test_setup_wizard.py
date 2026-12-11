import unittest
from unittest.mock import patch
from setup_wizard import setup_status, setup_guide

class SetupTests(unittest.TestCase):
    @patch("setup_wizard.Tuya")
    def test_free_gate(self,c):
        self.assertEqual(setup_status()["stage"],"free_entitlement")
        c.assert_not_called()
    @patch("setup_wizard.Tuya",side_effect=ValueError("secret"))
    def test_missing_config(self,c):
        result=setup_status(True)
        self.assertEqual(result["stage"],"project_configuration")
        self.assertNotIn("secret",str(result).replace("secret and",""))
    @patch("setup_wizard.Tuya")
    def test_auth_failure(self,c):
        c.return_value.connect.side_effect=RuntimeError("private")
        self.assertEqual(setup_status(True)["stage"],"project_authentication")
        c.return_value.devices.assert_not_called()
    @patch.dict("os.environ",{"TUYA_USER_ID":""})
    @patch("setup_wizard.Tuya")
    def test_missing_uid(self,c):
        self.assertEqual(setup_status(True)["stage"],"account_linking")
        c.return_value.devices.assert_not_called()
    @patch.dict("os.environ",{"TUYA_USER_ID":"private"})
    @patch("setup_wizard.Tuya")
    def test_discovery(self,c):
        c.return_value.devices.return_value=[]
        self.assertEqual(setup_status(True)["stage"],"no_devices")
        c.return_value.devices.return_value=[{"id":"private"}]
        self.assertEqual(setup_status(True)["device_count"],1)
        self.assertNotIn("private",str(setup_status(True)))
        c.return_value.devices.side_effect=RuntimeError("private")
        self.assertEqual(setup_status(True)["stage"],"discovery_failed")
    def test_read_only(self):
        self.assertFalse(setup_guide()["device_writes"])
