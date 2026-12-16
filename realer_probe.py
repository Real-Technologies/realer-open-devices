"""Read-only Realer device bootstrap diagnostic. No physical control."""
import argparse
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

BASE_URL = "https://api.therealer.com"
MAX_RESPONSE = 1_048_576
DEVICE_ID = re.compile(r"cdv_[a-z0-9]{1,128}\Z")
TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{1,4096}\Z")


class ProbeError(Exception):
    """A safe, user-facing diagnostic failure."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_bootstrap(device_id, token, *, opener=None):
    if not isinstance(device_id, str) or not DEVICE_ID.fullmatch(device_id):
        raise ProbeError("Invalid public device ID.")
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise ProbeError("Invalid or missing access token.")
    url = f"{BASE_URL}/iot/v1/devices/{device_id}/bootstrap"
    request = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    if opener is None:
        opener = urllib.request.build_opener(
            NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
        )
    try:
        with opener.open(request, timeout=10) as response:
            if response.status != 200:
                raise ProbeError(f"Unexpected HTTP status: {response.status}")
            raw = response.read(MAX_RESPONSE + 1)
    except urllib.error.HTTPError as error:
        raise ProbeError(f"HTTP error: {error.code}") from None
    except (OSError, urllib.error.URLError):
        raise ProbeError("Network or TLS failure.") from None
    if len(raw) > MAX_RESPONSE:
        raise ProbeError("Response exceeds the size limit.")
    try:
        payload = json.loads(raw)
    except (UnicodeError, ValueError, RecursionError):
        raise ProbeError("Invalid JSON response.") from None
    return summarize(payload, device_id)


def summarize(payload, expected_id):
    """Validate key startup fields; never act on or print the raw catalog."""
    if not isinstance(payload, dict) or type(payload.get("code")) is not int or payload["code"] != 2000:
        raise ProbeError("Bootstrap did not return application success.")
    device, runtime, catalog = (payload.get(key) for key in ("device", "runtime", "catalog"))
    if not all(isinstance(obj, dict) for obj in (device, runtime, catalog)):
        raise ProbeError("Incomplete bootstrap response.")
    if device.get("id") != expected_id:
        raise ProbeError("Bootstrap device identity mismatch.")
    protocols = runtime.get("available_protocols")
    if not isinstance(protocols, list) or not protocols or any(
        not isinstance(p, str) or p not in {"https", "mqtt"} for p in protocols
    ):
        raise ProbeError("Unknown or missing runtime protocol.")
    if device.get("supported_model_api_version") is not True:
        raise ProbeError("Device model API version is not supported.")
    counts = {}
    for key in ("commands", "sensors"):
        items = catalog.get(key)
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise ProbeError(f"Invalid {key} catalog.")
        counts[key] = len(items)
        counts[f"{key}_with_errors"] = sum("error" in item for item in items)
    return {"protocols": sorted(set(protocols)), **counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device-id", default=os.environ.get("REALER_DEVICE_ID"))
    args = parser.parse_args()
    try:
        result = request_bootstrap(args.device_id, os.environ.get("REALER_ACCESS_TOKEN"))
    except ProbeError as error:
        print(f"Probe failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
