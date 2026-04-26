# team-onboarding-automation

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A Python CLI tool for engineering managers who are tired of onboarding being a scramble.

Generates personalized onboarding plans, validates developer environment setup,
and tracks checklist progress - all from the command line.

---

## Why this exists

Every engineering team has some version of the same problem: a new engineer joins,
someone pastes a stale Google Doc into Slack, and two weeks later half the team is debugging
why their Docker containers will not start while the other half is trying to figure out
who they were supposed to meet with.

The research backs this up. Studies consistently show that structured onboarding improves
time-to-first-contribution by 30-50% and meaningfully increases 90-day retention.
The problem is not that managers do not care - it is that building a good onboarding process
from scratch for every new hire is manual, inconsistent, and easy to deprioritize.

This tool fixes the mechanical parts:
- Every new engineer gets a role-appropriate checklist, not a generic one
- Environment issues get caught on day one, not day five
- Progress is tracked in a format that travels well (YAML and Markdown, no external service required)

What it does not fix: the conversations, the culture, and the human judgment. That part is still on you.

---

## Features

- **Role-aware plans** - Frontend, backend, fullstack, and DevOps roles each get
  a task list built for their actual toolchain
- **Real environment checks** - Runs actual subprocess calls to verify tool versions
  against configurable minimums, with a clean Rich table output
- **Progress tracking** - Mark items complete via CLI; the YAML and Markdown checklist
  both stay in sync
- **Jinja2 templates** - Customize the plan and checklist format without touching Python
- **Zero external services** - Everything is YAML files. Works offline. No database, no SaaS.
- **Installable as a CLI** - `pip install -e .` and `onboard` is available system-wide

---

## Quickstart

```bash
# Clone the repo
git clone https://github.com/njseeber1/team-onboarding-automation.git
cd team-onboarding-automation

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install
pip install -e .

# Verify
onboard --help
```

---

## Commands

### `onboard new` - Create an onboarding plan

```bash
onboard new \
  --name "Jane Smith" \
  --role frontend \
  --start-date 2024-01-15 \
  --manager "Nick Seeber" \
  --buddy "Alex Chen"
```

Generates two files in `engineers/`:
- `engineers/jane-smith.yaml` - machine-readable plan used by the other commands
- `engineers/jane-smith.md` - human-readable checklist to share with the engineer and their buddy

**Supported roles:** `frontend` | `backend` | `fullstack` | `devops`

---

### `onboard check` - Validate the dev environment

```bash
# Check all tools
onboard check

# Check only tools relevant to a specific role
onboard check --role backend

# Stop immediately on the first required failure
onboard check --role devops --fail-fast
```

Outputs a Rich table with PASS/FAIL/WARN status for each tool, the detected version,
the minimum required version, and an install hint for anything that fails.

Example output:

```
                   Environment Check Results
  Tool              Status   Found    Required   Note
 -------------------------------------------------------
  Git               PASS     2.43.0   2.30.0
  Python 3          PASS     3.11.6   3.10.0
  Docker            PASS     24.0.7   20.10.0
  Docker Compose    PASS     2.24.0   2.0.0
  AWS CLI           FAIL     -        2.0.0      Not installed or not in PATH
```

Version minimums and install hints are defined in `config/environment-checks.yaml`
and can be adjusted for your team's standards without modifying any Python.

---

### `onboard status` - View an engineer's progress

```bash
onboard status --engineer jane-smith
```

Shows a progress bar, completion percentage for required tasks,
and a table of all tasks with their current status.

---

### `onboard complete` - Mark a task complete

```bash
onboard complete --engineer jane-smith --item fe-env-001
```

Updates the engineer's YAML file and regenerates the Markdown checklist.
Task IDs are shown in the status table.

---

## Configuration

All configuration is in the `config/` directory. No Python changes required for most customizations.

### `config/roles.yaml`

Defines the task list for each role, organized into categories (`environment`, `access`, `learning`).
Each task has an `id`, `title`, `description`, `estimated_hours`, and `required` flag.

To add a task to a role, add an entry to the appropriate category. To add a new role,
add a new top-level key and update the `--role` choices in `onboard/cli.py`.

### `config/environment-checks.yaml`

Defines which tools to check, how to invoke them, how to parse the version from output,
and what the minimum acceptable version is. Each check also has a `roles` list so
`onboard check --role X` only runs relevant checks.

To add a new tool check:
1. Add an entry to `config/environment-checks.yaml`
2. Specify the `command`, `version_pattern` (regex with one capture group), and `minimum_version`
3. List the `roles` it applies to

---

## Project structure

```
team-onboarding-automation/
- onboard/
  - __init__.py         - package metadata and version
  - cli.py              - Click CLI commands and helpers
- templates/
  - onboarding-plan.yaml.j2   - Jinja2 template for the YAML plan
  - checklist.md.j2           - Jinja2 template for the Markdown checklist
- config/
  - roles.yaml                - Role-specific task definitions
  - environment-checks.yaml   - Tool validation check definitions
- engineers/
  - jane-smith.yaml     - Sample: frontend engineer, week 1
  - marcus-johnson.yaml - Sample: devops engineer, day 2
- pyproject.toml
- requirements.txt
- README.md
- CONTRIBUTING.md
```

---

## What each role includes

| Area | Frontend | Backend | Fullstack | DevOps |
|------|----------|---------|-----------|--------|
| Node.js + npm | Yes | No | Yes | No |
| Python | No | Yes | Yes | Yes |
| Docker | No | Yes | Yes | Yes |
| AWS CLI | No | Yes | Yes | Yes |
| Figma access | Yes | No | Yes | No |
| Database client | No | Yes | Yes | No |
| Terraform | No | No | No | Yes |
| kubectl | No | No | No | Yes |
| Helm | No | No | No | Yes |
| gcloud | No | No | No | Yes |

---

## Sample workflow

**Day the engineer is hired:**
```bash
onboard new --name "Priya Patel" --role backend --start-date 2024-02-05 \
  --manager "Nick Seeber" --buddy "Jordan Lee"
```

Share `engineers/priya-patel.md` with Priya and Jordan.

**On her first day, run the environment checker together:**
```bash
onboard check --role backend
```

Fix anything that fails before moving on.

**End of week 1:**
```bash
onboard status --engineer priya-patel
```

Walk through the status table in her 1:1. Mark off what is done:
```bash
onboard complete --engineer priya-patel --item be-env-001
onboard complete --engineer priya-patel --item be-env-002
onboard complete --engineer priya-patel --item be-acc-003
```

**30-day check-in:** run `onboard status` again. Anything still pending is a conversation starter.

---

## Extending the tool

**Add a new role:** Add a key to `config/roles.yaml`, add the role name to the `click.Choice`
in `onboard/cli.py`, and add relevant checks to `config/environment-checks.yaml`.

**Customize the checklist format:** Edit `templates/checklist.md.j2`. It is a standard Jinja2
template with access to the full engineer and task data.

**Export to another format:** Add a new Jinja2 template and a new command that renders it.
The data model is already structured for easy extension.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

---

## License

MIT. Use it, fork it, adapt it for your team.

---

*Built by [Nick Seeber](https://github.com/njseeber1)*
