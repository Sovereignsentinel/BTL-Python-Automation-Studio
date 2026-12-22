from pathlib import Path
import io

import app as studio


def make_client(tmp_path):
    application = studio.create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "AUTH_USERNAME": "operator",
        "AUTH_PASSWORD": "test-password",
        "DB_PATH": str(tmp_path / "studio.sqlite3"),
        "JOBS_DIR": str(tmp_path / "jobs"),
        "SCRAPER_ALLOWED_HOSTS": {"example.com"},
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



def test_cleaner_upload_route_passes_email_validation_options(tmp_path, monkeypatch):
    client = make_client(tmp_path)
    auth = ("operator", "test-password")
    dashboard = client.get("/", auth=auth)
    assert dashboard.status_code == 200
    with client.session_transaction() as session:
        csrf = session["csrf"]

    # Run the submitted background task synchronously so this route test is deterministic.
    monkeypatch.setattr(
        studio.EXECUTOR,
        "submit",
        lambda function, *args, **kwargs: function(*args, **kwargs),
    )
    csv_data = (
        "name,email\n"
        "Ada,ada@example.com\n"
        "Grace,grace.hopper@example.org\n"
        "Edsger,edsger@example.net\n"
        "Alan,alan.example.com\n"
        "Katherine,katherine@@example.com\n"
    )
    response = client.post(
        "/jobs/cleaner",
        data={
            "csrf_token": csrf,
            "validate_email": "on",
            "email_column": "email",
            "file": (io.BytesIO(csv_data.encode("utf-8")), "email-test.csv"),
        },
        content_type="multipart/form-data",
        auth=auth,
    )
    assert response.status_code == 302

    with studio.connect(Path(client.application.config["DB_PATH"])) as db:
        job = db.execute("SELECT * FROM jobs").fetchone()
    assert job is not None
    assert job["status"] == "completed"
    import json
    summary = json.loads(job["result_json"])
    assert summary["rows_read"] == 5
    assert summary["rows_written"] == 3
    assert summary["rows_rejected"] == 2
    assert summary["invalid_emails"] == 2
    assert summary["rows_accounted_for"] == 5



def test_scraper_host_allowlist_requires_exact_hostname():
    assert studio.host_is_allowlisted("example.com", {"example.com"})
    assert studio.host_is_allowlisted("EXAMPLE.COM.", {"example.com"})
    assert not studio.host_is_allowlisted("sub.example.com", {"example.com"})
    assert not studio.host_is_allowlisted("example.com.evil.test", {"example.com"})
    assert not studio.host_is_allowlisted("example.com", set())


def test_scraper_submission_rejects_host_not_on_operator_allowlist(tmp_path):
    client = make_client(tmp_path)
    auth = ("operator", "test-password")
    client.get("/", auth=auth)
    with client.session_transaction() as session:
        csrf = session["csrf"]
    response = client.post(
        "/jobs/scraper",
        data={
            "csrf_token": csrf,
            "url": "https://not-approved.example/catalog",
            "fields": "title=h1",
            "max_pages": "1",
        },
        auth=auth,
    )
    assert response.status_code == 403
