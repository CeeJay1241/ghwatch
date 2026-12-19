"""YAML config file support for multi-repo watching."""

from pathlib import Path

import yaml


class ConfigError(Exception):
    """Raised when the config file is invalid."""


def load_config(path: str | Path) -> list[dict[str, str | None]]:
    """Load a YAML config file and return a list of repo entries.

    Expected format:

        repos:
          - repo: owner/name
            token: ghp_...     # optional, overrides CLI --token
          - repo: another/repo

    Returns a list of dicts with keys "owner", "name", and "token".
    """
    config_path = Path(path)
    if not config_path.exists():
        raise ConfigError(f"Config file not found: {config_path}")

    try:
        with open(config_path) as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {config_path}: {exc}")

    if not isinstance(data, dict) or "repos" not in data:
        raise ConfigError(
            f"Config file must have a top-level 'repos' key: {config_path}"
        )

    repos_raw = data["repos"]
    if not isinstance(repos_raw, list) or not repos_raw:
        raise ConfigError("'repos' must be a non-empty list.")

    repos = []
    for i, entry in enumerate(repos_raw):
        if isinstance(entry, str):
            repo_str = entry
            entry_token = None
        elif isinstance(entry, dict):
            repo_str = entry.get("repo", "")
            entry_token = entry.get("token")
        else:
            raise ConfigError(f"Invalid entry at position {i}: {entry}")

        if "/" not in repo_str:
            raise ConfigError(
                f"Repo must be in owner/name format, got: '{repo_str}'"
            )

        owner, name = repo_str.split("/", 1)
        repos.append({"owner": owner, "name": name, "token": entry_token})

    return repos