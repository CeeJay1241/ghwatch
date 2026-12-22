# ghwatch
![ghwatch on PyPI](screenshot.png)
[![PyPI](https://img.shields.io/pypi/v/ghwatch)](https://pypi.org/project/ghwatch/)

A terminal dashboard for monitoring GitHub Actions workflow runs.

## Features

- **Rich terminal UI** — color-coded status indicators with live-updating display
- **Live mode** — continuously polls GitHub for updated run statuses
- **Status filtering** — filter runs by `--running`, `--failed`, `--completed`, `--success`, or `--queued`
- **Run drill-down** — inspect individual run jobs, steps, and durations with `--run`
- **Multi-repo support** — monitor multiple repositories from a single YAML config

## Installation

```bash
pip install ghwatch
```

## Quick start

```bash
# Watch a single repo
ghwatch owner/repo

# Use a GitHub token for private repos or higher rate limits
ghwatch owner/repo --token ghp_xxxxxxxxxxxx

# Or set it as an environment variable
export GITHUB_TOKEN=ghp_xxxxxxxxxxxx
ghwatch owner/repo
```

## Usage

```
ghwatch [OPTIONS] [REPO]
```

### Options

| Flag | Description |
|------|-------------|
| `--token` | GitHub personal access token |
| `--live` | Enable live-updating dashboard |
| `--interval` | Poll interval in seconds (default: 10) |
| `--running` | Show only in-progress runs |
| `--queued` | Show only queued runs |
| `--failed` | Show only failed runs |
| `--completed` | Show only completed runs |
| `--success` | Show only successful runs |
| `--run ID` | Drill down into a specific run |
| `--config PATH` | Path to multi-repo YAML config |
| `--version` | Show version |

### Multi-repo config

Create a `repos.yml` file:g

```yaml
repos:
  - repo: owner/repo-one
  - repo: owner/repo-two
    token: ghp_different_token
```

Then run:

```bash
ghwatch --config repos.yml
ghwatch --config repos.yml --live
```

## License

MIT