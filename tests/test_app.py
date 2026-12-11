import json
from types import SimpleNamespace

import pytest

import app as app_module


@pytest.fixture(autouse=True)
def _clean_state():
    app_module.reset_state(connected=False)
    yield
    app_module.reset_state(connected=False)


def test_index_route():
    client = app_module.app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"Arduino Sensor Dashboard" in response.data


def test_api_sensors_initial_state():
    client = app_module.app.test_client()
    response = client.get("/api/sensors")
    assert response.status_code == 200
    body = response.get_json()
    assert body["connected"] is False
    assert "broker" in body
    assert set(body["sensors"].keys()) == {
        "movement",
        "thermo",
        "distance",
        "knob",
        "buttons",
    }
    for item in body["sensors"].values():
        assert item["data"] == {}
        assert item["updated"] is None


def test_api_state_alias_matches_sensors():
    client = app_module.app.test_client()
    assert client.get("/api/state").get_json() == client.get("/api/sensors").get_json()


def test_handle_valid_json_messages_for_all_five_topics():
    assert app_module.handle_sensor_message(
        "arduino/thermo",
        json.dumps({"temperature": 24.5, "humidity": 49.0}).encode("utf-8"),
        timestamp=100.0,
    )
    assert app_module.handle_sensor_message(
        "arduino/distance",
        json.dumps({"distance_mm": 250}).encode("utf-8"),
        timestamp=101.0,
    )
    assert app_module.handle_sensor_message(
        "arduino/knob",
        json.dumps({"value": 7, "pressed": True}).encode("utf-8"),
        timestamp=102.0,
    )
    assert app_module.handle_sensor_message(
        "arduino/buttons",
        json.dumps({"A": True, "B": False, "C": False}).encode("utf-8"),
        timestamp=103.0,
    )
    assert app_module.handle_sensor_message(
        "arduino/movement",
        json.dumps({"roll": 1.2, "pitch": -0.5, "yaw": 0.3}).encode("utf-8"),
        timestamp=104.0,
    )

    snapshot = app_module.get_sensors_snapshot()
    assert snapshot["sensors"]["thermo"]["data"] == {"temperature": 24.5, "humidity": 49.0}
    assert snapshot["sensors"]["thermo"]["updated"] == 100.0
    assert snapshot["sensors"]["distance"]["data"] == {"distance_mm": 250}
    assert snapshot["sensors"]["knob"]["data"] == {"value": 7, "pressed": True}
    assert snapshot["sensors"]["buttons"]["data"] == {"A": True, "B": False, "C": False}
    assert snapshot["sensors"]["movement"]["data"] == {"roll": 1.2, "pitch": -0.5, "yaw": 0.3}


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"   ",
        b"23.5",
        b"{not-json",
        b"[1, 2, 3]",
        b"\xff\xfe",
    ],
)
def test_handle_invalid_payloads_are_ignored(payload):
    assert app_module.handle_sensor_message("arduino/thermo", payload, timestamp=200.0) is False
    snapshot = app_module.get_sensors_snapshot()
    assert snapshot["sensors"]["thermo"]["data"] == {}
    assert snapshot["sensors"]["thermo"]["updated"] is None


def test_unsupported_topic_is_ignored():
    assert app_module.handle_sensor_message(
        "arduino/other",
        b'{"value": 1}',
        timestamp=300.0,
    ) is False
    snapshot = app_module.get_sensors_snapshot()
    for item in snapshot["sensors"].values():
        assert item["data"] == {}
        assert item["updated"] is None


def test_on_connect_subscribes_to_five_topics_on_success():
    class DummyClient:
        def __init__(self):
            self.subscribed = []

        def subscribe(self, topic):
            self.subscribed.append(topic)

    dummy = DummyClient()
    ok_rc = SimpleNamespace(is_failure=lambda: False)
    app_module.on_connect(dummy, None, None, ok_rc, None)

    assert app_module.get_sensors_snapshot()["connected"] is True
    assert dummy.subscribed == [
        "arduino/movement",
        "arduino/thermo",
        "arduino/distance",
        "arduino/knob",
        "arduino/buttons",
    ]