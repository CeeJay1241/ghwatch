"""CLI entry point for ghwatch."""

import sys
import time

import click
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

from ghwatch import __version__
from ghwatch.api import GitHubClient, GitHubAPIError
from ghwatch.display import build_runs_table, build_status_bar, build_drilldown

console = Console()

STATUS_FILTERS: dict[str, str] = {
    "running": "in_progress",
    "queued": "queued",
    "failed": "failure",
    "completed": "completed",
    "success": "success",
}


def _resolve_status(
    running: bool,
    queued: bool,
    failed: bool,
    completed: bool,
    success: bool,
) -> str | None:
    """Return the GitHub API status filter, or None for all runs."""
    flags = {
        "running": running,
        "queued": queued,
        "failed": failed,
        "completed": completed,
        "success": success,
    }
    active = [k for k, v in flags.items() if v]
    if len(active) > 1:
        raise click.UsageError("Only one status filter can be used at a time.")
    if active:
        return STATUS_FILTERS[active[0]]
    return None


def _fetch_and_build(
    client: GitHubClient,
    owner: str,
    name: str,
    poll_interval: int,
    is_live: bool,
    status_filter: str | None = None,
) -> Panel:
    """Fetch runs and return a Panel containing the table + status bar."""
    runs = client.get_workflow_runs(owner, name, status=status_filter)
    repo = f"{owner}/{name}"

    title_suffix = f" [{status_filter}]" if status_filter else ""

    if not runs:
        content = Text("No workflow runs found.", style="yellow")
    else:
        content = build_runs_table(
            runs, repo=repo, title=f"⚡ GitHub Actions — {repo}{title_suffix}"
        )

    status = build_status_bar(repo, poll_interval, is_live)
    return Panel(
        content,
        subtitle=status,
        border_style="dim",
        padding=(0, 1),
    )


@click.command()
@click.argument("repo")
@click.option(
    "--token",
    envvar="GITHUB_TOKEN",
    default=None,
    help="GitHub personal access token (or set GITHUB_TOKEN env var).",
)
@click.option(
    "--live",
    "live_mode",
    is_flag=True,
    default=False,
    help="Enable live mode — poll and refresh the table every N seconds.",
)
@click.option(
    "--interval",
    default=10,
    show_default=True,
    type=click.IntRange(5, 300),
    help="Polling interval in seconds for live mode.",
)
@click.option("--running", is_flag=True, help="Show only in-progress runs.")
@click.option("--queued", is_flag=True, help="Show only queued runs.")
@click.option("--failed", is_flag=True, help="Show only failed runs.")
@click.option("--completed", is_flag=True, help="Show only completed runs.")
@click.option("--success", is_flag=True, help="Show only successful runs.")
@click.option(
    "--run",
    "run_number",
    type=int,
    default=None,
    help="Drill into a specific run by its number.",
)
@click.version_option(version=__version__, prog_name="ghwatch")
def main(
    repo: str,
    token: str | None,
    live_mode: bool,
    interval: int,
    running: bool,
    queued: bool,
    failed: bool,
    completed: bool,
    success: bool,
    run_number: int | None,
) -> None:
    """Display GitHub Actions workflow runs for REPO (owner/name)."""
    if "/" not in repo:
        raise click.BadParameter(
            "Repo must be in owner/name format (e.g. pallets/flask).",
            param_hint="'REPO'",
        )

    owner, name = repo.split("/", 1)

    try:
        status_filter = _resolve_status(running, queued, failed, completed, success)
    except click.UsageError:
        raise

    try:
        with GitHubClient(token=token) as client:
            # Drill-down mode
            if run_number is not None:
                runs = client.get_workflow_runs(owner, name, per_page=100)
                target = next(
                    (r for r in runs if r["run_number"] == run_number), None
                )
                if target is None:
                    console.print(
                        f"[bold red]Error:[/] Run #{run_number} not found "
                        f"in recent runs for {owner}/{name}."
                    )
                    sys.exit(1)

                jobs = client.get_run_jobs(owner, name, target["id"])
                table = build_drilldown(
                    target, jobs, repo=f"{owner}/{name}"
                )
                console.print(table)
                console.print(
                    f"\n[dim]View on GitHub: {target['html_url']}[/dim]"
                )
                return

            # Normal mode
            if not live_mode:
                panel = _fetch_and_build(
                    client, owner, name, interval, False, status_filter
                )
                console.print(panel)
                return

            # Live mode
            with Live(console=console, refresh_per_second=1) as live:
                try:
                    while True:
                        panel = _fetch_and_build(
                            client, owner, name, interval, True, status_filter
                        )
                        live.update(panel)
                        time.sleep(interval)
                except KeyboardInterrupt:
                    pass

            console.print("[dim]Stopped watching.[/]")

    except GitHubAPIError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        sys.exit(1)