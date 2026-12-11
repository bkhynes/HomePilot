import os
import time
import unittest
from unittest.mock import patch
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from oidc_verify import HomePilotOAuth2App

class SignedTokenTests(unittest.TestCase):
    def setUp(self):
        self.private = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        self.public = jwt.algorithms.RSAAlgorithm.to_jwk(self.private.public_key(),as_dict=True)
        self.public.update(kid="current",use="sig",alg="RS256")
        self.issuer="https://mock.auth0.com/"
        self.client_id="client"
        self.remote=type("Remote",(),{"client_id":self.client_id})()
        self.claims={"iss":self.issuer,"aud":self.client_id,"sub":"google-oauth2|test","email_verified":True,"nonce":"expected","iat":int(time.time()),"exp":int(time.time())+300}
    def parse(self, overrides=None, kid="current", signing=None, keys=None, nonce="expected"):
        raw=jwt.encode(dict(self.claims,**(overrides or {})),signing or self.private,algorithm="RS256",headers={"kid":kid})
        with patch.dict(os.environ,{"AUTH0_ISSUER":self.issuer}), patch("oidc_verify.requests.get") as get:
            get.return_value.status_code=200
            get.return_value.json.return_value={"keys":keys if keys is not None else [self.public]}
            return HomePilotOAuth2App.parse_id_token(self.remote,{"id_token":raw,"access_token":"test-access"},nonce)
    def test_valid_signed_token(self):
        self.assertEqual(self.parse()["sub"],self.claims["sub"])
    def test_unknown_key_rejected(self):
        with self.assertRaises(jwt.InvalidTokenError): self.parse(kid="unknown")
    def test_bad_signature_rejected(self):
        with self.assertRaises(jwt.InvalidTokenError): self.parse(signing=rsa.generate_private_key(public_exponent=65537,key_size=2048))
    def test_wrong_audience_rejected(self):
        with self.assertRaises(jwt.InvalidTokenError): self.parse({"aud":"other"})
    def test_wrong_issuer_rejected(self):
        with self.assertRaises(jwt.InvalidTokenError): self.parse({"iss":"https://other.auth0.com/"})
    def test_wrong_nonce_rejected(self):
        with self.assertRaises(Exception): self.parse(nonce="wrong")
    def test_expired_rejected(self):
        with self.assertRaises(jwt.InvalidTokenError): self.parse({"exp":int(time.time())-600})
