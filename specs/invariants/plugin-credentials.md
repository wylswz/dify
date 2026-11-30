# Invariants: Plugin Credentials

- **INV-CRED-01 (Transaction isolation across external I/O)**: No persistence transaction or row lock may span an external OAuth token refresh request.
  - *Enforced by*: `specs/capabilities/plugin-credentials.md#REQ-CRED-004` (snapshot load before refresh, conditional write after refresh).
- **INV-CRED-02 (Fail-closed on lease loss)**: Failure to acquire or renew the distributed refresh lease, or failure of the external refresh request, must never fall back to an unlocked refresh or return an expired credential.
  - *Enforced by*: `specs/models/credential_refresh.qnt#no_expired_return` and `specs/vectors/plugin-credentials.json`.
- **INV-CRED-03 (Monotonic conditional persistence)**: Committing a refreshed credential must be conditional on the stored revision/ciphertext matching the snapshot loaded under the active lease; a concurrent update or reauthorization must never be overwritten.
  - *Enforced by*: `specs/models/credential_refresh.qnt#no_stale_overwrite` and `specs/vectors/plugin-credentials.json`.
- **INV-CRED-04 (Secret confidentiality & scope isolation)**: Decrypted credential secrets must never appear in error messages, logs, or cross-workspace responses, and resolution must stay scoped to the caller's workspace and credential permissions.
  - *Enforced by*: `specs/vectors/plugin-credentials.json#persistence_error_hides_secret`.
