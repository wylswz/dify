# Provider Credentials Specification

## Purpose

Workspace-scoped credential forms, validation, secure storage, visibility, selection, OAuth authorization, and runtime refresh for model, tool, datasource, and trigger providers supplied by built-ins or plugins.

## Requirements

### Requirement: Credential schema discovery
The system SHALL expose the credential types and form schema supported by each provider without exposing saved secret values. API-key, OAuth, and unauthorized modes SHALL be represented distinctly so callers can choose the correct setup flow.

#### Scenario: Provider setup form
- **WHEN** a member describes an unconfigured provider
- **THEN** the response includes the credential fields required by that provider
- **AND** the response identifies the supported credential types

#### Scenario: API key unsupported
- **WHEN** a provider does not support API-key credentials and an API-key credential create or update is attempted
- **THEN** the request is rejected because that credential type is unsupported
- **AND** no credential is saved or changed

### Requirement: Validation before persistence
For credential types that support pre-save validation, the system SHALL validate credentials with the target provider before creating or replacing a persisted credential. Provider-rejected credentials MUST NOT be saved.

#### Scenario: Invalid API key
- **WHEN** a provider rejects a newly submitted API-key credential
- **THEN** the save fails with a credential-validation error
- **AND** the credential does not appear in the provider's saved credential list

#### Scenario: Valid credential saved
- **WHEN** a provider accepts a submitted credential
- **THEN** the credential is persisted in the current workspace and returned by identity and name

### Requirement: Secret protection
The system SHALL encrypt credential secrets at rest using workspace-scoped encryption, mask or obfuscate secrets in management responses, and avoid returning plaintext secrets through credential discovery or list operations.

#### Scenario: Saved credential is listed
- **WHEN** saved credentials are listed or described
- **THEN** secret fields are masked or omitted
- **AND** non-secret metadata such as credential id, name, type, and default state remains visible

#### Scenario: Hidden value update
- **WHEN** an update submits the documented hidden-value sentinel for an existing secret field
- **THEN** the previously stored secret value is used for validation and storage
- **AND** the secret is not replaced by the sentinel text

### Requirement: Workspace and provider scoping
The system SHALL scope every credential to exactly one workspace and provider context. Credential lookup, update, deletion, activation, and runtime resolution MUST NOT use a credential from another workspace or an unmatched provider.

#### Scenario: Cross-workspace credential id
- **WHEN** a request in one workspace uses a credential id that belongs to another workspace
- **THEN** the credential is treated as unavailable
- **AND** no cross-workspace credential data is returned or modified

#### Scenario: Provider mismatch
- **WHEN** a request uses a credential id belonging to a different provider
- **THEN** the credential is treated as unavailable for the requested provider

### Requirement: Credential management authorization
The system SHALL require the applicable credential create, manage, or use permission for credential creation, modification, deletion, activation, OAuth setup, and dynamic-option evaluation. Read operations SHALL expose only credentials visible to the acting member.

#### Scenario: Member lacks create permission
- **WHEN** a member without credential-create permission submits a new credential
- **THEN** the request is forbidden
- **AND** no credential is persisted

#### Scenario: Visible credential list
- **WHEN** a member lists credentials for a provider
- **THEN** the list is filtered by the acting member's credential visibility
- **AND** administrator status alone does not reveal another member's personal credential

### Requirement: Model provider credential lifecycle
The system SHALL support multiple named credentials for a model provider. The first usable credential SHALL become active when the provider has no active credential; later credentials SHALL remain inactive until selected. Update, delete, and activation SHALL apply only to the targeted credential.

#### Scenario: First provider credential
- **WHEN** the first valid credential is saved for an unconfigured model provider
- **THEN** it becomes the provider's active credential
- **AND** the provider is marked configured

#### Scenario: Activate another credential
- **WHEN** a member with use permission activates another saved provider credential
- **THEN** that credential becomes the active provider credential
- **AND** the previously active credential remains saved but inactive

#### Scenario: Delete active credential
- **WHEN** the active provider credential is deleted and other credentials remain
- **THEN** the provider has no active credential until another is activated
- **AND** load-balancing entries that referenced the deleted credential are removed

#### Scenario: Delete final credential
- **WHEN** the final credential for a custom-configured provider is deleted
- **THEN** the provider is no longer custom-configured with that credential
- **AND** provider preference falls back according to the workspace's available provider configuration

### Requirement: Custom model credential lifecycle
The system SHALL support credentials scoped to one custom model and model type. Creating the first credential for a custom model SHALL create or configure that model and make the credential active; deleting the final credential SHALL remove the custom model configuration.

#### Scenario: First custom model credential
- **WHEN** a valid credential is saved for a custom model that is not yet configured
- **THEN** the custom model becomes available
- **AND** the new credential is its active credential

#### Scenario: Delete one of several credentials
- **WHEN** the active custom-model credential is deleted while another credential remains
- **THEN** the custom model remains configured
- **AND** no remaining credential becomes active automatically

