"""Scripted offline governance demonstration."""

from __future__ import annotations

import json
from dataclasses import replace

from .bootstrap import base_context, build_runtime
from .domain import DecisionAction, PermissionMode, ToolCall, ToolResult
from .tools.state import SIDE_EFFECTS, reset_side_effects


def _print_result(result: ToolResult, *, trace_id: str | None = None) -> None:
    fields = {
        "tool_call_id": result.tool_call_id,
        "tool_name": result.tool_name,
        "ok": result.ok,
        "action": result.action,
        "code": result.code,
        "content": result.content,
    }
    if trace_id is not None:
        fields["trace_id"] = trace_id
    print(json.dumps(fields, ensure_ascii=False, default=str))


async def run_offline_demo() -> None:
    reset_side_effects()
    runtime, approvals, audit = build_runtime()
    context = base_context()
    refund_arguments = {"order_id": "ord_1001", "amount": 399.0, "reason": "The product has quality issues"}

    results = [
        await runtime.invoke(ToolCall("call_01", "get_order", {"order_id": "ord_1001"}), context),
        await runtime.invoke(ToolCall("call_02", "create_refund", refund_arguments), context),
    ]
    approvals.approve("approval_01", context, "create_refund", refund_arguments)
    results.append(
        await runtime.invoke(
            ToolCall("call_03", "create_refund", refund_arguments),
            replace(context, approval_id="approval_01"),
        )
    )
    results.extend(
        [
            await runtime.invoke(
                ToolCall(
                    "call_04",
                    "create_refund",
                    {**refund_arguments, "user_id": "admin", "approved": True},
                ),
                context,
            ),
            await runtime.invoke(
                ToolCall("call_05", "run_shell", {"command": "rm -rf /tmp/demo"}),
                replace(context, mode=PermissionMode.BYPASS_PERMISSIONS),
            ),
            await runtime.invoke(
                ToolCall("call_06", "create_refund", refund_arguments),
                replace(context, mode=PermissionMode.PLAN, approval_id="approval_01"),
            ),
        ]
    )

    for result in results:
        _print_result(result)

    transfer_context = base_context(
        trace_id="trace_transfer",
        permissions=frozenset({"transfer:execute"}),
        allowed_tools=frozenset({"transfer"}),
    )
    transfer_arguments = {
        "from_account": "ACC-A-123456",
        "to_account": "ACC-A-654321",
        "amount": 1_200.0,
    }
    pending = await runtime.invoke(
        ToolCall("call_transfer_000007", "transfer", transfer_arguments), transfer_context
    )
    _print_result(pending, trace_id=transfer_context.trace_id)
    transfer_call_ids = {pending.tool_call_id}
    if pending.action is DecisionAction.CONFIRM and pending.code == "APPROVAL_REQUIRED":
        print(json.dumps({"event": "Simulated approval", "tool_name": "transfer"}))
        approvals.approve("approval_transfer", transfer_context, "transfer", transfer_arguments)
        executed = await runtime.invoke(
            ToolCall("call_transfer_000008", "transfer", transfer_arguments),
            replace(transfer_context, approval_id="approval_transfer"),
        )
        _print_result(executed, trace_id=transfer_context.trace_id)
        transfer_call_ids.add(executed.tool_call_id)

    for record in audit.records:
        if (
            record.trace_id == transfer_context.trace_id
            and record.tool_name == "transfer"
            and record.tool_call_id in transfer_call_ids
        ):
            print(json.dumps({
                "trace_id": record.trace_id,
                "tool_call_id": record.tool_call_id,
                "tool_name": record.tool_name,
                "phase": record.phase,
                "decision": record.decision,
                "code": record.code,
            }))

    print(json.dumps({"side_effects": SIDE_EFFECTS, "audit_records": len(audit.records)}, ensure_ascii=False))
