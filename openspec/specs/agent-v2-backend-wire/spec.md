# Agent V2 Backend Wire

## Purpose

Define the implemented boundaries between Agent V2 clients, the standalone runtime and the model gateway. The published Agent App Service API is a separate surface from the standalone run API.

## Requirements

### Requirement: Validate the requested composition before execution

The backend SHALL reject malformed submission envelopes before admission. If an admitted request specifies an unsupported component, omits the model, or contains incompatible configuration or unresolved dependencies, the backend SHALL fail the run before acquiring resources or invoking the model.

#### Scenario: Reject an unsupported component after admission
- **GIVEN** a structurally valid request that selects an unsupported component
- **WHEN** the backend admits the request and validates its composition
- **THEN** it publishes `run_failed` without acquiring resources or invoking the model

### Requirement: Preserve the current user turn across the runtime boundary

The backend SHALL present the current user input as user content, distinct from Agent instructions and prior conversation history. When the current turn includes an image designated for direct model input and the selected model accepts it, the backend SHALL present the image as image content in the same user turn as the accompanying text.

#### Scenario: Send a question about an attached image
- **GIVEN** a vision-capable model and an Agent App turn containing a question and an image for direct model input
- **WHEN** the backend sends the model request
- **THEN** the model receives the question and the image in the same user turn
- **AND** the question is not promoted to an Agent instruction or replaced by a file locator

### Requirement: Preserve files made available for download

A file designated for download SHALL remain discoverable from the current user turn without being sent as direct model media. The backend SHALL retain the user's accompanying text and give the Agent enough information to request the file through the authorized download interface.

#### Scenario: Send a file for download rather than direct model input
- **GIVEN** a turn has a question and a document designated for download
- **WHEN** the backend sends the model request
- **THEN** the Agent receives the question and can identify the document for download
- **AND** the backend does not send the document as direct model media

### Requirement: Keep system content out of tool exchanges

When sending a completed assistant tool-call batch to a model that expects separate tool results, the backend SHALL keep the results contiguous with the batch and correlated to their originating calls. System instructions SHALL NOT split the batch from its results.

#### Scenario: Instructions and a completed parallel tool batch
- **GIVEN** a completed assistant batch for calls `a` and `b` followed by their results, with system content also present in history
- **WHEN** the runtime submits the next model request
- **THEN** the assistant batch is immediately followed by the tool results for `a` and `b`
- **AND** no system instruction appears between the batch and those results

### Requirement: Address runs over HTTP

The backend SHALL return `202` with `{run_id,status}` for `POST /runs`. `GET /runs/{run_id}` returns `{run_id,status,created_at,updated_at,error?,error_type?}`. Status is `running`, `succeeded`, `failed` or `cancelled`. When the standalone API token is configured, these routes require it as a Bearer credential. An unknown run returns `404`.

#### Scenario: Read an admitted run
- **GIVEN** the caller received a `run_id` from admission
- **WHEN** it reads that run before retention expires
- **THEN** it can observe the run's current status without starting another run

### Requirement: Replay an identical retained submission

A nonblank `idempotency_key` SHALL be used verbatim. Within a shared run-store namespace, the backend SHALL compare the validated request, including defaults and normalized snapshots, excluding the key. Object key order is immaterial; array order is preserved. Reusing a retained key with an equal request returns the original run and its current status; a different request returns `409`. An absent or null key does not deduplicate.

#### Scenario: Compare retries across server processes
- **GIVEN** one process admitted a keyed request
- **WHEN** a second process sharing the run-store namespace receives it with only object keys reordered
- **THEN** it returns the original run without starting another execution

### Requirement: Resume the event log with an exclusive cursor

`GET /runs/{run_id}/events` SHALL return `{run_id,events,next_cursor}` and accept `after` (default `0-0`) and `limit` (1–500, default 100). An empty poll preserves its cursor. `GET /runs/{run_id}/events/sse` SHALL serve `text/event-stream`; `after` takes precedence over `Last-Event-ID`, with `0-0` as the default. Each event frame has `id:` equal to the cursor, `event:` equal to its type, and `data:` containing the event JSON. `: keepalive` comments do not advance the cursor.

#### Scenario: Reconnect to a retained run
- **GIVEN** the client consumed an event at cursor `A`
- **WHEN** it opens SSE with `after=A`
- **THEN** it receives only later events and the stream closes after the terminal event
- **AND** reconnecting from the terminal cursor does not repeat that event

### Requirement: Distinguish progress, terminal events and cancellation intent

Run events SHALL carry `id`, `run_id`, `created_at`, `type` and `data`. Each run SHALL expose at most one of `run_succeeded`, `run_failed` and `run_cancelled`, consistent with its terminal status. Success carries `output` and `session_snapshot`; failure or cancellation includes a snapshot when one is available.

#### Scenario: Cancellation is accepted before cleanup completes
- **WHEN** `POST /runs/{run_id}/cancel` accepts a cancellation intent
- **THEN** its response has `status: cancelled`, even if the status endpoint still reports `running`
- **AND** `run_cancelled` is published after runner cleanup, not at acknowledgement
- **AND** a cancellation that loses to already committed success or failure returns `409`

### Requirement: Use the Dify inner model gateway

The standalone runtime SHALL send `POST /inner/api/agent/llm/invoke` using `X-Inner-Api-Key`. The JSON body has `caller` and `target`; `target` carries `provider`, `model`, `prompt_messages`, `model_parameters`, `tools`, `stop` and `stream`. The response stream yields gateway envelopes with `code`, `message` and `data`; `code: 0` requires an LLM result chunk in `data`, not an empty successful item.

#### Scenario: Feed a model continuation back to the runtime
- **WHEN** a gateway response returns a successful envelope containing a model delta
- **THEN** the runtime consumes the delta from `data`, not from the envelope's `message`

### Requirement: Expose published Agent App turns through Service API v1

A Service-API-enabled published Agent App SHALL accept `POST /v1/chat-messages` with an app Bearer key and JSON `user`, `inputs` (an object), `query` (a string), optional `files` and optional `conversation_id`. `response_mode: streaming` or an omitted mode selects SSE; `blocking` returns `400` before generation. A supplied conversation is resolved in the authenticated app and end-user scope.

#### Scenario: Do not expose another end user's conversation
- **GIVEN** a conversation belongs to another end user of the same app
- **WHEN** the caller supplies that conversation ID with its own `user`
- **THEN** the API rejects the request without retrieving that conversation's history for generation
