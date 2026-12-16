"""Opt-in, stateless JSON-only MCP transport for owner-authorized read-only clients."""
import hashlib
import hmac
import json
import os
import re

from flask import jsonify, request, Response
from homepilot import (connection_check, list_devices, device_details,
                       DeviceNotLinked, FreeEntitlementRequired)

PROTOCOLS = ("2025-03-26", "2025-06-18", "2025-11-25")
MAX_BODY = 16384
EMPTY = {"type": "object", "properties": {}, "additionalProperties": False}
TOOLS = [
    {"name": "connection_check", "description": "Check read-only provider readiness.",
     "inputSchema": EMPTY, "annotations": {"readOnlyHint": True, "destructiveHint": False}},
    {"name": "list_devices", "description": "List devices in the linked account.",
     "inputSchema": EMPTY, "annotations": {"readOnlyHint": True, "destructiveHint": False}},
    {"name": "device_details", "description": "Read status and capabilities of a linked device.",
     "inputSchema": {"type": "object", "properties": {"device_id": {"type": "string", "minLength": 1, "maxLength": 256}},
                     "required": ["device_id"], "additionalProperties": False},
     "annotations": {"readOnlyHint": True, "destructiveHint": False}},
]


def rpc_error(identifier, code, message, status=200):
    return jsonify(jsonrpc="2.0", id=identifier, error={"code": code, "message": message}), status


def rpc_result(identifier, result):
    return jsonify(jsonrpc="2.0", id=identifier, result=result)


def tool_result(identifier, value, error=False):
    return rpc_result(identifier, {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=True)}],
                                   "isError": error})


def valid_device_id(value):
    return (isinstance(value, str) and 0 < len(value) <= 256
            and all(ord(c) >= 32 and ord(c) != 127 and not 0xD800 <= ord(c) <= 0xDFFF for c in value))


def handle_remote_mcp(owner_subject, issuer):
    # Separate owner-approved credential, never reuse dashboard cookies or bootstrap secrets.
    expected = os.environ.get("HOMEPILOT_MCP_TOKEN_SHA256", "")
    subject = os.environ.get("HOMEPILOT_MCP_OWNER_SUBJECT", "")
    if (os.environ.get("HOMEPILOT_MCP_ENABLED") != "true"
            or not re.fullmatch(r"[a-f0-9]{64}", expected)
            or not issuer or not subject.startswith(issuer + "#google-oauth2|")
            or len(subject) <= len(issuer + "#google-oauth2|")):
        return jsonify(error="Remote MCP is not enabled"), 503
    origin = request.headers.get("Origin")
    if origin is not None and origin != os.environ.get("AUTH_BASE_URL"):
        return jsonify(error="Origin denied"), 403
    authorization = request.headers.get("Authorization", "")
    match = re.fullmatch(r"Bearer ([A-Za-z0-9_-]{43,128})", authorization, re.ASCII)
    if not match or not hmac.compare_digest(hashlib.sha256(match[1].encode("ascii")).hexdigest(), expected):
        return jsonify(error="Remote MCP authentication required"), 401, {"WWW-Authenticate": "Bearer"}
    try:
        if owner_subject() != subject:
            return jsonify(error="Remote MCP owner authorization required"), 403
    except Exception:
        return jsonify(error="Owner storage unavailable"), 503
    if request.method != "POST":
        return Response(status=405, headers={"Allow": "POST"})
    if request.headers.get("Mcp-Session-Id") is not None:
        return jsonify(error="Sessions are not supported"), 400
    version = request.headers.get("MCP-Protocol-Version")
    if version is not None and version not in PROTOCOLS:
        return jsonify(error="Unsupported MCP protocol version"), 400
    if request.mimetype != "application/json":
        return jsonify(error="JSON content required"), 415
    if request.accept_mimetypes["application/json"] == 0:
        return jsonify(error="JSON response acceptance required"), 406
    request.max_content_length = MAX_BODY
    if request.content_length is not None and request.content_length > MAX_BODY:
        return jsonify(error="Request too large"), 413
    try:
        payload = request.get_json(silent=True)
    except Exception:
        return jsonify(error="Invalid or oversized request"), 400
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return rpc_error(None, -32600, "Invalid request", 400)
    identifier = payload.get("id")
    method = payload.get("method")
    params = payload.get("params", {})
    if ("id" in payload and (type(identifier) not in (str, int))) or not isinstance(method, str) or not isinstance(params, dict):
        return rpc_error(None, -32600, "Invalid request", 400)
    if "id" not in payload:
        # Notifications must never dispatch tools, even if malformed or forged.
        return Response(status=202)
    if method == "initialize":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str):
            return rpc_error(identifier, -32602, "Invalid protocol version")
        return rpc_result(identifier, {"protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[-1],
                                       "capabilities": {"tools": {}},
                                       "serverInfo": {"name": "HomePilot", "version": "1.0.0"}})
    if method == "ping":
        return rpc_result(identifier, {})
    if method == "tools/list":
        return rpc_result(identifier, {"tools": TOOLS})
    if method != "tools/call":
        return rpc_error(identifier, -32601, "Method not found")
    name, arguments = params.get("name"), params.get("arguments", {})
    if not isinstance(name, str) or not isinstance(arguments, dict):
        return rpc_error(identifier, -32602, "Invalid tool arguments")
    try:
        if name == "connection_check" and not arguments:
            value = connection_check()
        elif name == "list_devices" and not arguments:
            value = list_devices()
        elif name == "device_details" and set(arguments) == {"device_id"} and valid_device_id(arguments["device_id"]):
            value = device_details(arguments["device_id"])
        else:
            return rpc_error(identifier, -32602, "Unknown read-only tool or invalid arguments")
        return tool_result(identifier, value)
    except FreeEntitlementRequired:
        return tool_result(identifier, {"error": "Free entitlement not confirmed"}, True)
    except DeviceNotLinked:
        return tool_result(identifier, {"error": "Device not linked to configured account"}, True)
    except Exception:
        return tool_result(identifier, {"error": "Provider read unavailable"}, True)
