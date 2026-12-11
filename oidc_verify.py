"""Validate Auth0 ID tokens with a fixed issuer, RS256 and fresh tenant keys."""
import os
import requests
import jwt
from authlib.oidc.core import CodeIDToken
from authlib.integrations.flask_client import FlaskOAuth2App

class HomePilotOAuth2App(FlaskOAuth2App):
    def parse_id_token(self, token, nonce, claims_options=None, claims_cls=None, leeway=120):
        issuer = os.environ["AUTH0_ISSUER"]
        client_id = self.client_id
        if not nonce or not client_id:
            raise ValueError("Missing OIDC binding")
        raw = token["id_token"]
        header = jwt.get_unverified_header(raw)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str) or not header["kid"]:
            raise jwt.InvalidTokenError("Unsupported ID token signing configuration")
        response = requests.get(issuer + ".well-known/jwks.json", timeout=10, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError("Unable to retrieve issuer signing keys")
        keys = response.json()["keys"]
        matching = [k for k in keys if k.get("kid") == header["kid"] and k.get("kty") == "RSA" and k.get("use", "sig") == "sig" and k.get("alg", "RS256") == "RS256"]
        if len(matching) != 1:
            raise jwt.InvalidTokenError("Issuer signing key unavailable")
        key = jwt.PyJWK.from_dict(matching[0], algorithm="RS256").key
        claims = jwt.decode(raw, key, algorithms=["RS256"], audience=client_id, issuer=issuer, leeway=min(leeway,120), options={"require":["exp","iat","iss","aud","sub","nonce"]})
        # Preserve OIDC-specific nonce, authorized-party and access-token hash validation.
        params = {"nonce":nonce,"client_id":client_id,"access_token":token.get("access_token")}
        validated = CodeIDToken(claims, header, claims_options or {}, params)
        validated.validate(leeway=min(leeway,120))
        return dict(validated)
