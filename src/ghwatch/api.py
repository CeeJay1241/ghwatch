"""GitHub REST API client for fetching workflow runs."""

from datetime import datetime, timezone
from typing import Any

import httpx


class GitHubAPIError(Exception):
    """Raised when a GitHub API request fails."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"GitHub API error {status_code}: {message}")


class GitHubClient:
    """Thin wrapper around the GitHub REST API for Actions endpoints."""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: str | None = None) -> None:
        headers: dict[str, str] = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"

        self._client = httpx.Client(
            base_url=self.BASE_URL,
            headers=headers,
            timeout=15.0,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _request(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        response = self._client.get(endpoint, params=params)
        if response.status_code == 404:
            raise GitHubAPIError(404, "Repository or resource not found")
        if response.status_code == 401:
            raise GitHubAPIError(401, "Bad credentials — check your token")
        if response.status_code == 403:
            remaining = response.headers.get("x-ratelimit-remaining", "?")
            raise GitHubAPIError(
                403, f"Forbidden — rate limit remaining: {remaining}"
            )
        if response.status_code != 200:
            raise GitHubAPIError(response.status_code, response.text[:200])
        return response.json()

    def get_workflow_runs(
        self,
        owner: str,
        name: str,
        status: str | None = None,
        per_page: int = 20,
    ) -> list[dict[str, Any]]:
        """Fetch recent workflow runs for a repository."""
        params: dict[str, Any] = {"per_page": per_page}
        if status:
            params["status"] = status

        data = self._request(
            f"/repos/{owner}/{name}/actions/runs", params=params
        )
        return self._parse_runs(data.get("workflow_runs", []))
    


    def get_run_jobs(
        self, owner: str, name: str, run_id: int
    ) -> list[dict[str, Any]]:
        """Fetch jobs for a specific workflow run."""
        data = self._request(
            f"/repos/{owner}/{name}/actions/runs/{run_id}/jobs"
        )
        return self._parse_jobs(data.get("jobs", []))

    def _parse_jobs(self, raw_jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        jobs = []
        for j in raw_jobs:
            steps = []
            for s in j.get("steps", []):
                steps.append(
                    {
                        "name": s.get("name", "Unknown"),
                        "status": s.get("status", "unknown"),
                        "conclusion": s.get("conclusion"),
                        "number": s.get("number", 0),
                    }
                )

            started = j.get("started_at")
            completed = j.get("completed_at")
            duration = ""
            if started and completed:
                from datetime import datetime

                start_dt = datetime.fromisoformat(started)
                end_dt = datetime.fromisoformat(completed)
                delta = end_dt - start_dt
                total_seconds = int(delta.total_seconds())
                minutes, seconds = divmod(total_seconds, 60)
                duration = f"{minutes}m {seconds}s"

            jobs.append(
                {
                    "id": j["id"],
                    "name": j.get("name", "Unknown"),
                    "status": j.get("status", "unknown"),
                    "conclusion": j.get("conclusion"),
                    "duration": duration,
                    "steps": steps,
                }
            )
        return jobs
    def _parse_runs(self, raw_runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        runs = []
        now = datetime.now(timezone.utc)

        for r in raw_runs:
            started = r.get("run_started_at")
            updated = r.get("updated_at")

            duration = ""
            if started:
                start_dt = datetime.fromisoformat(started)
                end_dt = (
                    datetime.fromisoformat(updated)
                    if updated and r.get("status") == "completed"
                    else now
                )
                delta = end_dt - start_dt
                total_seconds = int(delta.total_seconds())
                minutes, seconds = divmod(total_seconds, 60)
                duration = f"{minutes}m {seconds}s"

            runs.append(
                {
                    "id": r["id"],
                    "name": r.get("name", "Unknown"),
                    "branch": r.get("head_branch", "—"),
                    "status": r.get("status", "unknown"),
                    "conclusion": r.get("conclusion"),
                    "duration": duration,
                    "event": r.get("event", "—"),
                    "run_number": r.get("run_number", 0),
                    "html_url": r.get("html_url", ""),
                }
            )

        return runs