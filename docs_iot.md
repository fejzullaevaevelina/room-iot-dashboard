# Room IoT Monitoring Dashboard Requirements
- MQTT Broker: host from env MQTT_HOST (default 127.0.0.1), port from env MQTT_PORT (default 1883).
- Topics: room/temp (C), room/humidity (%), room/light (lux), room/motion (0/1), room/fan (ON/OFF).
- Thread safety: protect shared state with threading.Lock.
- Resilience: auto-reconnect on disconnect, ignore malformed JSON/payloads and unsupported topics, work when no data arrived yet.
- Web UI: Flask "/" route with JS fetch('/api/state') polling without page reload, displaying MQTT connection status and all 5 sensors.
- Testing: pytest unit tests without requiring a live MQTT broker or hardware.
