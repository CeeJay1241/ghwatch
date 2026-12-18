"""CLI entry point for ghwatch."""

import click

from ghwatch import __version__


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

    click.echo(f"ghwatch v{__version__}")
    click.echo(f"Watching: {owner}/{name}")

    if token:
        click.echo("Token: provided ✓")
    else:
        click.echo("Token: not set (rate limits will be lower)")