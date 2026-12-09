import json
import os
import threading
from datetime import datetime, timezone
from typing import Any

from flask import Flask, jsonify, render_template
import paho.mqtt.client as mqtt

TOPICS: dict[str, str] = {
    "arduino/thermo": "thermo",
    "arduino/distance": "distance",
    "arduino/knob": "knob",
    "arduino/movement": "movement",
    "arduino/buttons": "buttons",
    "room/temp": "thermo",
    "room/humidity": "humidity",
    "room/light": "light",
    "room/motion": "movement",
    "room/fan": "fan",
}

PRIMARY_SENSORS: tuple[str, ...] = (
    "thermo",
    "distance",
    "knob",
    "movement",
    "buttons",
)

app = Flask(__name__)
state_lock = threading.Lock()

mqtt_state: dict[str, Any] = {
    "connected": False,
    "status": "disconnected",
    "last_updated": None,
    "sensors": {name: None for name in PRIMARY_SENSORS},
}


def parse_payload(raw_bytes: bytes) -> Any:
    text = raw_bytes.decode("utf-8").strip()
    if text == "":
        raise ValueError("Empty payload")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        lowered = text.lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
        if lowered in ("null", "none"):
            return None
        try:
            if "." in text:
                return float(text)
            return int(text)
        except ValueError:
            return text


def handle_mqtt_message(topic: str, raw_payload: bytes) -> bool:
    sensor_key = TOPICS.get(topic)
    if sensor_key is None:
        return False

    try:
        value = parse_payload(raw_payload)
    except (UnicodeDecodeError, ValueError):
        return False

    now_iso = datetime.now(timezone.utc).isoformat()
    with state_lock:
        mqtt_state["sensors"][sensor_key] = value
        mqtt_state["last_updated"] = now_iso
    return True


def set_mqtt_connection_status(connected: bool, status: str) -> None:
    with state_lock:
        mqtt_state["connected"] = connected
        mqtt_state["status"] = status


def get_state_snapshot() -> dict[str, Any]:
    with state_lock:
        return {
            "connected": mqtt_state["connected"],
            "status": mqtt_state["status"],
            "last_updated": mqtt_state["last_updated"],
            "sensors": dict(mqtt_state["sensors"]),
        }


def create_mqtt_client(
    broker_host: str,
    broker_port: int,
    topics: dict[str, str] | None = None,
) -> mqtt.Client:
    subscribed_topics = list((topics or TOPICS).keys())
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.reconnect_delay_set(min_delay=1, max_delay=15)

    def on_connect(client_instance: mqtt.Client, _userdata: Any, _flags: Any, rc: Any, _properties: Any = None) -> None:
        code = getattr(rc, "value", rc)
        if code == 0:
            set_mqtt_connection_status(True, "connected")
            for topic_name in subscribed_topics:
                client_instance.subscribe(topic_name)
        else:
            set_mqtt_connection_status(False, f"error ({code})")

    def on_disconnect(_client_instance: mqtt.Client, _userdata: Any, _disconnect_flags: Any, rc: Any, _properties: Any = None) -> None:
        code = getattr(rc, "value", rc)
        if code == 0:
            set_mqtt_connection_status(False, "disconnected")
        else:
            set_mqtt_connection_status(False, "reconnecting")

    def on_message(_client_instance: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
        handle_mqtt_message(msg.topic, msg.payload)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.connect_async(broker_host, broker_port, keepalive=60)
    return client


def start_mqtt_background(
    broker_host: str | None = None,
    broker_port: int | None = None,
) -> mqtt.Client:
    host = broker_host or os.getenv("MQTT_HOST", "172.17.0.1")
    port = broker_port or int(os.getenv("MQTT_PORT", "1883"))
    set_mqtt_connection_status(False, "connecting")
    client = create_mqtt_client(host, port)
    client.loop_start()
    return client


@app.route("/")
def index() -> str:
    return render_template("index.html")


@app.route("/api/state")
def api_state():
    return jsonify(get_state_snapshot())


if __name__ == "__main__":
    start_mqtt_background()
    web_host = os.getenv("WEB_HOST", "0.0.0.0")
    web_port = int(os.getenv("WEB_PORT", "5000"))
    app.run(host=web_host, port=web_port)
