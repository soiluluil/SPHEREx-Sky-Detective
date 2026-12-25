#!/usr/bin/env python3
"""Verify public HTTPS health/security headers and OIDC discovery before release.

This deliberately does not perform an authenticated OIDC login, validate client
credentials, or claim that MFA claims are correctly configured. Those checks
require the operator's real identity-provider tenant and test accounts.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


USER_AGENT = "TurtleMapping-Deployment-Preflight/1.0"


def validate_https_url(value: str, label: str) -> str:
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError(f"{label} must be an absolute HTTPS URL.")
    if parts.username or parts.password:
        raise ValueError(f"{label} must not embed credentials.")
    if parts.hostname.lower() in {"localhost", "127.0.0.1", "::1"} or parts.hostname.endswith(".localhost"):
        raise ValueError(f"{label} must identify the intended remote deployment/provider, not localhost.")
    if parts.fragment:
        raise ValueError(f"{label} must not contain a URL fragment.")
    return value


def fetch_json(url: str, timeout: float) -> tuple[dict, object, int]:
    request = Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        final_url = response.geturl()
        if final_url != url:
            raise ValueError(f"Unexpected redirect while checking {url}: ended at {final_url}")
        payload = json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"{url} did not return a JSON object.")
        return payload, response.headers, response.status


def validate_oidc_document(document: dict, expected_issuer: str | None = None) -> list[str]:
    required = ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri")
    missing = [name for name in required if not isinstance(document.get(name), str) or not document[name]]
    if missing:
        raise ValueError("OIDC discovery document is missing: " + ", ".join(missing))
    issuer = validate_https_url(document["issuer"], "OIDC issuer")
    if expected_issuer and issuer != validate_https_url(expected_issuer, "Expected OIDC issuer"):
        raise ValueError("OIDC issuer does not exactly match the operator-supplied expected issuer.")
    return [
        validate_https_url(document[name], f"OIDC {name}")
        for name in ("authorization_endpoint", "token_endpoint", "jwks_uri")
    ]


def run_preflight(base_url: str, discovery_url: str, expected_issuer: str | None = None,
                  timeout: float = 15.0) -> dict:
    base = validate_https_url(base_url, "Deployment URL")
    base_parts = urlsplit(base)
    if base_parts.path not in ("", "/") or base_parts.query:
        raise ValueError("Deployment URL must be an origin only; do not include a path or query.")
    base = f"{base_parts.scheme}://{base_parts.netloc}"
    discovery = validate_https_url(discovery_url, "OIDC discovery URL")
    host = base_parts.hostname
    port = base_parts.port or 443
    addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    if not addresses:
        raise ValueError("Deployment hostname did not resolve.")

    health_url = base + "/api/v1/health"
    health, headers, status = fetch_json(health_url, timeout)
    if status != 200:
        raise ValueError(f"Health endpoint returned HTTP {status}.")
    required_headers = {
        "strict-transport-security": "max-age",
        "x-content-type-options": "nosniff",
        "content-security-policy": "default-src",
        "cross-origin-opener-policy": "same-origin",
        "cross-origin-embedder-policy": "credentialless",
        "cross-origin-resource-policy": "same-origin",
        "cache-control": "no-store",
    }
    header_results = {
        name: bool(headers.get(name, "") and expected in headers.get(name, "").lower())
        for name, expected in required_headers.items()
    }
    failed_headers = [name for name, ok in header_results.items() if not ok]
    if failed_headers:
        raise ValueError("Missing or incorrect security headers: " + ", ".join(failed_headers))

    oidc, _, oidc_status = fetch_json(discovery, timeout)
    if oidc_status != 200:
        raise ValueError(f"OIDC discovery returned HTTP {oidc_status}.")
    endpoints = validate_oidc_document(oidc, expected_issuer)

    return {
        "status": "PASS",
        "deployment_url": base,
        "resolved_addresses": addresses,
        "health_endpoint": health_url,
        "health_http_status": status,
        "health_payload": health,
        "security_headers": header_results,
        "oidc_discovery_url": discovery,
        "oidc_issuer": oidc["issuer"],
        "oidc_endpoints_https": endpoints,
        "limitations": [
            "TLS certificate validation and DNS resolution were checked by the HTTPS client and resolver.",
            "This check does not perform an authenticated OIDC login or validate client credentials.",
            "MFA AMR/ACR claims, production cookie flags after login, authorization/IDOR, and operator secrets require a real staging test account and independent review.",
            "A public health endpoint PASS is not a production readiness or security certification."
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="Public deployment origin, e.g. https://workbench.example.org")
    parser.add_argument("--oidc-discovery-url", required=True, help="HTTPS OpenID Connect discovery document URL")
    parser.add_argument("--expected-issuer", help="Optional exact issuer value supplied by the IdP administrator")
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args()
    try:
        report = run_preflight(args.base_url, args.oidc_discovery_url, args.expected_issuer, args.timeout)
        print(json.dumps(report, indent=2))
        return 0
    except (ValueError, OSError, HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
