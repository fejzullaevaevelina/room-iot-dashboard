import copy
import json
import os
import threading
import time
from typing import Any

from flask import Flask, jsonify, render_template
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "192.168.232.253")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("WEB_PORT", "5000"))

TOPICS: tuple[str, ...] = (
    "arduino/movement",
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/buttons",
)

SENSOR_NAMES: tuple[str, ...] = (
    "movement",
    "thermo",
    "distance",
    "knob",
    "buttons",
)

app = Flask(__name__)
lock = threading.Lock()


def _empty_state() -> dict[str, Any]:
    return {
        "connected": False,
        "sensors": {
            name: {"data": {}, "updated": None}
            for name in SENSOR_NAMES
        },
    }


state: dict[str, Any] = _empty_state()


def reset_state(connected: bool = False) -> None:
    with lock:
        fresh = _empty_state()
        fresh["connected"] = connected
        state.clear()
        state.update(fresh)


def set_connection_status(connected: bool) -> None:
    with lock:
        state["connected"] = bool(connected)


def parse_sensor_payload(raw_payload: bytes | str) -> dict[str, Any] | None:
    if isinstance(raw_payload, bytes):
        try:
            try:
                text = raw_payload.decode('utf-8').strip()
            except UnicodeDecodeError:
                return None
        except UnicodeDecodeError:
            return None
    else:
        text = str(raw_payload).strip()

    if not text:
        return None

    try:
        parsed = json.loads(text)
    except ValueError:
        return None

    if not isinstance(parsed, dict):
        return None

    return parsed


def handle_sensor_message(topic: str, raw_payload: bytes | str, timestamp: float | None = None) -> bool:
    if not topic or "/" not in topic:
        return False

    sensor_name = topic.rsplit("/", 1)[-1]
    if sensor_name not in SENSOR_NAMES:
        return False

    parsed_data = parse_sensor_payload(raw_payload)
    if parsed_data is None:
        return False

    updated_at = time.time() if timestamp is None else timestamp
    with lock:
        state["sensors"][sensor_name] = {
            "data": parsed_data,
            "updated": updated_at,
        }
    return True


def get_sensors_snapshot() -> dict[str, Any]:
    with lock:
        snapshot = copy.deepcopy(state)
    snapshot["broker"] = f"{MQTT_HOST}:{MQTT_PORT}"
    return snapshot


def on_connect(client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _properties: Any = None) -> None:
    is_failure = getattr(reason_code, "is_failure", None)
    if callable(is_failure):
        ok = not is_failure()
    else:
        code = getattr(reason_code, "value", reason_code)
        ok = code == 0

    set_connection_status(ok)
    if ok:
        for topic_name in TOPICS:
            client.subscribe(topic_name)
        print("MQTT connected; subscribed to five sensor topics")
    else:
        print("MQTT connection failed:", reason_code)


def on_disconnect(_client: mqtt.Client, _userdata: Any, _disconnect_flags: Any, reason_code: Any, _properties: Any = None) -> None:
    set_connection_status(False)
    print("MQTT disconnected:", reason_code)


def on_message(_client: mqtt.Client, _userdata: Any, message: mqtt.MQTTMessage) -> None:
    if not handle_sensor_message(message.topic, message.payload):
        print("Ignoring invalid payload or unsupported topic:", message.topic)


def create_mqtt_client(
    broker_host: str = MQTT_HOST,
    broker_port: int = MQTT_PORT,
) -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.connect_async(broker_host, broker_port, keepalive=60)
    return client


def start_mqtt(
    broker_host: str | None = None,
    broker_port: int | None = None,
) -> mqtt.Client:
    host = broker_host or os.getenv("MQTT_HOST", MQTT_HOST)
    port = broker_port or int(os.getenv("MQTT_PORT", str(MQTT_PORT)))
    client = create_mqtt_client(host, port)
    client.loop_start()
    return client


@app.get("/")
def home() -> str:
    return render_template("index.html")


@app.get("/api/sensors")
def api_sensors():
    return jsonify(get_sensors_snapshot())


@app.get("/api/state")
def api_state():
    return jsonify(get_sensors_snapshot())


if __name__ == "__main__":
    start_mqtt()
    print(f"Open http://localhost:{WEB_PORT}")
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False, threaded=True)