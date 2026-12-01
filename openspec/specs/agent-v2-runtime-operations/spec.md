# Agent V2 Runtime Operations

## Purpose

Define the implemented operational boundaries for standalone run lifetime, binding resources, Agent Stub authorization, session state, KnowledgeFS and application tracing.

## Requirements

### Requirement: Share run observation without transferring execution

Within one backend deployment, callers SHALL be able to submit an idempotent retry, read status or events, or request cancellation through any of its server processes. On orderly shutdown, the backend SHALL stop admitting work and give active runs the configured grace period before interrupting remaining work. An interrupted server process does not cause an automatic retry or handoff; a retained run can still report `running`.

#### Scenario: A process dies before finalizing its run
- **WHEN** a caller reuses the same admission key on another process while the original run is retained
- **THEN** admission returns the original run and does not start a replacement execution

### Requirement: Expire retained observation data

The backend SHALL apply its configured run retention window to run records, event streams, pending cancellation intents and idempotency claims; the default is 7,200 seconds. An identical admission replay SHALL NOT refresh the retention window. Once the run record is absent, status and event requests SHALL return `404`.

#### Scenario: Observe a run after expiration
- **WHEN** the caller requests the stream of an expired run
- **THEN** the server returns `404`, not a successful empty run stream

### Requirement: Preserve the Binding across operations

A run submitted with a Binding reference SHALL use that Binding's Workspace. Finishing, failing, or cancelling a run SHALL NOT itself retire the Binding or Workspace. A subsequent operation can reuse the Binding while it remains available. If the bound resource is confirmed missing, the operation SHALL fail rather than substitute an empty Workspace.

#### Scenario: Reuse a Binding after a turn
- **GIVEN** a turn wrote a file into its bound Workspace and finished without retiring the Binding
- **WHEN** a later turn opens the same Binding
- **THEN** the file is still available in that Workspace

### Requirement: Report the Agent-owned execution deadline as a run failure

The configured run deadline SHALL bound execution, including acquiring required resources and performing model and tool work. If it expires, the backend SHALL report `agent_run_limit_exceeded` after execution cleanup, not caller cancellation. A provider or connection timeout alone does not imply the Agent-owned deadline expired.

#### Scenario: The Agent-owned deadline expires during tool execution
- **WHEN** the run exceeds the wall-clock deadline
- **THEN** the backend reports `run_failed` with `error_type: agent_run_limit_exceeded`, not `run_cancelled`

### Requirement: Authenticate Agent Stub calls with an execution credential

Agent Stub SHALL require its own execution credential in `Authorization: Bearer`. A valid credential authenticates the execution context and is usable only during its declared validity window, with an issued lifetime of at most 300 seconds. Missing, invalid or expired credentials SHALL receive `401` before any operation is forwarded. The standalone API token and Dify inner API key SHALL NOT authorize Stub requests.

#### Scenario: Expired Stub credential
- **WHEN** a Sandbox calls the Stub with an otherwise valid execution credential after its validity window ends
- **THEN** the Stub returns `401` without forwarding the operation

### Requirement: Derive Stub file and config scope from the authenticated context

Stub file and config calls SHALL derive tenant and applicable actor, conversation and config identity from the credential, not from file or config operation fields. File upload/download authorization is delegated to Dify. `GET /agent-stub/config/prompt` returns `{prompt}` for the authorized config; `PUT` takes and returns `{prompt}`, preserves the submitted text, and writes only to the caller's Personal Build Draft.

#### Scenario: Reject a prompt write against a snapshot
- **GIVEN** the execution credential identifies a published configuration snapshot
- **WHEN** the caller attempts to replace its saved prompt through the Stub
- **THEN** no snapshot or draft is changed

### Requirement: Restore state using the current composition

The snapshot envelope SHALL be `{schema_version: 2, layers}`, with state keyed by layer name. Restored state SHALL NOT replace current configuration, resume an in-flight run, or restore live resources. Supported v1 snapshots are converted to the current envelope. Unsupported versions or invalid retained state SHALL fail rather than silently reset the session.

#### Scenario: Continue after updating instructions
- **GIVEN** valid prior `history` state and new instructions in the current composition
- **WHEN** a new run restores the snapshot
- **THEN** it can use previous messages with the current instructions, without resuming prior execution

### Requirement: Check KnowledgeFS readiness before model invocation

A run using KnowledgeFS SHALL check that the sandbox CLI supports protocol v1 and can list the authorized spaces through the Stub before invoking the model. An incompatible CLI or unavailable Stub SHALL fail the run rather than switch to standard dataset retrieval.

#### Scenario: Reuse a sandbox with an outdated CLI
- **WHEN** the CLI cannot complete the required KnowledgeFS readiness checks
- **THEN** the run fails before sending a model request

### Requirement: Scope KnowledgeFS commands and receipts to an investigation

`POST /agent-stub/knowledge/commands` SHALL accept a v1 command with `command_id` (UUID), `command` and command-specific arguments. Results identify the command and report `status`, `data` and `citations` or an error. The run's active investigation and authorized spaces scope command admission and receipts. Expired or closed investigations cannot be reopened with an old receipt. Shell stdout alone cannot deliver trusted image evidence.

#### Scenario: Present a receipt from a previous turn
- **WHEN** a new investigation attempts to use a receipt from a closed one
- **THEN** it cannot retrieve or attach evidence using that receipt

### Requirement: Report KnowledgeFS attempts separately from the outcome

When configured to report and investigation attempts exist, the backend SHALL submit the investigation to `POST /inner/api/agent/knowledge/investigations` using `X-Inner-Api-Key` after publishing the terminal outcome. Retries reuse the investigation ID. A reporting failure does not change the run result.

#### Scenario: Reporting fails after terminal publication
- **WHEN** the investigation report cannot be delivered after a successful run
- **THEN** the published success remains authoritative

### Requirement: Export application traces independently of run success

When application tracing is enabled, the runtime SHALL send batches to `POST /inner/api/agent/tracing/batches` using `X-Inner-Api-Key`. A retry retains the same `batch_id` and payload. A successful acknowledgement must identify the same batch. Missing provider billing data is not fabricated; trace delivery failure does not fail the run or assert trace completion.

#### Scenario: Lose an acknowledgement for an application trace batch
- **WHEN** export retries an unacknowledged batch
- **THEN** it sends the same batch identity and payload without changing the Agent run outcome
