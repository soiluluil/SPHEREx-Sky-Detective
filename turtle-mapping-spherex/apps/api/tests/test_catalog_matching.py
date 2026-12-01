import asyncio

from astropy.coordinates import SkyCoord
from astropy import units as u

from app import catalogs


def test_gaia_position_is_proper_motion_propagated_to_observation_epoch():
    result = catalogs._propagate_gaia({
        "ra": "10", "dec": "20", "pmra": "1000", "pmdec": "-500",
        "ra_error": "0.2", "dec_error": "0.3",
    }, "2026-01-01T00:00:00Z")
    initial = SkyCoord(ra=10*u.deg, dec=20*u.deg)
    moved = SkyCoord(ra=result["ra"]*u.deg, dec=result["dec"]*u.deg)
    east, north = initial.spherical_offsets_to(moved)
    assert result["epoch_propagated"] is True
    assert result["reference_epoch"] == 2016.0
    assert abs(east.to_value(u.arcsec)-10) < .02
    assert abs(north.to_value(u.arcsec)+5) < .02


def test_catalog_match_is_one_to_one_and_wraps_right_ascension():
    detections = [{"id": "a", "ra": 359.9999, "dec": 0}, {"id": "b", "ra": .0001, "dec": 0}]
    catalog_rows = [{"id": "gaia-1", "label": "Gaia source", "ra": .0000, "dec": 0}]
    result = catalogs.crossmatch_sources(detections, catalog_rows, tolerance_arcsec=1)
    assert len(result["matches"]) == 1
    selected = result["matches"][0]["detection_index"]
    assert selected in {0, 1}
    assert result["unmatched_detections"] == [1-selected]
    assert result["matches"][0]["separation_arcsec"] < 1


def test_catalog_uncertainties_expand_match_radius_to_three_sigma():
    result = catalogs.crossmatch_sources(
        [{"id": "det", "ra": 0.0, "dec": 0.0}],
        [{"id": "gaia", "ra": 10 / 3600, "dec": 0.0,
          "position_error_ra_mas": 4000, "position_error_dec_mas": 3000}],
        tolerance_arcsec=2,
    )
    assert len(result["matches"]) == 1
    assert result["matches"][0]["accepted_tolerance_arcsec"] == 15


def test_gaia_query_expands_cone_then_filters_at_propagated_epoch(monkeypatch):
    observed = {}

    async def fake_tap(client, url, query):
        observed["query"] = query
        return [{"source_id": "high-pm", "ra": "0.0027777778", "dec": "0", "ra_error": "0.1",
                 "dec_error": "0.1", "phot_g_mean_mag": "12", "bp_rp": "1", "pmra": "-1000", "pmdec": "0"}]

    monkeypatch.setattr(catalogs, "_tap", fake_tap)
    result = asyncio.run(catalogs.query_catalog("gaia", 0.0, 0.0, .0001, "2026-01-01T00:00:00Z"))
    assert "0.0278" in observed["query"]
    assert result["count"] == 1
    assert result["rows"][0]["epoch_propagated"] is True
    assert min(result["rows"][0]["ra"], 360-result["rows"][0]["ra"]) < .0001
