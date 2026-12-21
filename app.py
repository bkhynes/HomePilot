"""Owner-only read-only dashboard. Secrets are supplied by the server environment."""
import os, hmac, secrets, re
from collections.abc import Mapping
from datetime import timedelta
from urllib.parse import urlsplit
from authlib.integrations.flask_client import OAuth
from oidc_verify import HomePilotOAuth2App
from flask import Flask, request, jsonify, Response, render_template_string, session, redirect, url_for
from setup_wizard import setup_status
from homepilot import list_devices, device_details, DeviceNotLinked, free_entitlement_confirmed, valid_device_id
from owner_store import owner_subject, claim_owner, is_owner, bootstrap_configured
from ui import page, LOGIN, BOOTSTRAP, ERROR, DASHBOARD, DEVICE
from remote_mcp import handle_remote_mcp
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("AUTH_SECRET"),SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_NAME="__Host-homepilot",PERMANENT_SESSION_LIFETIME=timedelta(hours=4))
oauth=OAuth(app)
def auth_issuer():
    value=os.environ.get("AUTH0_ISSUER","")
    u=urlsplit(value)
    if u.scheme=="https" and u.hostname and u.hostname.endswith(".auth0.com") and u.netloc==u.hostname and u.path=="/" and not u.query and not u.fragment:
        return value
    return ""
oauth.register(name="auth0",client_cls=HomePilotOAuth2App,client_id=os.environ.get("AUTH0_CLIENT_ID"),client_secret=os.environ.get("AUTH0_CLIENT_SECRET"),server_metadata_url=auth_issuer()+".well-known/openid-configuration",client_kwargs={"scope":"openid email","code_challenge_method":"S256","token_endpoint_auth_method":"client_secret_post"})
def configured():
    base=os.environ.get("AUTH_BASE_URL","")
    u=urlsplit(base)
    return bool(len(app.secret_key or "")>=32 and auth_issuer() and os.environ.get("AUTH0_CLIENT_ID") and os.environ.get("AUTH0_CLIENT_SECRET") and os.environ.get("DATABASE_URL","").strip() and u.scheme=="https" and u.netloc and not u.username and not u.password and not u.path and not u.query and not u.fragment)
def verified(info):
    return bool(isinstance(info,Mapping) and auth_issuer() and info.get("iss")==auth_issuer() and info.get("email_verified") is True and isinstance(info.get("sub"),str) and info["sub"].startswith("google-oauth2|") and len(info["sub"])>len("google-oauth2|"))
def identity_key(info):
    return info["iss"]+"#"+info["sub"]
def authorized(info):
    return verified(info) and is_owner(identity_key(info))
def establish_owner(info):
    session.clear()
    session.permanent=True
    session["owner"]={"sub":info["sub"],"iss":info["iss"],"email_verified":True}
    session["logout_csrf"]=secrets.token_urlsafe(32)
@app.before_request
def protect():
    if not configured():
        return Response("Google owner access not configured",503)
    if request.host != urlsplit(os.environ["AUTH_BASE_URL"]).netloc:
        if request.path == "/mcp":
            return Response("Misdirected request",421)
        return redirect(os.environ["AUTH_BASE_URL"]+"/login")
    if request.endpoint == "remote_mcp":
        return
    if request.endpoint in {"login","callback","bootstrap"}:
        return
    try:
        allowed=authorized(session.get("owner"))
    except Exception:
        return Response("Owner storage unavailable",503)
    if not allowed:
        return (jsonify(error="Owner authentication required"),401) if request.path.startswith("/api/") else redirect("/login")
@app.get("/login")
def login():
    if request.args.get("start")!="1":
        return page(LOGIN, 'Sign in')
    session.clear()
    try:
        return oauth.auth0.authorize_redirect(os.environ["AUTH_BASE_URL"]+"/auth/callback",connection="google-oauth2",prompt="login",nonce=secrets.token_urlsafe(32))
    except Exception:
        session.clear()
        return auth_error('start', 503)
def auth_error(stage, status=401, exc=None):
    # Log only fixed stages and exception class identifiers, never exception messages.
    kind=type(exc).__name__ if exc is not None else "none"
    reference="HP-"+stage.upper()
    app.logger.warning("HomePilot auth stage=%s kind=%s",stage,kind if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}",kind) else "other")
    messages={"start":"The sign-in service could not be reached. Please try again.","callback":"Your sign-in could not be completed. Please start a fresh sign-in.","token":"The secure sign-in response could not be validated. Please try again.","identity":"This account is not authorised to access HomePilot.","storage":"Owner storage is temporarily unavailable. Please try again.","setup":"Owner setup is not yet configured. Contact the administrator."}
    return page(ERROR,"Sign-in assistance",heading="Google sign-in failed",message=messages[stage],reference=reference),status

