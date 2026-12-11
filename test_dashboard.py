import unittest
from unittest.mock import patch
from app import app, authorized
ENV={"AUTH0_ISSUER":"https://mock.auth0.com/","AUTH0_CLIENT_ID":"mock","AUTH0_CLIENT_SECRET":"mock","DATABASE_URL":"mock","AUTH_BASE_URL":"https://example.test"}
OWNER={"sub":"google-oauth2|mock-sub","iss":"https://mock.auth0.com/","email":"owner@example.test","email_verified":True}
class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict("os.environ",ENV,clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.key=patch.dict(app.config,{"SECRET_KEY":"x"*40,"SERVER_NAME":"example.test","PREFERRED_URL_SCHEME":"https"})
        self.key.start()
        self.addCleanup(self.key.stop)
        self.store=patch("app.is_owner",side_effect=lambda sub: sub=="https://mock.auth0.com/#google-oauth2|mock-sub")
        self.store.start()
        self.addCleanup(self.store.stop)
        self.current=patch("app.owner_subject",return_value="https://mock.auth0.com/#google-oauth2|mock-sub")
        self.current.start()
        self.addCleanup(self.current.stop)
        self.client=app.test_client()
        self.client.environ_base["HTTP_HOST"]="example.test"
    def login(self):
        with self.client.session_transaction() as s:
            s["owner"]=OWNER
            s["logout_csrf"]="test-csrf"
    def test_fail_closed(self):
        with patch.dict("os.environ",{},clear=True):
            self.assertEqual(self.client.get("/").status_code,503)
    def test_auth(self):
        self.assertEqual(self.client.get("/api/devices").status_code,401)
        self.assertEqual(self.client.get("/").location,"/login")
        self.assertIn(b"Sign in with Google",self.client.get("/login").data)
        self.login()
        r=self.client.get("/")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers["Cache-Control"],"no-store")
    @patch("app.list_devices")
    def test_free_gate(self,d):
        self.login()
        self.assertEqual(self.client.get("/api/devices").status_code,409)
        d.assert_not_called()
    @patch.dict("os.environ",{"HOMEPILOT_FREE_CONFIRMED":"true"})
    @patch("app.list_devices",return_value=[{"id":"mock","name":"<script>","online":True}])
    @patch("app.setup_status",return_value={"stage":"discovered","next":"Review"})
    def test_inventory(self,s,d):
        self.login()
        r=self.client.get("/?check=1")
        self.assertIn(b"&lt;script&gt;",r.data)
        self.assertEqual(self.client.get("/api/devices").json["devices"][0]["id"],"mock")
    def test_wrong_subject(self):
        self.assertFalse(authorized(dict(OWNER,sub="google-oauth2|other-sub")))
    def test_unverified(self):
        self.assertFalse(authorized(dict(OWNER,email_verified=False)))
    def test_logout(self):
        self.login()
        self.assertEqual(self.client.post("/logout").status_code,403)
        self.assertEqual(self.client.post("/logout",data={"csrf":"test-csrf"}).status_code,302)
        self.assertEqual(self.client.get("/api/devices").status_code,401)
    def test_cookie_security(self):
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(app.config["SESSION_COOKIE_SAMESITE"],"Lax")
    def test_callback_without_state(self):
        self.assertEqual(self.client.get("/auth/callback?code=fake").status_code,401)
    def test_callback_other_account(self):
        with patch("app.oauth", autospec=False) as google:
            google.auth0.authorize_access_token.return_value={"id_token":"mock-validated","userinfo":dict(OWNER,sub="google-oauth2|other-sub")}
            self.assertEqual(self.client.get("/auth/callback?state=mock&code=mock").status_code,403)
    def test_first_login_requires_bootstrap(self):
        with patch("app.owner_subject",return_value=None), patch("app.oauth", autospec=False) as google:
            google.auth0.authorize_access_token.return_value={"id_token":"mock-validated","userinfo":OWNER}
            self.assertEqual(self.client.get("/auth/callback?state=mock&code=mock").location,"/bootstrap")
            self.assertEqual(self.client.get("/api/devices").status_code,401)
            self.assertEqual(self.client.post("/bootstrap",data={"token":"wrong"}).status_code,403)
    def test_callback_owner(self):
        with patch("app.oauth", autospec=False) as google:
            google.auth0.authorize_access_token.return_value={"id_token":"mock-validated","userinfo":OWNER}
            self.assertEqual(self.client.get("/auth/callback?state=mock&code=mock").status_code,302)
            self.assertEqual(self.client.get("/").status_code,200)

    def test_wrong_issuer(self):
        self.assertFalse(authorized(dict(OWNER,iss="https://other.auth0.com/")))
    def test_non_google_identity(self):
        self.assertFalse(authorized(dict(OWNER,sub="auth0|mock-sub")))
    def test_missing_id_token(self):
        with patch("app.oauth") as client:
            client.auth0.authorize_access_token.return_value={"userinfo":OWNER}
            self.assertEqual(self.client.get("/auth/callback?state=mock&code=mock").status_code,403)
    def test_invalid_issuer_configuration(self):
        with patch.dict("os.environ",{"AUTH0_ISSUER":"https://example.test/"}):
            self.assertEqual(self.client.get("/login").status_code,503)

    def test_shared_design_and_google_button(self):
        r=self.client.get("/login")
        self.assertIn(b'btn google full',r.data)
        self.assertIn(b'Your intelligent home',r.data)
        self.login()
        self.assertIn(b'Home overview',self.client.get("/").data)
    def test_login_uses_nonce_and_google_connection(self):
        with patch("app.oauth") as client:
            client.auth0.authorize_redirect.return_value="redirect"
            self.client.get("/login?start=1")
            kwargs=client.auth0.authorize_redirect.call_args.kwargs
            self.assertEqual(kwargs["connection"],"google-oauth2")
            self.assertGreaterEqual(len(kwargs["nonce"]),32)
    def test_callback_token_failure_is_safe(self):
        with patch("app.oauth") as client:
            client.auth0.authorize_access_token.side_effect=ValueError("private token value")
            r=self.client.get("/auth/callback?state=mock&code=mock")
            self.assertEqual(r.status_code,401)
            self.assertIn(b"HP-TOKEN",r.data)
            self.assertNotIn(b"private token value",r.data)
    def test_callback_storage_failure_is_distinct(self):
        with patch("app.oauth") as client, patch("app.owner_subject",side_effect=RuntimeError("private database details")):
            client.auth0.authorize_access_token.return_value={"id_token":"mock-validated","userinfo":OWNER}
            r=self.client.get("/auth/callback?state=mock&code=mock")
            self.assertEqual(r.status_code,503)
            self.assertIn(b"HP-STORAGE",r.data)
            self.assertNotIn(b"private database details",r.data)

    def test_callback_reports_exception_class_without_message(self):
        class TokenValidationFailure(Exception):
            pass
        with patch("app.oauth") as client, self.assertLogs(app.logger, level="WARNING") as logs:
            client.auth0.authorize_access_token.side_effect=TokenValidationFailure("private token value")
            r=self.client.get("/auth/callback?state=mock&code=mock")
            self.assertEqual(r.status_code,401)
            self.assertIn("kind=TokenValidationFailure",logs.output[0])
            self.assertNotIn("private token value",logs.output[0])
            self.assertNotIn(b"TokenValidationFailure",r.data)
    def test_callback_accepts_mapping_claims(self):
        from collections import UserDict
        with patch("app.oauth") as client:
            client.auth0.authorize_access_token.return_value=UserDict({"id_token":"mock-validated","userinfo":UserDict(OWNER)})
            self.assertEqual(self.client.get("/auth/callback?state=mock&code=mock").location,"/")
    def test_callback_rejects_non_mapping_token(self):
        with patch("app.oauth") as client:
            client.auth0.authorize_access_token.return_value=None
            self.assertEqual(self.client.get("/auth/callback?state=mock&code=mock").status_code,401)
