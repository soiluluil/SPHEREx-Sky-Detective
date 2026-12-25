import asyncio
import httpx
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from app import main, archive
from app.archive import cutout_url


client = TestClient(main.app)


def test_spherex_cloud_mirror_maps_official_ibe_path_to_public_s3_key():
    source = (
        "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/level2/"
        "2025W19_1B/l2b-v27-2026-197/2/"
        "level2_2025W19_1B_0166_1D2_spx_l2b-v27-2026-197.fits"
    )
    assert main._spherex_cloud_object_url(source) == (
        "https://nasa-irsa-spherex.s3.us-east-1.amazonaws.com/dr1/level2/"
        "2025W19_1B/l2b-v27-2026-197/2/"
        "level2_2025W19_1B_0166_1D2_spx_l2b-v27-2026-197.fits"
    )


@pytest.mark.parametrize("source", [
    "http://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/file.fits",
    "https://example.com/ibe/data/spherex/dr1/file.fits",
    "https://irsa.ipac.caltech.edu/ibe/data/spherex/../../secrets.txt",
    "https://irsa.ipac.caltech.edu/ibe/data/spherex/other-release/file.fits",
])
def test_spherex_cloud_mirror_rejects_untrusted_or_unsafe_paths(source):
    with pytest.raises(ValueError):
        main._spherex_cloud_object_url(source)


def test_home_and_admin_pages_include_new_workbench_features():
    home = client.get("/")
    assert home.status_code == 200
    assert 'id="space-scene"' in home.text
    assert 'id="object-name"' in home.text
    assert 'id="wave-min"' in home.text
    assert 'data-catalog="gaia"' in home.text

    admin = client.get("/superadmin")
    assert admin.status_code == 200
    assert "Published FITS image products with RA/Dec metadata appear in public search" in admin.text