#### Scenario: Delete final custom model credential
- **WHEN** the final credential of a custom model is deleted
- **THEN** the custom model configuration is removed
- **AND** the model is no longer available as a configured custom model

### Requirement: Tool credential lifecycle and default selection
The system SHALL support multiple named credentials for a tool provider, enforce the provider's credential limit, validate editable API-key credentials, and select the explicitly default credential when one exists. Without an explicit default, runtime selection SHALL use the oldest available credential for the provider.

#### Scenario: Explicit default credential
- **WHEN** a member marks one tool credential as the default
- **THEN** any previous default for the same workspace and provider is cleared
- **AND** subsequent default resolution selects the new default

#### Scenario: No explicit default
- **WHEN** a provider has several credentials and none is marked default
- **THEN** default resolution selects the oldest credential in that workspace and provider

#### Scenario: Credential limit reached
- **WHEN** creating another tool credential would exceed the provider credential limit
- **THEN** creation is rejected
- **AND** existing credentials are unchanged

### Requirement: Credential visibility
For credential types that carry visibility, the system SHALL enforce owner, team, and permitted-member visibility consistently in lists, metadata resolution, and runtime selection. Personal credentials SHALL be visible to their owner; team credentials to the workspace; partially shared legacy credentials only to permitted members; administrators SHALL not bypass these rules.

#### Scenario: Personal credential hidden from teammate
- **WHEN** a teammate lists credentials without being granted access to an owner's personal credential
- **THEN** that credential is absent from the teammate's normal list

#### Scenario: Borrowed credential reference
- **WHEN** an existing workflow or agent explicitly references a credential hidden from the current member
- **THEN** the member may see it as a borrowed reference where the product supports that display
- **AND** it is marked as belonging to another member rather than editable ownership

### Requirement: OAuth authorization flow
The system SHALL bind plugin OAuth authorization to a one-time, expiring context containing the acting user, workspace, provider, plugin, and requested visibility. Callbacks MUST validate that context before exchanging or saving OAuth credentials.

#### Scenario: OAuth callback success
- **WHEN** an OAuth callback presents a valid unused context for the same provider and plugin
- **THEN** the returned OAuth credential is saved in that workspace with the requested supported visibility
- **AND** the user is redirected to the OAuth completion page

#### Scenario: Replayed or expired context
- **WHEN** an OAuth callback presents an expired, missing, or already-used context
- **THEN** the callback is rejected
- **AND** no OAuth credential is saved

#### Scenario: Unsupported visibility fallback
- **WHEN** an OAuth authorization requests an unsupported visibility value
- **THEN** the saved OAuth credential uses personal visibility by default

### Requirement: Datasource credential behavior
The system SHALL validate API-key datasource credentials before saving, encrypt secret fields, mask them in lists, filter lists by visibility, and validate replacements. Stored documents that reference a datasource credential SHALL continue resolving that stored credential chain rather than silently switching to a newer workspace default.

#### Scenario: Datasource credential list
- **WHEN** a member lists datasource credentials for a provider
- **THEN** only credentials visible to that member are returned
- **AND** secret values are obfuscated

#### Scenario: Existing document uses stored credential
- **WHEN** an existing document carries a datasource credential reference and the workspace default later changes
- **THEN** document access continues to resolve the stored credential chain
- **AND** the new workspace default is not substituted implicitly

### Requirement: Trigger subscription credentials
The system SHALL encrypt trigger subscription credentials and secret properties before persistence, validate credentials during verification or build when the credential type supports validation, serialize subscription mutation with the remote provider operation, and refresh expiring subscription credentials or subscriptions before use or expiry.

#### Scenario: Trigger subscription created
- **WHEN** a trigger subscription is created with valid credentials
- **THEN** secret credential and property fields are stored encrypted
- **AND** the subscription is scoped to the current workspace and provider

#### Scenario: Trigger subscription update conflict
- **WHEN** a subscription changes while an update or refresh is being prepared
- **THEN** the conflicting operation fails or retries according to its coordination policy
- **AND** it does not overwrite the newer subscription state blindly

### Requirement: Runtime credential resolution and refresh
The system SHALL resolve runtime credentials by explicit credential identity or by the provider's default selection rules, enforce credential policy before use, and serialize refresh of expiring OAuth credentials across workers. A refresh SHALL reload the credential, verify ownership of the refresh lease, and commit only if the persisted credential is unchanged.

#### Scenario: Explicit credential selected
- **WHEN** a runtime invocation names a valid credential id for the workspace and provider
- **THEN** that exact credential is used
- **AND** the provider default is not substituted

#### Scenario: Expiring credential refreshed once
- **WHEN** an expiring OAuth credential is used concurrently by multiple workers
- **THEN** refresh is serialized
- **AND** the persisted credential is updated at most once for the same snapshot

#### Scenario: Refresh conflict
- **WHEN** the credential changes while refresh is in progress
- **THEN** the refreshed result is not blindly written over the newer credential
- **AND** the caller either receives the latest valid credential or a retryable refresh error
