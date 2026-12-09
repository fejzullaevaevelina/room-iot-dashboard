import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app


def test_index_route():
    client = app.app.test_client()
    resp = client.get('/')
    assert resp.status_code == 200


def test_api_state_route():
    client = app.app.test_client()
    resp = client.get('/api/state')
    assert resp.status_code == 200
    assert isinstance(resp.get_json(), dict)


def test_mqtt_callbacks_callable():
    assert callable(app.on_connect)
    assert callable(app.on_message)
