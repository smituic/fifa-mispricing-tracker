from fastapi.testclient import TestClient

from app.main import app

# TRAP: no `with` here. `with TestClient(app)` runs the startup event, which
# calls init_db() and starts the snapshot loop (real database, real API calls).
client = TestClient(app)


def test_root():
    """The app imports, starts routing, and answers at /."""
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "FIFA Mispricing Tracker is running 🚀"}


def test_health():
    """The health check used to see whether the server is up keeps working."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
