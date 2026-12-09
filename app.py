from paho.mqtt.enums import CallbackAPIVersion
import os
import json
import threading
import paho.mqtt.client as mqtt
from flask import Flask, jsonify, render_template

app = Flask(__name__)

# MQTT configuration
MQTT_HOST = os.getenv('MQTT_HOST', '127.0.0.1')
MQTT_PORT = int(os.getenv('MQTT_PORT', 1883))

# Shared state
shared_state = {
    'temp': None,
    'humidity': None,
    'light': None,
    'motion': None,
    'fan': None
}
lock = threading.Lock()

def on_connect(client, userdata, flags, reason_code, properties):
    print(f"Connected with result code {reason_code}")
    client.subscribe('room/temp')
    client.subscribe('room/humidity')
    client.subscribe('room/light')
    client.subscribe('room/motion')
    client.subscribe('room/fan')

def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload.decode('utf-8')
    
    if topic == 'room/temp':
        with lock:
            shared_state['temp'] = float(payload)
    elif topic == 'room/humidity':
        with lock:
            shared_state['humidity'] = float(payload)
    elif topic == 'room/light':
        with lock:
            shared_state['light'] = float(payload)
    elif topic == 'room/motion':
        with lock:
            shared_state['motion'] = int(payload)
    elif topic == 'room/fan':
        with lock:
            shared_state['fan'] = payload

# MQTT client
client = mqtt.Client(CallbackAPIVersion.VERSION2, client_id="RoomIoT",)
client.on_connect = on_connect
client.on_message = on_message

# Connect to MQTT broker
try:
    client.connect_async(MQTT_HOST, MQTT_PORT)
except Exception as exc:
    print(f'MQTT initial connect warning: {exc}')

# Start MQTT client loop
client.loop_start()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/state')
def get_state():
    with lock:
        return jsonify(shared_state)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
