"""Validate Auth0 ID tokens with a fixed issuer and separate RSA/HMAC verification keys."""
import os
import requests
import jwt
from authlib.oidc.core import CodeIDToken
from authlib.integrations.flask_client import FlaskOAuth2App

class MissingSigningKey(jwt.InvalidTokenError):
    pass

class UnsupportedSigningAlgorithm(jwt.InvalidTokenError):
    pass

class HomePilotOAuth2App(FlaskOAuth2App):
    def parse_id_token(self, token, nonce, claims_options=None, claims_cls=None, leeway=120):
        issuer = os.environ["AUTH0_ISSUER"]
        client_id = self.client_id
        if not nonce or not client_id:
            raise ValueError("Missing OIDC binding")
        raw = token["id_token"]
        header = jwt.get_unverified_header(raw)
        # Both Auth0 confidential-client ID token algorithms are supported explicitly.
        # Never use a public JWKS key as an HMAC secret, and never retry a failed signature
        # under another algorithm. Tokens are obtained only from the code exchange.
        algorithm = header.get("alg")
        if algorithm == "RS256":
            if not isinstance(header.get("kid"), str) or not header["kid"]:
                raise MissingSigningKey("RSA token lacks a key identifier")
            response = requests.get(issuer + ".well-known/jwks.json", timeout=10, allow_redirects=False)
            if response.status_code != 200:
                raise ValueError("Unable to retrieve issuer signing keys")
            keys = response.json()["keys"]
            matching = [k for k in keys if k.get("kid") == header["kid"] and k.get("kty") == "RSA" and k.get("use", "sig") == "sig" and k.get("alg", "RS256") == "RS256"]
            if len(matching) != 1:
                raise MissingSigningKey("Issuer signing key unavailable")
            key = jwt.PyJWK.from_dict(matching[0], algorithm="RS256").key
        elif algorithm == "HS256":
            # Auth0 signs HS256 ID tokens with this application's client secret.
            # This is a confidential server-side client, never a public browser client.
            key = self.client_secret
            if not isinstance(key, str) or len(key.encode("utf-8")) < 32:
                raise UnsupportedSigningAlgorithm("Confidential signing secret unavailable")
        else:
            raise UnsupportedSigningAlgorithm("Unsupported ID token signing algorithm")
        claims = jwt.decode(raw, key, algorithms=[algorithm], audience=client_id, issuer=issuer, leeway=min(leeway,120), options={"require":["exp","iat","iss","aud","sub","nonce"]})
        # Preserve OIDC-specific nonce, authorized-party and access-token hash validation.
        params = {"nonce":nonce,"client_id":client_id,"access_token":token.get("access_token")}
        validated = CodeIDToken(claims, header, claims_options or {}, params)
        validated.validate(leeway=min(leeway,120))
        return dict(validated)
