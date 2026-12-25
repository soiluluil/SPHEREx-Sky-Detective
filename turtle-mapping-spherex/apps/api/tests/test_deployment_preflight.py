from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from verify_deployment import validate_https_url, validate_oidc_document


def test_deployment_and_oidc_urls_require_https_and_no_credentials():
    assert validate_https_url("https://workbench.example.org/", "deployment") == "https://workbench.example.org/"
    with pytest.raises(ValueError, match="HTTPS"):
        validate_https_url("http://workbench.example.org", "deployment")
    with pytest.raises(ValueError, match="credentials"):
        validate_https_url("https://user:password@workbench.example.org", "deployment")
    with pytest.raises(ValueError, match="localhost"):
        validate_https_url("https://localhost", "deployment")


def test_oidc_discovery_requires_secure_endpoints_and_exact_issuer():
    document = {
        "issuer": "https://identity.example.org",
        "authorization_endpoint": "https://identity.example.org/authorize",
        "token_endpoint": "https://identity.example.org/token",
        "jwks_uri": "https://identity.example.org/keys",
    }
    assert len(validate_oidc_document(document, "https://identity.example.org")) == 3
    document["issuer"] = "https://identity.example.org/"
    with pytest.raises(ValueError, match="exactly match"):
        validate_oidc_document(document, "https://identity.example.org")
    document["issuer"] = "https://identity.example.org"
    with pytest.raises(ValueError, match="exactly match"):
        validate_oidc_document(document, "https://identity.example.org/other")
    document["token_endpoint"] = "http://identity.example.org/token"
    with pytest.raises(ValueError, match="HTTPS"):
        validate_oidc_document(document)
