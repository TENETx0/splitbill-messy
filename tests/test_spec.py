import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import config, currency_utils, models, notifications
from app.db import get_conn
from app.exceptions import swallow
from app.main import create_app
from app.routes_expenses import _check_expense
from app.routes_groups import _require_name
from app.settlement_engine import balances_for, settle


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "test.db"))
    return TestClient(create_app())


def make_group(client, people=("Dev", "Rhea", "Asha")):
    response = client.post("/groups", json={"name": "Trip", "participants": list(people)})
    return response.json()["id"]


def add(client, group_id, **fields):
    body = {"payer": "Asha", "amount": "100.00", "description": "dinner"}
    body.update(fields)
    return client.post(f"/groups/{group_id}/expenses", json=body)


def test_spec_example_settlement(client):
    group_id = make_group(client)
    assert add(client, group_id).status_code == 201
    transfers = client.get(f"/groups/{group_id}/settlement").json()["transfers"]
    assert transfers == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_odd_paise_are_spread_over_earlier_names():
    expenses = [{"payer": "A", "amount": "10.01", "participants": ["A", "B", "C"]}]
    balances = balances_for(expenses, ["A", "B", "C"])
    assert balances == {"A": 600, "B": -300, "C": -300}
    assert sum(balances.values()) == 0


def test_expense_without_participants_uses_whole_group(client):
    group_id = make_group(client)
    body = add(client, group_id).json()
    assert body["participants"] == ["Dev", "Rhea", "Asha"]


def test_paying_only_for_yourself_has_no_transfer(client):
    group_id = make_group(client)
    add(client, group_id, participants=["Asha"])
    assert client.get(f"/groups/{group_id}/settlement").json() == {"transfers": []}


def test_apostrophe_names_are_stored_as_given(client):
    group_id = make_group(client, ["O'Brien", "Dev"])
    assert client.get(f"/groups/{group_id}").json()["participants"] == ["O'Brien", "Dev"]
    assert add(client, group_id, payer="O'Brien").status_code == 201


def test_missing_group_is_404(client):
    assert client.get("/groups/99").status_code == 404
    assert client.get("/groups/99/settlement").status_code == 404
    assert client.get("/groups/99/summary").status_code == 404
    assert add(client, 99).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"name": " ", "participants": ["A"]},
        {"name": 5, "participants": ["A"]},
        {"name": "x", "participants": []},
        {"name": "x", "participants": "A"},
        {"name": "x", "participants": ["A", ""]},
        {"name": "x", "participants": ["A", "A"]},
    ],
)
def test_bad_groups_are_rejected(client, payload):
    assert client.post("/groups", json=payload).status_code in (400, 422)


@pytest.mark.parametrize(
    "fields",
    [
        {"payer": "Zed"},
        {"payer": 7},
        {"amount": "abc"},
        {"amount": "0.00"},
        {"amount": "-5.00"},
        {"amount": 100},
        {"description": 5},
        {"participants": []},
        {"participants": "Dev"},
        {"participants": ["Nobody"]},
        {"participants": [3]},
        {"participants": ["Dev", "Dev"]},
    ],
)
def test_bad_expenses_are_rejected(client, fields):
    group_id = make_group(client)
    assert add(client, group_id, **fields).status_code in (400, 422)


def test_non_object_expense_body_is_rejected(client):
    group_id = make_group(client)
    response = client.post(f"/groups/{group_id}/expenses", json=[1])
    assert response.status_code in (400, 422)


def test_summary_text(client):
    group_id = make_group(client)
    assert client.get(f"/groups/{group_id}/summary").json()["summary"] == "Trip is settled"
    add(client, group_id)
    text = client.get(f"/groups/{group_id}/summary").json()["summary"]
    assert text == "Trip | Dev pays Asha Rs 34.00 | Rhea pays Asha Rs 33.00"


def test_summary_uses_currency_env(monkeypatch):
    monkeypatch.setenv("CURRENCY", "INR")
    transfers = [{"from": "A", "to": "B", "amount": "1.00"}]
    assert notifications.format_summary("G", transfers) == "G | A pays B INR 1.00"


def test_settle_handles_unequal_balances():
    expenses = [{"payer": "A", "amount": "90.00", "participants": ["A", "B", "C"]}]
    expenses.append({"payer": "B", "amount": "30.00", "participants": ["A", "B", "C"]})
    assert settle(expenses, ["A", "B", "C"]) == [
        {"from": "B", "to": "A", "amount": "10.00"},
        {"from": "C", "to": "A", "amount": "40.00"},
    ]


def test_currency_helpers():
    assert currency_utils.parse_rupees("1.05") == 105
    assert currency_utils.to_float("1.50") == 1.5
    assert currency_utils.round_rupees("2.25") == 2.25
    assert currency_utils.as_money("3.10") == "3.10"
    assert currency_utils.as_money(2.5) == "2.50"
    with pytest.raises(ValueError):
        currency_utils.parse_rupees("1.5")


def test_config_and_models(monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", "x.db")
    monkeypatch.setenv("SPLITBILL_CURRENCY", "USD")
    assert config.database_path() == "x.db"
    assert config.currency_label() == "USD"
    assert models.transfer_payload("A", "B", "1.00") == {"from": "A", "to": "B", "amount": "1.00"}


def test_db_path_falls_back_to_db_path_env(tmp_path, monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "other.db"))
    get_conn().close()
    assert (tmp_path / "other.db").exists()


def test_swallow_maps_errors():
    def boom(error):
        @swallow
        def run():
            raise error

        return run().status_code

    assert boom(LookupError()) == 404
    assert boom(ValueError()) == 400
    assert boom(RuntimeError()) == 500


def test_swallow_lets_http_errors_through():
    @swallow
    def run():
        raise HTTPException(status_code=418)

    with pytest.raises(HTTPException):
        run()


def test_validators_reject_non_objects():
    with pytest.raises(ValueError):
        _require_name([])
    with pytest.raises(ValueError):
        _check_expense([], ["A"])
