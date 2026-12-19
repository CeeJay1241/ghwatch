"""CLI entry point for ghwatch."""

import sys
import time

import click
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ghwatch import __version__
from ghwatch.api import GitHubClient, GitHubAPIError
from ghwatch.config import load_config, ConfigError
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


def _fetch_single_repo(
    client: GitHubClient,
    owner: str,
    name: str,
    status_filter: str | None = None,
) -> list[dict]:
    """Fetch runs for one repo, return parsed list."""
    return client.get_workflow_runs(owner, name, status=status_filter)


def _build_multi_repo_table(
    all_runs: list[tuple[str, list[dict]]],
    status_filter: str | None,
) -> Table:
    """Build a combined table for multiple repos."""
    suffix = f" [{status_filter}]" if status_filter else ""
    table = Table(
        title=f"⚡ GitHub Actions — Multi-Repo{suffix}",
        title_style="bold",
        border_style="dim",
        show_lines=False,
        pad_edge=True,
    )

    table.add_column("Repo", style="bold blue", max_width=30)
    table.add_column("#", style="dim", width=5, justify="right")
    table.add_column("Workflow", style="bold", max_width=30)
    table.add_column("Branch", style="cyan", max_width=20)
    table.add_column("Status", min_width=14)
    table.add_column("Duration", justify="right", style="dim")
    table.add_column("Event", style="magenta")

    from ghwatch.display import _format_status

    for repo_name, runs in all_runs:
        if not runs:
            table.add_row(repo_name, "", "", "", "[yellow]No runs[/]", "", "")
            continue
        for i, run in enumerate(runs[:10]):  # cap at 10 per repo
            table.add_row(
                repo_name if i == 0 else "",
                str(run["run_number"]),
                run["name"],
                run["branch"],
                _format_status(run["status"], run["conclusion"]),
                run["duration"],
                run["event"],
            )

    return table


def _build_panel(
    content,
    repo_label: str,
    poll_interval: int,
    is_live: bool,
) -> Panel:
    status = build_status_bar(repo_label, poll_interval, is_live)
    return Panel(
        content,
        subtitle=status,
        border_style="dim",
        padding=(0, 1),
    )


@click.command()
@click.argument("repo", required=False)
@click.option(
    "--token",
    envvar="GITHUB_TOKEN",
    default=None,
    help="GitHub personal access token (or set GITHUB_TOKEN env var).",
)
@click.option(
    "--config",
    "config_path",
    type=click.Path(),
    default=None,
    help="Path to a YAML config file listing multiple repos.",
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
    help="Drill into a specific run by its number (single-repo only).",
)
@click.version_option(version=__version__, prog_name="ghwatch")
def main(
    repo: str | None,
    token: str | None,
    config_path: str | None,
    live_mode: bool,
    interval: int,
    running: bool,
    queued: bool,
    failed: bool,
    completed: bool,
    success: bool,
    run_number: int | None,
) -> None:
    """Display GitHub Actions workflow runs for REPO (owner/name).

    Either pass a REPO argument or use --config with a YAML file.
    """
    if not repo and not config_path:
        raise click.UsageError("Provide a REPO argument or --config path.")

    if repo and config_path:
        raise click.UsageError("Use either a REPO argument or --config, not both.")

    try:
        status_filter = _resolve_status(running, queued, failed, completed, success)
    except click.UsageError:
        raise

    # --- Single-repo mode ---
    if repo:
        if "/" not in repo:
            raise click.BadParameter(
                "Repo must be in owner/name format (e.g. pallets/flask).",
                param_hint="'REPO'",
            )
        owner, name = repo.split("/", 1)

        try:
            with GitHubClient(token=token) as client:
                # Drill-down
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
                    drilldown = build_drilldown(
                        target, jobs, repo=f"{owner}/{name}"
                    )
                    console.print(drilldown)
                    console.print(
                        f"\n[dim]View on GitHub: {target['html_url']}[/dim]"
                    )
                    return

                # Normal / live
                if not live_mode:
                    runs = _fetch_single_repo(
                        client, owner, name, status_filter
                    )
                    if not runs:
                        console.print("[yellow]No workflow runs found.[/]")
                        return
                    table = build_runs_table(runs, repo=f"{owner}/{name}")
                    panel = _build_panel(
                        table, f"{owner}/{name}", interval, False
                    )
                    console.print(panel)
                    return

                with Live(console=console, refresh_per_second=1) as live:
                    try:
                        while True:
                            runs = _fetch_single_repo(
                                client, owner, name, status_filter
                            )
                            if runs:
                                content = build_runs_table(
                                    runs, repo=f"{owner}/{name}"
                                )
                            else:
                                content = Text(
                                    "No workflow runs found.", style="yellow"
                                )
                            panel = _build_panel(
                                content, f"{owner}/{name}", interval, True
                            )
                            live.update(panel)
                            time.sleep(interval)
                    except KeyboardInterrupt:
                        pass
                console.print("[dim]Stopped watching.[/]")

        except GitHubAPIError as exc:
            console.print(f"[bold red]Error:[/] {exc}")
            sys.exit(1)
        return

    # --- Multi-repo mode ---
    if run_number is not None:
        raise click.UsageError("--run is only supported in single-repo mode.")

    try:
        repos = load_config(config_path)
    except ConfigError as exc:
        console.print(f"[bold red]Config error:[/] {exc}")
        sys.exit(1)

    repo_label = f"{len(repos)} repos"

    def _fetch_all() -> list[tuple[str, list[dict]]]:
        all_runs: list[tuple[str, list[dict]]] = []
        for entry in repos:
            entry_token = entry["token"] or token
            try:
                with GitHubClient(token=entry_token) as client:
                    runs = _fetch_single_repo(
                        client,
                        entry["owner"],
                        entry["name"],
                        status_filter,
                    )
                    all_runs.append(
                        (f"{entry['owner']}/{entry['name']}", runs)
                    )
            except GitHubAPIError as exc:
                all_runs.append(
                    (f"{entry['owner']}/{entry['name']}", [])
                )
                console.print(
                    f"[dim yellow]Warning: {entry['owner']}/{entry['name']}: "
                    f"{exc}[/]"
                )
        return all_runs

    try:
        if not live_mode:
            all_runs = _fetch_all()
            table = _build_multi_repo_table(all_runs, status_filter)
            panel = _build_panel(table, repo_label, interval, False)
            console.print(panel)
            return

        with Live(console=console, refresh_per_second=1) as live:
            try:
                while True:
                    all_runs = _fetch_all()
                    table = _build_multi_repo_table(all_runs, status_filter)
                    panel = _build_panel(table, repo_label, interval, True)
                    live.update(panel)
                    time.sleep(interval)
            except KeyboardInterrupt:
                pass
        console.print("[dim]Stopped watching.[/]")

    except Exception as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        sys.exit(1)