from pathlib import Path

import app as studio


def make_client(tmp_path):
    application = studio.create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "AUTH_USERNAME": "operator",
        "AUTH_PASSWORD": "test-password",
        "DB_PATH": str(tmp_path / "studio.sqlite3"),
        "JOBS_DIR": str(tmp_path / "jobs"),
    })
    return application.test_client()


def test_health_endpoint_is_available_without_login(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_dashboard_requires_authentication(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/").status_code == 401


def test_dashboard_loads_with_operator_credentials(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/", auth=("operator", "test-password"))
    assert response.status_code == 200
    assert b"BTL" in response.data
    assert b"Data Cleaner" in response.data
    assert b"Public Website Extractor" in response.data


def test_job_api_requires_authentication(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/jobs").status_code == 401


def test_job_api_returns_empty_monitoring_state(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/api/jobs", auth=("operator", "test-password"))
    assert response.status_code == 200
    assert response.json["stats"] == {
        "total": 0, "running": 0, "completed": 0, "failed": 0
    }
    assert response.json["jobs"] == []


def test_cleaner_submission_rejects_missing_csrf_token(tmp_path):
    client = make_client(tmp_path)
    response = client.post(
        "/jobs/cleaner",
        data={},
        auth=("operator", "test-password"),
    )
    assert response.status_code == 400


def test_download_does_not_expose_unknown_job(tmp_path):
    client = make_client(tmp_path)
    response = client.get(
        "/jobs/not-a-real-job/download/output",
        auth=("operator", "test-password"),
    )
    assert response.status_code == 404
