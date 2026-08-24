"""Pydantic parameter/result schemas for Power BI Connector tools."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class NoParams(BaseModel):
    """Explicit empty params model -- V17 disallows untyped handlers."""
    pass


# ---- Connection management ----

class ConnectPowerBIParams(BaseModel):
    tenant_id: str = Field(..., description="Azure AD tenant ID (GUID).")
    client_id: str = Field(..., description="App Registration (service principal) client ID.")
    client_secret: str = Field(..., description="App Registration client secret value.")
    label: str = Field("", description="Optional friendly label, e.g. 'Production tenant'.")
    admin_mode: bool = Field(False, description="Whether this service principal has Tenant.Read.All (enables Admin API features).")


class DisconnectPowerBIParams(BaseModel):
    connection_id: str = Field(..., description="Connection id from list_connections.")


class ConnectionInfo(BaseModel):
    id: str
    label: str
    tenant_id: str
    client_id: str
    admin_mode: bool = False


class ListConnectionsResult(BaseModel):
    items: list[ConnectionInfo] = Field(default_factory=list)


# ---- Workspaces ----

class ListWorkspacesParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")


class WorkspaceItem(BaseModel):
    id: str
    name: str
    type: str = ""
    is_read_only: bool = False
    capacity_id: str = ""


class ListWorkspacesResult(BaseModel):
    items: list[WorkspaceItem] = Field(default_factory=list)


# ---- Reports / Dashboards / Datasets / Dataflows ----

class WorkspaceScopedParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    workspace_id: str = Field(..., description="Workspace (group) id from list_workspaces.")


class ReportItem(BaseModel):
    id: str
    name: str
    dataset_id: str = ""
    web_url: str = ""


class ListReportsResult(BaseModel):
    items: list[ReportItem] = Field(default_factory=list)


class DashboardItem(BaseModel):
    id: str
    display_name: str
    is_read_only: bool = False


class ListDashboardsResult(BaseModel):
    items: list[DashboardItem] = Field(default_factory=list)


class DatasetItem(BaseModel):
    id: str
    name: str
    configured_by: str = ""
    is_refreshable: bool = False


class ListDatasetsResult(BaseModel):
    items: list[DatasetItem] = Field(default_factory=list)


class DataflowItem(BaseModel):
    object_id: str
    name: str


class ListDataflowsResult(BaseModel):
    items: list[DataflowItem] = Field(default_factory=list)


# ---- Dataset refresh ----

class DatasetScopedParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    workspace_id: str = Field(..., description="Workspace (group) id.")
    dataset_id: str = Field(..., description="Dataset id from list_datasets.")


class TriggerRefreshParams(DatasetScopedParams):
    notify_option: str = Field("MailOnFailure", description="NoNotification, MailOnCompletion, or MailOnFailure.")


class RefreshHistoryItem(BaseModel):
    request_id: str = ""
    start_time: str = ""
    end_time: str = ""
    status: str = ""
    refresh_type: str = ""


class ListRefreshHistoryResult(BaseModel):
    items: list[RefreshHistoryItem] = Field(default_factory=list)


class RefreshScheduleResult(BaseModel):
    enabled: bool = False
    days: list[str] = Field(default_factory=list)
    times: list[str] = Field(default_factory=list)
    local_timezone_id: str = ""


class UpdateRefreshScheduleParams(DatasetScopedParams):
    enabled: bool = Field(..., description="Whether scheduled refresh is enabled.")
    days: list[str] = Field(default_factory=list, description="Days of week, e.g. ['Monday','Wednesday'].")
    times: list[str] = Field(default_factory=list, description="Times of day, e.g. ['06:00','18:00'].")
    local_timezone_id: str = Field("UTC", description="Windows timezone id, e.g. 'UTC' or 'Pacific Standard Time'.")


# ---- Reports / embed ----

class ReportScopedParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    workspace_id: str = Field(..., description="Workspace (group) id.")
    report_id: str = Field(..., description="Report id from list_reports.")


class GenerateEmbedTokenParams(ReportScopedParams):
    access_level: str = Field("View", description="View, Edit, or Create.")


class EmbedTokenResult(BaseModel):
    token: str = ""
    token_id: str = ""
    expiration: str = ""


class DeleteReportParams(ReportScopedParams):
    confirm: bool = Field(False, description="Must be true to actually delete -- destructive.")


# ---- Dashboards ----

class DashboardScopedParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    workspace_id: str = Field(..., description="Workspace (group) id.")
    dashboard_id: str = Field(..., description="Dashboard id from list_dashboards.")


class TileItem(BaseModel):
    id: str
    title: str = ""
    embed_url: str = ""


class ListTilesResult(BaseModel):
    items: list[TileItem] = Field(default_factory=list)


# ---- Dataflows ----

class DataflowScopedParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    workspace_id: str = Field(..., description="Workspace (group) id.")
    dataflow_id: str = Field(..., description="Dataflow object id from list_dataflows.")


# ---- Workspace users ----

class WorkspaceUserItem(BaseModel):
    identifier: str
    display_name: str = ""
    principal_type: str = ""
    group_user_access_right: str = ""


class ListWorkspaceUsersResult(BaseModel):
    items: list[WorkspaceUserItem] = Field(default_factory=list)


class AddWorkspaceUserParams(WorkspaceScopedParams):
    identifier: str = Field(..., description="Email (for User) or object id (for Group/App/ServicePrincipal).")
    access_right: str = Field("Viewer", description="Admin, Member, Contributor, or Viewer.")
    principal_type: str = Field("User", description="User, Group, App, or None.")


class RemoveWorkspaceUserParams(WorkspaceScopedParams):
    identifier: str = Field(..., description="Email or object id of the user/principal to remove.")


# ---- Gateways ----

class GatewayItem(BaseModel):
    id: str
    name: str
    type: str = ""


class ListGatewaysResult(BaseModel):
    items: list[GatewayItem] = Field(default_factory=list)


# ---- Admin API ----

class AdminListParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    top: int = Field(100, description="Max rows to return.")


class AdminActivityEventsParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")
    start_datetime: str = Field(..., description="ISO 8601 start, e.g. '2026-08-24T00:00:00Z'.")
    end_datetime: str = Field(..., description="ISO 8601 end, e.g. '2026-08-24T23:59:59Z'.")


class ActivityEventItem(BaseModel):
    activity: str = ""
    user_id: str = ""
    creation_time: str = ""
    item_name: str = ""


class AdminActivityEventsResult(BaseModel):
    items: list[ActivityEventItem] = Field(default_factory=list)


# ---- Health audit ----

class AuditHealthParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the first connected service principal.")


class HealthAudit(BaseModel):
    workspace_count: int = 0
    dataset_count: int = 0
    failed_refreshes_24h: int = 0
    workspaces_checked: int = 0
    notes: list[str] = Field(default_factory=list)
