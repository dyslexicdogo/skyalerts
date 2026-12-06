"""Specification of the NOAA Kp fetcher, written before the implementation.

No test touches the network. Parsing is tested against a small reply that follows the shape
of the real file (a list of objects with time_tag, kp, observed and noaa_scale).
"""

from datetime import datetime, timezone

import pytest

from skyalerts.astro import SkyWindow
from skyalerts.fetchers import KpError, fetch_kp, parse_kp
from skyalerts.windows import assemble_windows

UTC = timezone.utc
KP_URL = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json"


def block(hour):
    return datetime(2026, 12, 5, hour, tzinfo=UTC)


def entry(hour, kp, label, scale=None):
    time_tag = f"2026-12-05T{hour:02d}:00:00"
    return {"time_tag": time_tag, "kp": kp, "observed": label, "noaa_scale": scale}


def sample_payload():
    """A fresh reply with one entry of each kind, and one with no value."""
    return [
        entry(0, 4.0, "observed"),
        entry(3, 2.67, "estimated"),
        entry(6, 5.33, "predicted", "G1"),
        entry(9, None, "predicted"),
    ]


def test_blocks_are_keyed_by_utc_start_time_and_hold_the_kp_value():
    assert parse_kp(sample_payload()) == {block(0): 4.0, block(3): 2.67, block(6): 5.33}


def test_observed_estimated_and_predicted_values_are_all_kept():
    # The three entries above carry all three labels, and all three appear in the result.
    assert len(parse_kp(sample_payload())) == 3


def test_an_entry_with_a_null_kp_is_left_out_as_missing():
    assert block(9) not in parse_kp(sample_payload())


def test_a_reply_that_is_not_a_list_is_rejected():
    with pytest.raises(KpError):
        parse_kp({"error": "something went wrong"})


def test_an_empty_list_is_rejected():
    with pytest.raises(KpError):
        parse_kp([])


def test_an_entry_without_a_time_tag_is_rejected():
    payload = sample_payload()
    del payload[1]["time_tag"]
    with pytest.raises(KpError):
        parse_kp(payload)


def test_a_kp_that_is_not_a_number_is_rejected():
    payload = sample_payload()
    payload[1]["kp"] = "n/a"
    with pytest.raises(KpError):
        parse_kp(payload)


def test_fetch_kp_requests_the_noaa_url_and_parses_the_reply():
    requested = []

    def fake_get(url):
        requested.append(url)
        return sample_payload()

    assert fetch_kp(http_get=fake_get) == {block(0): 4.0, block(3): 2.67, block(6): 5.33}
    assert requested == [KP_URL]


def test_the_parsed_forecast_plugs_straight_into_the_assembler():
    window = SkyWindow(start=block(7), sun_altitude=-30.0, moon_altitude=0.0, moon_illumination=0.0)
    measurements = assemble_windows([window], {}, kp=parse_kp(sample_payload()))[0].measurements
    assert measurements["kp"] == 5.33  # 07:00 lies in the 06:00 block
