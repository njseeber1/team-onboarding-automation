# Contributing

Thank you for your interest in improving this tool. Contributions are welcome.

## Getting started

1. Fork the repository and clone your fork.
2. Create a virtual environment and install the package in editable mode:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

3. Create a feature branch:

```bash
git checkout -b feature/your-feature-name
```

## What to work on

Check the [open issues](https://github.com/njseeber1/team-onboarding-automation/issues) for ideas.
Good starting points are tagged `good first issue`.

Common contribution types:
- Adding new environment checks to `config/environment-checks.yaml`
- Adding or improving role-specific tasks in `config/roles.yaml`
- Improving CLI output formatting
- Adding new roles (e.g., `data`, `mobile`, `security`)
- Bug fixes

## Code style

- Follow PEP 8. Run `ruff check .` before submitting.
- Keep functions small and focused. If a function does two things, split it.
- No em dashes in code comments or docs. Use a regular hyphen (-).
- All new CLI options must include a `--help` string.
- Prefer explicit over clever. This tool is read by managers, not just developers.

## Adding a new role

1. Add a new key under `roles:` in `config/roles.yaml` following the existing structure.
2. Add the role to the `click.Choice` list in `onboard/cli.py` (the `new` and `check` commands).
3. Add role-specific environment checks to `config/environment-checks.yaml` with the new role listed under `roles:`.
4. Update `README.md` to document the new role.
5. Add a sample engineer YAML to `engineers/` demonstrating the new role.

## Adding a new environment check

Edit `config/environment-checks.yaml`. Each check requires:
- `id` - unique snake_case identifier
- `display_name` - shown in the Rich table
- `command` - list of args passed to subprocess
- `version_pattern` - regex with one capture group for the version number
- `minimum_version` - semver string
- `required` - boolean
- `install_hint` - URL or short instruction
- `roles` - list of role names this check applies to

Test your check by running:
```bash
onboard check --role <your-role>
```

## Pull request checklist

- [ ] The CLI runs without errors (`onboard --help`, `onboard new --help`, etc.)
- [ ] New config entries follow the existing schema
- [ ] `README.md` is updated if the user-facing behavior changes
- [ ] Commit messages are clear and in the imperative mood (e.g., "Add kubectl check for devops role")

## Questions

Open an issue or reach out via GitHub Discussions.
