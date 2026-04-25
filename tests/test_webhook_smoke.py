from fastapi.testclient import TestClient
from app.main import app
from app.config import settings


client = TestClient(app)


def test_webhook_smoke():
    update = {"update_id": 1, "message": {"chat": {"id": 123456}, "text": "hello"}}
    # use configured path (default: /telegram/webhook)
    resp = client.post(settings.telegram_webhook_path, json=update)
    assert resp.status_code == 200
