# Offline transfer demonstration plan

The offline demo shows orders, refunds, and simulated shell calls, then reports an audit count. Existing tests verify transfer approval, masking, and audit order. The remaining gap is visibility. A reviewer should be able to follow a single transfer from confirmation through execution and match each result to its audit events in one offline run.

Keep the English messages, permission rules, approval semantics, and transfer handler unchanged. Existing edge tests already check that missing and cross-tenant destinations return `ACCOUNT_NOT_FOUND` and leave every balance unchanged.

## Phase 1 — Show confirmation and simulated approval

Extend `run_offline_demo()` in `tool_governance/demo.py` after the six existing scenarios. Use a dedicated transfer context with `transfer:execute` and `transfer` in the allowed tools. Keep the default context unchanged.

1. Invoke a transfer of 1,200 between two funded accounts in `tenant_a` through `ToolRuntime.invoke()`. Print the pending result with action `confirm` and code `APPROVAL_REQUIRED`.
2. Only after that response, print a JSON event explicitly labeled “Simulated approval”. Register one in-memory approval for the same user, tenant, tool, and exact arguments.
3. Invoke again with that approval. Print the runtime's redacted result with `OK`, transaction ID, amount, status `accepted`, and masked accounts `ACC-A-****3456` and `ACC-A-****4321`.

**Acceptance** — The pending call leaves balances unchanged. The approved call debits and credits 1,200 exactly once. No external service or interactive input is needed.

## Phase 2 — Connect the results to audit records

Use one dedicated `trace_id` for the transfer and a distinct `tool_call_id` for each invocation, following the refund demo convention. Include both IDs in each printed result. Select actual records from the audit sink by the matching ID pair and tool name. Print them in recorded order, retaining the final aggregate summary.

| Invocation | Phase | Decision | Code |
| --- | --- | --- | --- |
| Pending | decision | confirm | APPROVAL_REQUIRED |
| Approved | decision | allow | APPROVED |
| Approved | execution | executed | OK |

**Acceptance** — Each result can be matched to its own rows. The pending call has no execution event. The approved decision and execution share both IDs. Print only the IDs, tool name, phase, decision, and code for audit rows. Keep raw account numbers, argument values from the request, and approval credentials out of the output.

## Phase 3 — Verify the output and update the README

Add a focused test in `tests/test_offline_demo.py` that captures and parses the JSON lines. Check the result and simulation sequence, masked values, absence of full account numbers, and the three audit rows above. Match records by ID without depending on generated IDs or timing. Check the final balance changes and preserve the existing scenarios and summary.

Run the following from the repository root with the virtual environment active.

```bash
python tool_governance_demo.py
python -m pytest test_tool_governance.py -v -k transfer
python -m pytest -v
```

**Acceptance** — Inspect the visible output, confirm all five existing transfer tests and the full suite pass, then update the README demo description, sample totals, and coverage counts from the verified run. Explain how to follow the shared trace across the two calls and identify the simulated approval.
