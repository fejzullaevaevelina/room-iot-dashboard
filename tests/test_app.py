import app as dashboard_app


def setup_function():
    dashboard_app.set_mqtt_connection_status(False, "disconnected")
    with dashboard_app.state_lock:
        dashboard_app.mqtt_state["last_updated"] = None
        for key in dashboard_app.PRIMARY_SENSORS:
            dashboard_app.mqtt_state["sensors"][key] = None


def test_index_and_empty_state_available():
    client = dashboard_app.app.test_client()

    page_resp = client.get("/")
    assert page_resp.status_code == 200
    assert b"Arduino IoT Monitoring Dashboard" in page_resp.data

    state_resp = client.get("/api/state")
    assert state_resp.status_code == 200
    payload = state_resp.get_json()
    assert payload["connected"] is False
    assert payload["sensors"] == {
        "thermo": None,
        "distance": None,
        "knob": None,
        "movement": None,
        "buttons": None,
    }


def test_valid_payload_processing_and_retrieval():
    client = dashboard_app.app.test_client()

    assert dashboard_app.handle_mqtt_message("arduino/thermo", b"23.5") is True
    assert dashboard_app.handle_mqtt_message("arduino/distance", b'{"cm": 42}') is True
    assert dashboard_app.handle_mqtt_message("arduino/knob", b"512") is True
    assert dashboard_app.handle_mqtt_message("arduino/movement", b"true") is True
    assert dashboard_app.handle_mqtt_message("arduino/buttons", b'{"btn1": 1}') is True

    data = client.get("/api/state").get_json()
    assert data["sensors"]["thermo"] == 23.5
    assert data["sensors"]["distance"] == {"cm": 42}
    assert data["sensors"]["knob"] == 512
    assert data["sensors"]["movement"] is True
    assert data["sensors"]["buttons"] == {"btn1": 1}
    assert data["last_updated"] is not None


def test_malformed_payload_and_unsupported_topic_ignored():
    client = dashboard_app.app.test_client()

    assert dashboard_app.handle_mqtt_message("arduino/thermo", b"") is False
    assert dashboard_app.handle_mqtt_message("arduino/knob", b"\xff\xfe\xfd") is False
    assert dashboard_app.handle_mqtt_message("arduino/unknown_sensor", b"123") is False
    assert dashboard_app.handle_mqtt_message("other/topic", b"hello") is False

    data = client.get("/api/state").get_json()
    assert data["sensors"]["thermo"] is None
    assert data["sensors"]["knob"] is None
    assert data["last_updated"] is None
