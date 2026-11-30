---
id: REQ-CRED-004
capability: plugin-credentials
tier: A
status: proposed
domain_entities:
  - Workspace
  - PluginProvider
  - CredentialRecord
  - RefreshLease
  - OAuthRefreshToken
external_contracts:
  - plugin-daemon OAuth credential exchange
invariants:
  - INV-CRED-01
  - INV-CRED-02
  - INV-CRED-03
  - INV-CRED-04
failure_modes:
  - condition: Distributed refresh lease cannot be acquired or is lost before persistence commits
    contract: Abort resolution with a retryable refresh-unavailable error; perform zero store writes and never return expired secrets
  - condition: Conditional store update detects the credential changed or was deleted while refreshing
    contract: Reload latest store state; return it if now valid, fail with not-found if deleted, or fail with retryable refresh-conflict error if still expired
  - condition: Store persistence raises an underlying storage error while committing refreshed ciphertext
    contract: Emit an operational error that redacts all credential values and parameters, and fail with a retryable refresh-unavailable error
rejected_alternatives:
  - option: Hold a database row lock across the external OAuth token refresh request
    why_rejected: Exhausts database connection pools when external OAuth providers are slow or unresponsive and violates INV-CRED-01
  - option: Unconditionally overwrite the credential record after an external refresh succeeds
    why_rejected: A delayed worker whose lease expired could overwrite a newer user reauthorization or another worker's refresh
non_goals:
  - Proactive background token rotation prior to an on-demand credential resolution
  - Defining persistence table layout, cipher algorithm, or transport framework
acceptance:
  quint: specs/models/credential_refresh.qnt#no_stale_overwrite
  vectors: specs/vectors/plugin-credentials.json
---

# REQ-CRED-004: Serialized OAuth Plugin Credential Resolution

## Behavioral Rules (EARS)

- **REQ-CRED-004.1**: While a credential has a finite expiry (`expires_at != -1`) within the refresh skew window (`expires_at - 60 < now`), when a caller resolves that credential for a workspace, the system shall acquire a workspace- and credential-scoped `RefreshLease` before decrypting or refreshing.
- **REQ-CRED-004.2**: When the `RefreshLease` is acquired, the system shall reload the `CredentialRecord` from the store and re-evaluate access policy and expiry before invoking the external OAuth refresh.
- **REQ-CRED-004.3**: If the `RefreshLease` is no longer owned immediately before the external OAuth refresh or immediately before conditional persistence, the system shall abort without persisting or returning credentials.
- **REQ-CRED-004.4**: When conditional persistence rejects a write due to a concurrent change, the system shall reload the latest `CredentialRecord` and return it if valid, or fail closed if deleted or still expired.
- **REQ-CRED-004.5**: While a credential never expires (`expires_at == -1`) or remains outside the refresh skew window (`expires_at - 60 >= now`), the system shall decrypt and return it without acquiring a `RefreshLease`.
