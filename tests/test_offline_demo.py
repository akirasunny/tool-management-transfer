"""Regression coverage for the offline demo's JSON output."""

import asyncio
import json

import pytest

from tests.helpers import FROM_ACCOUNT, TO_ACCOUNT, accounts
from tool_governance.demo import run_offline_demo


def test_offline_transfer_demo(capsys: pytest.CaptureFixture[str]) -> None:
    expected_balances = accounts().copy()
    asyncio.run(run_offline_demo())
    output = capsys.readouterr().out
    assert FROM_ACCOUNT not in output and TO_ACCOUNT not in output
    assert "approval_transfer" not in output

    rows = [json.loads(line) for line in output.splitlines()]
    assert [(row["tool_name"], row["code"]) for row in rows[:6]] == [
        ("get_order", "OK"),
        ("create_refund", "APPROVAL_REQUIRED"),
        ("create_refund", "OK"),
        ("create_refund", "INVALID_ARGUMENT"),
        ("run_shell", "DENY_RULE"),
        ("create_refund", "PLAN_MODE_DENIED"),
    ]
    pending, simulation, approved, *audit, summary = rows[6:]
    assert pending["tool_name"] == approved["tool_name"] == "transfer"
    assert (pending["ok"], pending["action"], pending["code"]) == (False, "confirm", "APPROVAL_REQUIRED")
    assert simulation == {"event": "Simulated approval", "tool_name": "transfer"}
    assert (approved["ok"], approved["action"], approved["code"]) == (True, "allow", "OK")
    assert approved["content"] == {
        "txn_id": approved["tool_call_id"][-6:],
        "from": "ACC-A-****3456",
        "to": "ACC-A-****4321",
        "amount": 1_200.0,
        "status": "accepted",
    }

    assert pending["trace_id"] and pending["trace_id"] == approved["trace_id"]
    assert pending["tool_call_id"] != approved["tool_call_id"]
    for row, (result, phase, decision, code) in zip(audit, [
        (pending, "decision", "confirm", "APPROVAL_REQUIRED"),
        (approved, "decision", "allow", "APPROVED"),
        (approved, "execution", "executed", "OK"),
    ], strict=True):
        assert row == {
            "trace_id": result["trace_id"],
            "tool_call_id": result["tool_call_id"],
            "tool_name": "transfer",
            "phase": phase,
            "decision": decision,
            "code": code,
        }

    expected_balances["tenant_a", FROM_ACCOUNT] -= 1_200.0
    expected_balances["tenant_a", TO_ACCOUNT] += 1_200.0
    assert accounts() == expected_balances
    assert summary == {
        "side_effects": {"refund_executions": 1, "shell_executions": 0},
        "audit_records": 11,
    }