@app.get("/auth/callback")
def callback():
    if not request.args.get("state") or not request.args.get("code"):
        session.clear()
        return auth_error("callback")
    try:
        token=oauth.auth0.authorize_access_token()
        if not isinstance(token, Mapping):
            raise TypeError("Unexpected token response type")
    except Exception as exc:
        session.clear()
        return auth_error("token",exc=exc)
    info=token.get("userinfo")
    if not token.get("id_token") or not verified(info):
        session.clear()
        return auth_error("identity",403)
    try:
        current=owner_subject()
    except Exception as exc:
        session.clear()
        return auth_error("storage",503,exc)
    if current is None:
        session.clear()
        if not bootstrap_configured():
            return auth_error("setup",503)
        session["pending_owner"]={"sub":info["sub"],"iss":info["iss"],"email_verified":True}
        session["bootstrap_csrf"]=secrets.token_urlsafe(32)
        session["bootstrap_deadline"]=int(__import__("time").time())+300
        return redirect("/bootstrap")
    if current!=identity_key(info):
        session.clear()
        return auth_error("identity",403)
    establish_owner(info)
    return redirect("/")
@app.route("/bootstrap",methods=["GET","POST"])
def bootstrap():
    info=session.get("pending_owner")
    if not bootstrap_configured():
        session.clear()
        return auth_error("setup",503)
    if not verified(info) or session.get("bootstrap_deadline",0)<__import__("time").time():
        session.clear()
        return redirect("/login")
    try:
        if owner_subject() is not None:
            session.clear()
            return Response("Ownership already registered",403)
        if request.method=="GET":
            return page(BOOTSTRAP, 'Owner setup')
        expected=session.get("bootstrap_csrf","")
        if not expected or not hmac.compare_digest(expected.encode(),request.form.get("csrf","").encode()):
            return Response("Invalid setup request",403)
        if not claim_owner(identity_key(info),request.form.get("token","")):
            session.clear()
            return Response("Owner registration denied; sign in again",403)
        establish_owner(info)
        return redirect("/")
    except Exception:
        session.clear()
        return Response("Owner storage unavailable",503)
@app.post("/logout")
def logout():
    expected=session.get("logout_csrf","")
    supplied=request.form.getlist("csrf")
    if (not isinstance(expected,str) or not expected or not expected.isascii()
            or len(supplied)!=1 or not supplied[0].isascii()
            or not hmac.compare_digest(expected,supplied[0])):
        return Response("Invalid logout request",403)
    session.clear()
    return redirect("/login")
@app.after_request
def secure(response):
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response
def free_confirmed():
    return free_entitlement_confirmed()
@app.route("/mcp",methods=["GET","POST","DELETE"],provide_automatic_options=False)
def remote_mcp():
    return handle_remote_mcp(owner_subject, auth_issuer())

@app.get("/api/diagnostics")
def diagnostics():
    return jsonify(setup_status(free_confirmed()))
@app.get("/api/devices")
def devices():
    if not free_confirmed():
        return jsonify(error="Free entitlement not confirmed"),409
    try:
        return jsonify(devices=list_devices())
    except Exception:
        return jsonify(error="Discovery failed; verify account linking and diagnostics"),502
def read_device_details():
    if not free_confirmed():
        return None, "Free entitlement not confirmed", 409
    ids = request.args.getlist("device_id")
    if len(ids) != 1 or not valid_device_id(ids[0]):
        return None, "A valid device identifier is required", 400
    try:
        return device_details(ids[0]), None, 200
    except DeviceNotLinked:
        return None, "Device not found in the linked account", 404
    except Exception:
        return None, "Device details unavailable; verify connection and try again", 502

@app.get("/api/device")
def device_api():
    details, error, code = read_device_details()
    return (jsonify(error=error) if error else jsonify(details)), code

@app.get("/device")
def device_view():
    details, error, code = read_device_details()
    return page(DEVICE, "Device details", dashboard=True, details=details, error=error), code

@app.get("/")
def dashboard():
    checked=request.args.get("check")=="1"
    result=setup_status(free_confirmed()) if checked else {"stage":"Not checked","next":"Run a read-only connection check."}
    inventory=[]; error=None
    if checked and result["stage"]=="discovered":
        try: inventory=list_devices()
        except Exception: error="Device discovery failed."
    elif checked and result["stage"]!="no_devices":
        error="Complete the connection setup first."
    return page(DASHBOARD,'Overview',dashboard=True,stage=result["stage"],next_action=result["next"],inventory=inventory,error=error,checked=checked)
