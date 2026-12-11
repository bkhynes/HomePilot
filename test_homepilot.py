import unittest
from unittest.mock import Mock, patch
import homepilot

class SafetyTests(unittest.TestCase):
    def test_filter(self):
        self.assertEqual(homepilot.public_device({"id":"a","local_key":"secret","online":True}),{"id":"a","online":True})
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
    @patch("homepilot.urllib.request.urlopen")
    def test_request_is_get(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value=b'{"success":true,"result":[]}'
        homepilot.Tuya().request("/v1.0/example")
        self.assertEqual(urlopen.call_args.args[0].get_method(),"GET")
    @patch.dict("os.environ",{"TUYA_CLIENT_ID":"test","TUYA_CLIENT_SECRET":"test","TUYA_REGION":"sg"})
    def test_singapore_endpoint(self):
        self.assertEqual(homepilot.Tuya().base,"https://openapi-sg.iotbing.com")
    @patch.dict("os.environ",{"TUYA_CLIENT_ID":"","TUYA_CLIENT_SECRET":"","TUYA_REGION":"us"},clear=True)
    def test_missing_credentials(self):
        self.assertEqual(homepilot.connection_check()["state"],"configuration_required")
    @patch("homepilot.Tuya")
    def test_empty_discovery(self, provider):
        provider.return_value.devices.return_value=[]
        self.assertEqual(homepilot.connection_check(),{"authenticated":True,"device_count":0,"state":"no_linked_devices"})
if __name__=="__main__":
    unittest.main()
