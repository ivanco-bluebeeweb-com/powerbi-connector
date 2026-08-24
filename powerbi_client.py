"""Thin async HTTP client for the Power BI REST API.

Two token types: a per-tenant/client_secret Azure AD OAuth2 client-
credentials token (grant_type=client_credentials, resource/scope
https://analysis.windows.net/powerbi/api/.default), then plain REST calls
against https://api.powerbi.com/v1.0/myorg/*.
"""
from __future__ import annotations

import time
from typing import Any

import httpx

AAD_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
API_BASE = "https://api.powerbi.com/v1.0/myorg"
SCOPE = "https://analysis.windows.net/powerbi/api/.default"

_token_cache: dict[str, tuple[str, float]] = {}


class ClientFail(Exception):
    def __init__(self, message: str, status: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.status = status
        self.retryable = retryable


async def get_access_token(tenant_id: str, client_id: str, client_secret: str) -> str:
    """Fetch (or reuse a cached) Azure AD access token for the service principal."""
    cache_key = f"{tenant_id}:{client_id}"
    cached = _token_cache.get(cache_key)
    if cached and cached[1] > time.time() + 30:
        return cached[0]

    url = AAD_TOKEN_URL.format(tenant=tenant_id)
    data = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": SCOPE,
    }
    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.post(url, data=data)
    if resp.status_code != 200:
        detail = _safe_json(resp).get("error_description", resp.text[:300])
        raise ClientFail(f"Azure AD login failed: {detail}", status=resp.status_code)
    body = resp.json()
    token = body["access_token"]
    expires_in = float(body.get("expires_in", 3600))
    _token_cache[cache_key] = (token, time.time() + expires_in)
    return token


def _safe_json(resp: httpx.Response) -> dict:
    try:
        return resp.json()
    except Exception:
        return {}


async def _request(
    token: str, method: str, path: str, *, params: dict | None = None,
    json_body: dict | None = None,
) -> Any:
    url = f"{API_BASE}{path}"
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.request(method, url, headers=headers, params=params, json=json_body)
    if resp.status_code == 429:
        retry_after = resp.headers.get("Retry-After", "?")
        raise ClientFail(f"Power BI rate limit hit, retry after {retry_after}s", status=429, retryable=True)
    if resp.status_code == 403:
        raise ClientFail(
            "Access denied -- the service principal is likely not a member "
            "of this workspace, or lacks the required Azure AD API permission.",
            status=403,
        )
    if resp.status_code == 404:
        raise ClientFail("Not found.", status=404)
    if resp.status_code >= 400:
        raise ClientFail(_safe_json(resp).get("error", {}).get("message", resp.text[:300]), status=resp.status_code)
    if resp.status_code == 204 or not resp.content:
        return {}
    return resp.json()


# ---- Workspaces ----

async def list_workspaces(token: str) -> list[dict]:
    data = await _request(token, "GET", "/groups", params={"$top": 200})
    return data.get("value", [])


async def get_workspace(token: str, workspace_id: str) -> dict:
    data = await _request(token, "GET", "/groups", params={"$filter": f"id eq '{workspace_id}'"})
    values = data.get("value", [])
    if not values:
        raise ClientFail("Workspace not found.", status=404)
    return values[0]


# ---- Reports ----

async def list_reports(token: str, workspace_id: str) -> list[dict]:
    data = await _request(token, "GET", f"/groups/{workspace_id}/reports")
    return data.get("value", [])


async def get_report(token: str, workspace_id: str, report_id: str) -> dict:
    return await _request(token, "GET", f"/groups/{workspace_id}/reports/{report_id}")


async def delete_report(token: str, workspace_id: str, report_id: str) -> None:
    await _request(token, "DELETE", f"/groups/{workspace_id}/reports/{report_id}")


async def generate_embed_token(token: str, workspace_id: str, report_id: str, access_level: str = "View") -> dict:
    return await _request(
        token, "POST", f"/groups/{workspace_id}/reports/{report_id}/GenerateToken",
        json_body={"accessLevel": access_level},
    )


# ---- Dashboards ----

