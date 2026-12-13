import importlib
import runpy
import tempfile

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "test.db"))
    return TestClient(create_app())


@pytest.mark.parametrize("path", ["", "/settlement", "/summary"])
def test_group_id_beyond_the_database_range_is_404(client, path):
    assert client.get(f"/groups/{10**25}{path}").status_code == 404


@pytest.mark.parametrize("body", ["NaN", "[1e999]", '["\\ud800"]', "{", ""])
def test_unusable_bodies_are_rejected(client, body):
    headers = {"content-type": "application/json"}
    response = client.post("/groups", content=body, headers=headers)
    assert response.status_code == 422


def test_amount_with_non_ascii_digits_is_rejected(client):
    group = client.post("/groups", json={"name": "Trip", "participants": ["Asha"]})
    response = client.post(
        f"/groups/{group.json()['id']}/expenses",
        json={"payer": "Asha", "amount": "1٠.00"},
    )
    assert response.status_code == 400


def test_demo_prints_the_spec_example(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "unused.db"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    runpy.run_module("app.demo", run_name="__main__")
    output = capsys.readouterr().out
    assert "Dev pays Asha ₹34.00" in output
    assert "Rhea pays Asha ₹33.00" in output


def test_importing_the_demo_runs_nothing(capsys):
    importlib.import_module("app.demo")
    assert capsys.readouterr().out == ""
