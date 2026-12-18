"""Rich-based terminal display for workflow runs."""

from rich.table import Table


STATUS_STYLES: dict[str, tuple[str, str]] = {
    # (color, emoji)
    "success": ("green", "✓"),
    "failure": ("red", "✗"),
    "cancelled": ("yellow", "⊘"),
    "skipped": ("dim", "⊘"),
    "in_progress": ("cyan", "⟳"),
    "queued": ("blue", "◷"),
    "waiting": ("blue", "◷"),
    "requested": ("blue", "◷"),
    "pending": ("yellow", "◷"),
}


def _format_status(status: str, conclusion: str | None) -> str:
    """Return a Rich-styled status string."""
    display = conclusion or status
    color, icon = STATUS_STYLES.get(display, ("white", "?"))
    return f"[{color}]{icon} {display}[/{color}]"


def build_runs_table(
    runs: list[dict],
    repo: str,
    title: str | None = None,
) -> Table:
    """Build a Rich Table from a list of parsed workflow runs."""
    table = Table(
        title=title or f"⚡ GitHub Actions — {repo}",
        title_style="bold",
        border_style="dim",
        show_lines=False,
        pad_edge=True,
    )

    table.add_column("#", style="dim", width=5, justify="right")
    table.add_column("Workflow", style="bold", max_width=35)
    table.add_column("Branch", style="cyan", max_width=25)
    table.add_column("Status", min_width=14)
    table.add_column("Duration", justify="right", style="dim")
    table.add_column("Event", style="magenta")

    for run in runs:
        table.add_row(
            str(run["run_number"]),
            run["name"],
            run["branch"],
            _format_status(run["status"], run["conclusion"]),
            run["duration"],
            run["event"],
        )

    return table

def build_status_bar(repo: str, poll_interval: int, is_live: bool) -> str:
    """Build a status bar string for the live display footer."""
    if is_live:
        return (
            f"[dim]Watching [bold]{repo}[/bold] — "
            f"polling every {poll_interval}s — "
            f"press Ctrl+C to stop[/dim]"
        )
    return f"[dim]{repo} — single fetch[/dim]"