async def list_dashboards(token: str, workspace_id: str) -> list[dict]:
    data = await _request(token, "GET", f"/groups/{workspace_id}/dashboards")
    return data.get("value", [])


async def list_dashboard_tiles(token: str, workspace_id: str, dashboard_id: str) -> list[dict]:
    data = await _request(token, "GET", f"/groups/{workspace_id}/dashboards/{dashboard_id}/tiles")
    return data.get("value", [])


# ---- Datasets ----

async def list_datasets(token: str, workspace_id: str) -> list[dict]:
    data = await _request(token, "GET", f"/groups/{workspace_id}/datasets")
    return data.get("value", [])


async def get_dataset(token: str, workspace_id: str, dataset_id: str) -> dict:
    return await _request(token, "GET", f"/groups/{workspace_id}/datasets/{dataset_id}")


async def delete_dataset(token: str, workspace_id: str, dataset_id: str) -> None:
    await _request(token, "DELETE", f"/groups/{workspace_id}/datasets/{dataset_id}")


async def trigger_dataset_refresh(token: str, workspace_id: str, dataset_id: str, notify_option: str = "NoNotification") -> None:
    await _request(
        token, "POST", f"/groups/{workspace_id}/datasets/{dataset_id}/refreshes",
        json_body={"notifyOption": notify_option},
    )


async def list_dataset_refreshes(token: str, workspace_id: str, dataset_id: str, top: int = 20) -> list[dict]:
    data = await _request(
        token, "GET", f"/groups/{workspace_id}/datasets/{dataset_id}/refreshes",
        params={"$top": top},
    )
    return data.get("value", [])


async def get_refresh_schedule(token: str, workspace_id: str, dataset_id: str) -> dict:
    return await _request(token, "GET", f"/groups/{workspace_id}/datasets/{dataset_id}/refreshSchedule")


async def update_refresh_schedule(token: str, workspace_id: str, dataset_id: str, schedule: dict) -> None:
    await _request(
        token, "PATCH", f"/groups/{workspace_id}/datasets/{dataset_id}/refreshSchedule",
        json_body={"value": schedule},
    )


# ---- Dataflows ----

async def list_dataflows(token: str, workspace_id: str) -> list[dict]:
    data = await _request(token, "GET", f"/groups/{workspace_id}/dataflows")
    return data.get("value", [])


async def trigger_dataflow_refresh(token: str, workspace_id: str, dataflow_id: str) -> None:
    await _request(
        token, "POST", f"/groups/{workspace_id}/dataflows/{dataflow_id}/refreshes",
        json_body={"notifyOption": "NoNotification"},
    )


# ---- Workspace users ----

async def list_workspace_users(token: str, workspace_id: str) -> list[dict]:
    data = await _request(token, "GET", f"/groups/{workspace_id}/users")
    return data.get("value", [])


async def add_workspace_user(token: str, workspace_id: str, identifier: str, access_right: str, principal_type: str = "User") -> None:
    await _request(
        token, "POST", f"/groups/{workspace_id}/users",
        json_body={"identifier": identifier, "groupUserAccessRight": access_right, "principalType": principal_type},
    )


async def remove_workspace_user(token: str, workspace_id: str, identifier: str) -> None:
    await _request(token, "DELETE", f"/groups/{workspace_id}/users/{identifier}")


# ---- Gateways ----

async def list_gateways(token: str) -> list[dict]:
    data = await _request(token, "GET", "/gateways")
    return data.get("value", [])


# ---- Admin API (tenant-wide, requires Tenant.Read.All) ----

async def admin_list_workspaces(token: str, top: int = 100) -> list[dict]:
    data = await _request(token, "GET", "/admin/groups", params={"$top": top})
    return data.get("value", [])


async def admin_list_reports(token: str, top: int = 200) -> list[dict]:
    data = await _request(token, "GET", "/admin/reports", params={"$top": top})
    return data.get("value", [])


async def admin_list_activity_events(token: str, start_datetime: str, end_datetime: str) -> list[dict]:
    data = await _request(
        token, "GET", "/admin/activityevents",
        params={"startDateTime": start_datetime, "endDateTime": end_datetime},
    )
    return data.get("activityEventEntities", [])
