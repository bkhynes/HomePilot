import unittest, base64
from unittest.mock import patch
from app import app
class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
        self.auth={"Authorization":"Basic "+base64.b64encode(b"owner:012345678901234567890123").decode()}
    @patch.dict("os.environ",{},clear=True)
    def test_fail_closed(self):
        self.assertEqual(self.client.get("/").status_code,503)
    @patch.dict("os.environ",{"HOMEPILOT_PASSWORD":"012345678901234567890123"},clear=True)
    def test_auth(self):
        self.assertEqual(self.client.get("/api/devices").status_code,401)
        r=self.client.get("/",headers=self.auth)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers["Cache-Control"],"no-store")
    @patch.dict("os.environ",{"HOMEPILOT_PASSWORD":"012345678901234567890123"},clear=True)
    @patch("app.list_devices")
    def test_free_gate(self,d):
        self.assertEqual(self.client.get("/api/devices",headers=self.auth).status_code,409)
        d.assert_not_called()
    @patch.dict("os.environ",{"HOMEPILOT_PASSWORD":"012345678901234567890123","HOMEPILOT_FREE_CONFIRMED":"true"},clear=True)
    @patch("app.list_devices",return_value=[{"id":"mock","name":"<script>","online":True}])
    @patch("app.setup_status",return_value={"stage":"discovered","next":"Review"})
    def test_inventory(self,s,d):
        r=self.client.get("/?check=1",headers=self.auth)
        self.assertIn(b"&lt;script&gt;",r.data)
        self.assertNotIn(b"<script>",r.data)
        self.assertEqual(self.client.get("/api/devices",headers=self.auth).json["devices"][0]["id"],"mock")
