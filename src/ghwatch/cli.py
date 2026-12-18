"""CLI entry point for ghwatch."""

import sys

import click
from rich.console import Console

from ghwatch import __version__
from ghwatch.api import GitHubClient, GitHubAPIError

console = Console()


@click.command()
@click.argument("repo")
@click.option(
    "--token",
    envvar="GITHUB_TOKEN",
    default=None,
    help="GitHub personal access token (or set GITHUB_TOKEN env var).",
)
@click.version_option(version=__version__, prog_name="ghwatch")
def main(repo: str, token: str | None) -> None:
    """Display GitHub Actions workflow runs for REPO (owner/name)."""
    if "/" not in repo:
        raise click.BadParameter(
            "Repo must be in owner/name format (e.g. pallets/flask).",
            param_hint="'REPO'",
        )

    owner, name = repo.split("/", 1)

    try:
        with GitHubClient(token=token) as client:
            runs = client.get_workflow_runs(owner, name)
    except GitHubAPIError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        sys.exit(1)

    if not runs:
        console.print("[yellow]No workflow runs found.[/]")
        return

    for run in runs:
        status = run["conclusion"] or run["status"]
        console.print(
            f"#{run['run_number']}  {run['name']:<30}  "
            f"{run['branch']:<20}  {status:<12}  {run['duration']}"
        )