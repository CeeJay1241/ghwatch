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
from ghwatch.display import build_runs_table, build_status_bar

console = Console()


def _fetch_and_build(
    client: GitHubClient,
    owner: str,
    name: str,
    poll_interval: int,
    is_live: bool,
) -> Panel:
    """Fetch runs and return a Panel containing the table + status bar."""
    runs = client.get_workflow_runs(owner, name)
    repo = f"{owner}/{name}"

    if not runs:
        content = Text("No workflow runs found.", style="yellow")
    else:
        content = build_runs_table(runs, repo=repo)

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
@click.version_option(version=__version__, prog_name="ghwatch")
def main(
    repo: str,
    token: str | None,
    live_mode: bool,
    interval: int,
) -> None:
    """Display GitHub Actions workflow runs for REPO (owner/name)."""
    if "/" not in repo:
        raise click.BadParameter(
            "Repo must be in owner/name format (e.g. pallets/flask).",
            param_hint="'REPO'",
        )

    owner, name = repo.split("/", 1)

    try:
        with GitHubClient(token=token) as client:
            if not live_mode:
                panel = _fetch_and_build(client, owner, name, interval, False)
                console.print(panel)
                return

            # Live mode: poll and refresh
            with Live(console=console, refresh_per_second=1) as live:
                try:
                    while True:
                        panel = _fetch_and_build(
                            client, owner, name, interval, True
                        )
                        live.update(panel)
                        time.sleep(interval)
                except KeyboardInterrupt:
                    pass

            console.print("[dim]Stopped watching.[/]")

    except GitHubAPIError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        sys.exit(1)