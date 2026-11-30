# Plugin Management Specification

## Purpose

Workspace-scoped discovery, installation, upgrade, uninstallation, and operational metadata for plugins that contribute model, tool, datasource, trigger, endpoint, and agent capabilities.

## Requirements

### Requirement: Workspace-scoped plugin inventory
The system SHALL maintain plugin installations independently for each workspace and expose each installation's identity, version, category, source, and contributed provider identities.

#### Scenario: Same plugin in two workspaces
- **WHEN** the same plugin is installed in two workspaces
- **THEN** each workspace has its own installation record
- **AND** listing one workspace does not depend on the other workspace's installation state

#### Scenario: Category-filtered inventory
- **WHEN** a workspace member lists installed plugins with a category filter
- **THEN** only plugins in that category are returned
- **AND** each row includes the plugin-qualified provider identities the plugin contributes

### Requirement: Marketplace discovery
When the marketplace is enabled, the system SHALL let workspace members search marketplace plugins by text, category, and pagination and show whether each result is already installed in the current workspace.

#### Scenario: Marketplace result includes local state
- **WHEN** a marketplace result matches a plugin installed in the current workspace
- **THEN** the result is marked installed
- **AND** it includes the locally installed version when available

#### Scenario: Marketplace disabled
- **WHEN** marketplace support is disabled for the deployment
- **THEN** marketplace search and marketplace installation requests are rejected without starting an installation

### Requirement: Deployment installation policy
The system SHALL enforce the deployment-wide plugin installation scope before an install, upload, or upgrade side effect. Depending on policy, installation may be denied, limited to official plugins, limited to official and partner plugins, open to all plugins, or restricted to marketplace-originated packages.

#### Scenario: Official-only policy rejects community plugin
- **WHEN** the deployment allows only official plugins and a community plugin is uploaded or installed
- **THEN** the request is rejected
- **AND** the plugin is not installed

#### Scenario: Marketplace-only policy rejects a direct package
- **WHEN** the deployment restricts installation to marketplace packages and a direct package or GitHub install is requested
- **THEN** the request is rejected before package installation begins

### Requirement: Workspace plugin permissions
The system SHALL enforce the workspace permission model for plugin installation, deletion, debugging, and configuration operations. In the non-RBAC permission model, installation defaults to administrators and debugging defaults to all workspace members unless the workspace policy is changed.

#### Scenario: Non-admin blocked by install policy
- **WHEN** a workspace allows only administrators to install plugins and a non-admin member starts an install
- **THEN** the request is forbidden
- **AND** no installation task is started

#### Scenario: Workspace policy is updated
- **WHEN** an owner or administrator changes the workspace plugin install or debug policy
- **THEN** subsequent plugin operations use the new policy

### Requirement: Package sources and validation
The system SHALL support installing plugins from marketplace identifiers, uploaded packages, and GitHub release packages. It SHALL decode and validate each package manifest, enforce configured package size limits, verify signatures when required, and reject packages outside the installation policy.

#### Scenario: Oversized upload
- **WHEN** a user uploads a package larger than the configured package size limit
- **THEN** the upload is rejected
- **AND** no installable plugin identifier is produced

#### Scenario: Valid package upload
- **WHEN** a user uploads a valid package within the configured limit
- **THEN** the system returns the decoded plugin identity and manifest information needed for installation

### Requirement: Asynchronous installation tasks
The system SHALL perform plugin installation and upgrade work as trackable workspace-scoped tasks. A task SHALL expose aggregate status, per-plugin status, progress messages, and terminal success or failure state.

#### Scenario: Installation in progress
- **WHEN** an installation task is pending or running
- **THEN** querying the task reports its non-terminal status and per-plugin progress

#### Scenario: Installation completes
- **WHEN** all plugins in an installation task reach a terminal state
- **THEN** the task reports success only if the installation succeeded
- **AND** failed plugins include their failure message

#### Scenario: Task cleanup
- **WHEN** a member with installation permission deletes a task, one task item, or all task items
- **THEN** subsequent task listings no longer include the deleted records

### Requirement: Provider contributions
The system SHALL make providers declared by a successfully installed plugin available to that workspace under plugin-qualified provider identities. A newly installed model or tool provider SHALL be discoverable for subsequent credential setup and use.

#### Scenario: Model plugin becomes configurable
- **WHEN** a model plugin finishes installing successfully
- **THEN** its plugin-qualified model provider can be described in the workspace
- **AND** the member is directed to configure provider credentials before use

#### Scenario: Tool plugin becomes listable
- **WHEN** a tool plugin finishes installing successfully
- **THEN** its plugin-qualified tool provider and tools can be listed in that workspace

### Requirement: Plugin upgrades
The system SHALL upgrade an installed plugin from a supported source by replacing the original installation identifier with the new plugin identifier and tracking the upgrade through the installation-task lifecycle.

#### Scenario: Successful marketplace upgrade
- **WHEN** a newer marketplace package satisfies the installation policy and the upgrade completes
- **THEN** the workspace uses the new plugin version
- **AND** the task reports successful completion

#### Scenario: Upgrade policy rejection
- **WHEN** the target package does not satisfy the deployment installation policy
- **THEN** the upgrade is rejected
- **AND** the existing installation remains available

### Requirement: Uninstallation and credential cleanup
The system SHALL uninstall a workspace plugin by its installation identity. Unless credential preservation is explicitly requested, uninstalling a plugin SHALL remove saved model-provider credentials belonging to that plugin and clear active references to them.

#### Scenario: Default uninstall removes model credentials
- **WHEN** a plugin with saved model-provider credentials is uninstalled without credential preservation
- **THEN** the plugin is removed from the workspace
- **AND** those model-provider credentials are no longer available or active

#### Scenario: Replacement uninstall preserves credentials
- **WHEN** a plugin is uninstalled with credential preservation requested
- **THEN** the plugin is removed
- **AND** matching saved credentials are retained for a replacement plugin

#### Scenario: Unknown installation
- **WHEN** uninstall is requested for an installation that is not present in the workspace
- **THEN** the operation does not affect any other installation or credential

### Requirement: Plugin endpoint lifecycle
The system SHALL let authorized workspace members create, list, update, delete, enable, and disable endpoint instances exposed by installed endpoint plugins. Endpoint operations SHALL be scoped to the current workspace.

#### Scenario: Endpoint created and listed
- **WHEN** an authorized member creates an endpoint for an installed endpoint plugin
- **THEN** the endpoint appears in the workspace endpoint list with its settings and state

#### Scenario: Endpoint disabled
- **WHEN** an authorized member disables an endpoint
- **THEN** the endpoint state is persisted as disabled for that workspace

### Requirement: Plugin metadata and dynamic options
The system SHALL expose plugin manifests, readme content, assets, and provider dynamic-select options needed to configure installed plugins. Dynamic options that depend on credentials SHALL use either a visible saved credential or explicitly supplied credential values under the applicable credential-management permission.

#### Scenario: Dynamic options from a saved credential
- **WHEN** an authorized member requests dynamic options for a plugin action using a saved credential
- **THEN** the options returned are computed in the current workspace and provider context

#### Scenario: Dynamic options with unsaved values
- **WHEN** an authorized member supplies credential values directly for dynamic options
- **THEN** the system uses those values only to compute the options
- **AND** the values are not saved as a new credential by that operation