def test_health_reports_local_development_dependencies_and_security_headers():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] in {"ok", "degraded"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_session_middleware_never_uses_the_public_development_signing_secret():
    middleware = next(item for item in main.app.user_middleware if item.cls.__name__ == "SessionMiddleware")
    assert middleware.kwargs["secret_key"] != "development-only-session-signing-key-change-me"


def test_public_dataset_preview_is_rate_limited_before_loading_dataset(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "rate_limit", lambda request, scope, limit: calls.append((scope, limit)))
    monkeypatch.setattr(main, "public_dataset", lambda dataset_id: None)

    response = client.get("/api/v1/datasets/example/preview")

    assert response.status_code == 404
    assert calls == [("public-dataset-preview", 20)]


def test_preview_cache_regeneration_is_rate_limited(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "rate_limit", lambda request, scope, limit: calls.append((scope, limit)))

    response = client.get("/api/v1/previews/" + "a" * 64 + "-asinh-050-100.png")

    assert response.status_code == 404
    assert calls == [("image-preview", 30)]


def test_search_rejects_invalid_wavelength_range_before_archive_request():
    response = client.get("/api/v1/search", params={
        "ra": 180, "dec": 0, "wavelength_min_um": 2, "wavelength_max_um": 1,
    })
    assert response.status_code == 422
    assert "Minimum wavelength" in response.json()["detail"]


def test_search_only_accepts_known_detector_arrays():
    response = client.get("/api/v1/search", params={"ra": 180, "dec": 0, "detector": "D7"})
    assert response.status_code == 422


def test_crossmatch_endpoint_returns_one_to_one_candidate_associations():
    response = client.post("/api/v1/crossmatch", json={
        "detections": [{"id": "det-1", "ra": 359.9999, "dec": 0}, {"id": "det-2", "ra": .0001, "dec": 0}],
        "catalog_rows": [{"id": "gaia-1", "label": "Gaia source", "ra": 0, "dec": 0}],
        "tolerance_arcsec": 1,
    })
    assert response.status_code == 200
    assert len(response.json()["matches"]) == 1
    assert response.json()["unmatched_detections"] in ([0], [1])


def test_spectrum_job_rejects_repeated_single_band_frames(monkeypatch):
    async def sources(payload, frame_ids):
        return [{"bytes": b"fixture", "metadata": {"wavelength_min_um": 4.4, "wavelength_max_um": 5.0}}
                for _ in frame_ids]
    monkeypatch.setattr(main, "_selected_sources", sources)
    response = client.post("/api/v1/jobs/spectrum", json={
        "request_id": "spectrum-test", "frame_ids": ["a", "b"], "ra": 180, "dec": 20,
        "radius": 0.05,
    })
    assert response.status_code == 422
    assert "distinct wavelength bands" in response.json()["detail"]


def test_spectrum_job_accepts_distinct_bands(monkeypatch):
    async def sources(payload, frame_ids):
        bands = [(0.75, 1.2), (4.4, 5.0)]
        return [{"bytes": b"fixture", "metadata": {"wavelength_min_um": band[0], "wavelength_max_um": band[1]}}
                for band in bands]
    monkeypatch.setattr(main, "_selected_sources", sources)
    monkeypatch.setattr(main, "_enqueue", lambda background, kind, selected, params: ("fixture-job", "test queue"))
    response = client.post("/api/v1/jobs/spectrum", json={
        "request_id": "spectrum-test", "frame_ids": ["a", "b"], "ra": 180, "dec": 20,
        "radius": 0.05,
    })
    assert response.status_code == 202
    assert response.json()["status_url"].endswith("fixture-job")


def test_tracklet_job_rejects_duplicate_epochs_before_queuing(monkeypatch):
    async def sources(payload, frame_ids):
        meta = {"observation_time_start": "2025-08-16T02:15:11Z"}
        return [{"bytes": b"fixture", "metadata": meta} for _ in frame_ids]
    monkeypatch.setattr(main, "_selected_sources", sources)
    response = client.post("/api/v1/jobs/tracklets", json={
        "request_id": "tracklet-test", "frame_ids": ["a", "b", "c"], "ra": 180, "dec": 20,
        "radius": 0.05,
    })
    assert response.status_code == 422
    assert "three distinct observation times" in response.json()["detail"]

def test_irsa_cutout_url_preserves_only_trusted_authority_and_safe_product_path():
    result = cutout_url(
        "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/level2/sample.fits?mission=spherex",
        180.0, 20.0, 0.05,
    )
    assert result.startswith("https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/level2/sample.fits?")
    assert "center=180.00000000%2C20.00000000" in result
    assert "gzip=false" in result
    assert "mission=spherex" in result


@pytest.mark.parametrize("source", [
    "https://user@irsa.ipac.caltech.edu/ibe/data/spherex/dr1/sample.fits",
    "https://irsa.ipac.caltech.edu:8443/ibe/data/spherex/dr1/sample.fits",
    "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/%2e%2e/private.fits",
    "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1//sample.fits",
    "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1\\\\..\\\\private.fits",
])
def test_irsa_cutout_url_rejects_credentials_nonstandard_ports_and_encoded_traversal(source):
    with pytest.raises(ValueError):
        cutout_url(source, 180.0, 20.0, 0.05)



def test_production_compose_trusts_only_isolated_caddy_proxy_ip():
    compose_path = Path(__file__).resolve().parents[3] / "docker-compose.production.yml"
    content = compose_path.read_text(encoding="utf-8")
    assert '"--forwarded-allow-ips", "172.30.255.3"' in content
    assert 'ipv4_address: 172.30.255.3' in content
    assert 'subnet: 172.30.255.0/28' in content
    assert '"--forwarded-allow-ips", "*"' not in content
    assert "edge:" in content


def test_irsa_search_retries_transient_connect_timeouts(monkeypatch):
    archive._SEARCH_CACHE.clear()
    calls = {"count": 0}

    class FakeResponse:
        status_code = 200
        headers = {"content-type": "text/csv"}
        content = (
            b"access_url,obs_id,s_ra,s_dec,s_fov,t_min,t_max,em_min,em_max,dataproduct_type\\n"
            b"https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/D1_sample.fits,obs-1,322,-5,0.05,60000,60000,1.2e-6,1.3e-6,image\\n"
        )
        def raise_for_status(self):
            return None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, params):
            calls["count"] += 1
            if calls["count"] <= 4:
                raise httpx.ConnectTimeout("temporary IRSA connect timeout")
            return FakeResponse()

    async def no_sleep(_):
        return None

    monkeypatch.setattr(archive.httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(archive.asyncio, "sleep", no_sleep)
    rows, warnings = asyncio.run(archive.search_irsa(322.117265, -5.991964, 0.05, None, None, 200))
    assert calls["count"] == 6
    assert not warnings
    assert rows and rows[0]["detector"] == "D1"
