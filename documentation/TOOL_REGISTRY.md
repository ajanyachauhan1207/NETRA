# Module 6: Centralized Tool Registry Design

## Architecture (`core/tool_registry.py`)
Wraps existing tools (`core/tools.py`, `core/sec_tools.py`, `agents/*`) in a centralized `ToolRegistry` with:
- **Strict Pydantic Input Schemas**: Validates arguments before execution.
- **Permissions & Risk Tiers**: `read_only`, `workspace_write`, `sandboxed_exec`, `external_network`, `destructive`.
- **Approval & Authorization**: Integrates with `core/policies.py` (`SENSITIVE_TOOLS`) and `core/rbac.py`.
- **Execution Deadlines & Resource Limits**: Per-tool `timeout_s` and output byte cap (`max_output_chars`).
- **Isolated Sandbox Execution**: Routes untrusted Python/code execution through `core/tools.py` (`_clean_env()`, workspace confinement, optional `NETRA_DOCKER_SANDBOX`).
- **Structured Audit Logging**: Records every tool invocation (`tool`, `agent`, `status`, `latency_ms`, `error`) to `audit_log` / telemetry.
