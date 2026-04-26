"""
onboard CLI - main entry point

All commands live here. Helpers for environment checking, plan generation,
and progress tracking are called from this module.
"""

import re
import subprocess
import sys
from datetime import datetime, date
from pathlib import Path

import click
import yaml
from jinja2 import Environment, FileSystemLoader
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table
from rich import box

from onboard import __version__

console = Console()

# Resolve paths relative to the package root, not the working directory.
PACKAGE_ROOT = Path(__file__).parent.parent
TEMPLATES_DIR = PACKAGE_ROOT / "templates"
CONFIG_DIR = PACKAGE_ROOT / "config"
ENGINEERS_DIR = PACKAGE_ROOT / "engineers"


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
@click.version_option(__version__, prog_name="onboard")
def cli():
    """
    Team Onboarding Automation - streamline how engineers ramp up.

    Run `onboard COMMAND --help` for details on any command.
    """


# ---------------------------------------------------------------------------
# onboard new
# ---------------------------------------------------------------------------


@cli.command("new")
@click.option("--name", required=True, help='Full name of the new engineer, e.g. "Jane Smith"')
@click.option(
    "--role",
    required=True,
    type=click.Choice(["frontend", "backend", "fullstack", "devops"], case_sensitive=False),
    help="Engineering role - determines which tasks are included",
)
@click.option(
    "--start-date",
    required=True,
    help="Start date in YYYY-MM-DD format",
)
@click.option("--manager", default="", help="Manager name (optional)")
@click.option("--buddy", default="", help="Onboarding buddy name (optional)")
@click.option("--email", default="", help="Engineer email address (optional)")
def new_engineer(name, role, start_date, manager, buddy, email):
    """
    Create a personalized onboarding plan for a new engineer.

    Generates two files in the engineers/ directory:

    \b
      engineers/<slug>.yaml  - Machine-readable plan (used by status/complete)
      engineers/<slug>.md    - Human-readable checklist to share with the engineer
    """
    # Validate date
    try:
        parsed_date = datetime.strptime(start_date, "%Y-%m-%d").date()
    except ValueError:
        console.print(
            f"[red]Invalid start date:[/red] '{start_date}'. Use YYYY-MM-DD format."
        )
        sys.exit(1)

    # Load role config
    roles_config = _load_yaml(CONFIG_DIR / "roles.yaml")
    if role not in roles_config.get("roles", {}):
        console.print(f"[red]Unknown role:[/red] '{role}'")
        sys.exit(1)

    role_data = roles_config["roles"][role]
    slug = _slugify(name)

    # Build engineer metadata
    engineer = {
        "name": name,
        "slug": slug,
        "role": role,
        "role_display": role_data["display_name"],
        "start_date": str(parsed_date),
        "manager": manager,
        "buddy": buddy,
        "email": email,
    }

    task_categories = role_data.get("tasks", {})
    generated_at = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    # Render templates
    jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)

    yaml_template = jinja_env.get_template("onboarding-plan.yaml.j2")
    md_template = jinja_env.get_template("checklist.md.j2")

    template_ctx = {
        "engineer": engineer,
        "task_categories": task_categories,
        "generated_at": generated_at,
        "tool_version": __version__,
        "completed_items": [],
    }

    yaml_output = yaml_template.render(**template_ctx)
    md_output = md_template.render(**template_ctx)

    # Write files
    ENGINEERS_DIR.mkdir(exist_ok=True)
    yaml_path = ENGINEERS_DIR / f"{slug}.yaml"
    md_path = ENGINEERS_DIR / f"{slug}.md"

    if yaml_path.exists():
        console.print(
            f"[yellow]Warning:[/yellow] {yaml_path.name} already exists. Overwriting."
        )

    yaml_path.write_text(yaml_output, encoding="utf-8")
    md_path.write_text(md_output, encoding="utf-8")

    # Count tasks
    total_required = sum(
        1 for items in task_categories.values() for t in items if t.get("required")
    )
    total_optional = sum(
        1 for items in task_categories.values() for t in items if not t.get("required")
    )

    console.print()
    console.print(
        Panel.fit(
            f"[bold green]Onboarding plan created[/bold green]\n\n"
            f"  Engineer : [cyan]{name}[/cyan]\n"
            f"  Role     : [cyan]{role_data['display_name']}[/cyan]\n"
            f"  Start    : [cyan]{parsed_date}[/cyan]\n"
            f"  Tasks    : [cyan]{total_required} required, {total_optional} optional[/cyan]",
            title="[bold]onboard new[/bold]",
            border_style="green",
        )
    )
    console.print()
    console.print(f"  [dim]Plan YAML :[/dim]  {yaml_path}")
    console.print(f"  [dim]Checklist :[/dim]  {md_path}")
    console.print()
    console.print(
        "[dim]Share the markdown checklist with the engineer and their buddy.[/dim]"
    )
    console.print(
        f"[dim]Track progress with:[/dim] [bold]onboard status --engineer {slug}[/bold]"
    )
    console.print()


# ---------------------------------------------------------------------------
# onboard check
# ---------------------------------------------------------------------------


@cli.command("check")
@click.option(
    "--role",
    default=None,
    type=click.Choice(["frontend", "backend", "fullstack", "devops"], case_sensitive=False),
    help="Filter checks to those relevant for a specific role",
)
@click.option(
    "--fail-fast",
    is_flag=True,
    default=False,
    help="Stop after the first failing required check",
)
def check_environment(role, fail_fast):
    """
    Validate the local development environment.

    Runs version checks for required tools and displays a pass/fail table.
    Use --role to run only the checks relevant to a specific engineering role.
    """
    checks_config = _load_yaml(CONFIG_DIR / "environment-checks.yaml")
    all_checks = checks_config.get("checks", [])

    if role:
        checks = [c for c in all_checks if role in c.get("roles", [])]
        console.print(
            f"\n[dim]Running environment checks for role:[/dim] [bold]{role}[/bold]\n"
        )
    else:
        checks = all_checks
        console.print("\n[dim]Running all environment checks...[/dim]\n")

    table = Table(
        title="Environment Check Results",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
        expand=False,
    )
    table.add_column("Tool", style="bold", min_width=20)
    table.add_column("Status", justify="center", min_width=8)
    table.add_column("Found", min_width=12)
    table.add_column("Required", min_width=12)
    table.add_column("Note", min_width=30)

    passed = 0
    failed = 0
    skipped = 0
    fatal = False

    for check in checks:
        result = _run_check(check)

        if result["status"] == "pass":
            status_cell = "[bold green]PASS[/bold green]"
            passed += 1
        elif result["status"] == "fail":
            if check.get("required"):
                status_cell = "[bold red]FAIL[/bold red]"
                failed += 1
                if fail_fast:
                    fatal = True
            else:
                status_cell = "[bold yellow]WARN[/bold yellow]"
                failed += 1
        else:
            status_cell = "[dim]SKIP[/dim]"
            skipped += 1

        table.add_row(
            check["display_name"],
            status_cell,
            result.get("found_version", "[dim]-[/dim]"),
            check.get("minimum_version", "[dim]-[/dim]"),
            result.get("note", ""),
        )

        if fatal:
            break

    console.print(table)
    console.print()

    if failed == 0:
        console.print(
            Panel.fit(
                f"[bold green]All checks passed![/bold green]  "
                f"{passed} passed, {skipped} skipped",
                border_style="green",
            )
        )
    else:
        required_failures = sum(
            1
            for c in checks
            if c.get("required") and _run_check(c)["status"] == "fail"
        )
        console.print(
            Panel.fit(
                f"[bold red]{failed} check(s) failed[/bold red]  "
                f"({passed} passed, {skipped} skipped)\n\n"
                "[dim]Review the install hints above to resolve missing tools.[/dim]",
                border_style="red",
            )
        )

    console.print()

    # Print install hints for failed checks
    hint_checks = [c for c in checks if _run_check(c)["status"] == "fail" and c.get("install_hint")]
    if hint_checks:
        console.print("[bold]Install hints:[/bold]")
        for c in hint_checks:
            console.print(f"  [cyan]{c['display_name']}[/cyan]: {c['install_hint']}")
        console.print()


# ---------------------------------------------------------------------------
# onboard status
# ---------------------------------------------------------------------------


@cli.command("status")
@click.option(
    "--engineer",
    required=True,
    help="Engineer slug (e.g. jane-smith). Matches the filename in engineers/",
)
def show_status(engineer):
    """
    Show an engineer's onboarding progress.

    Reads from the engineer's YAML file and displays a progress summary
    with completed, pending, and optional tasks.
    """
    plan = _load_engineer_plan(engineer)

    eng = plan["engineer"]
    progress_data = plan.get("progress", {})
    completed = set(progress_data.get("completed_items", []))
    tasks_by_cat = plan.get("tasks", {})

    all_tasks = []
    for cat, items in tasks_by_cat.items():
        for item in items:
            all_tasks.append((cat, item))

    required_tasks = [(c, t) for c, t in all_tasks if t.get("required")]
    optional_tasks = [(c, t) for c, t in all_tasks if not t.get("required")]

    required_done = sum(1 for _, t in required_tasks if t["id"] in completed)
    optional_done = sum(1 for _, t in optional_tasks if t["id"] in completed)
    total_done = required_done + optional_done

    pct = int((required_done / len(required_tasks)) * 100) if required_tasks else 0

    # Header panel
    console.print()
    console.print(
        Panel.fit(
            f"[bold]{eng['name']}[/bold]  -  {eng['role_display']}\n"
            f"Start date: [cyan]{eng['start_date']}[/cyan]   "
            f"Manager: [cyan]{eng.get('manager') or 'TBD'}[/cyan]   "
            f"Buddy: [cyan]{eng.get('buddy') or 'TBD'}[/cyan]",
            title="[bold]Onboarding Status[/bold]",
            border_style="cyan",
        )
    )
    console.print()

    # Progress bar (ASCII-safe for cross-platform terminal compatibility)
    bar_filled = int(pct / 5)
    bar_empty = 20 - bar_filled
    bar = "[green]" + "#" * bar_filled + "[/green]" + "[dim]" + "-" * bar_empty + "[/dim]"
    console.print(
        f"  Required tasks  [{bar}]  [bold]{pct}%[/bold]  "
        f"({required_done}/{len(required_tasks)})"
    )
    if optional_tasks:
        console.print(
            f"  Optional tasks  [dim]{optional_done}/{len(optional_tasks)} complete[/dim]"
        )
    console.print()

    # Task table
    table = Table(
        box=box.SIMPLE,
        show_header=True,
        header_style="bold",
        expand=True,
    )
    table.add_column("", justify="center", width=3)
    table.add_column("ID", style="dim", min_width=12)
    table.add_column("Task", min_width=40)
    table.add_column("Category", min_width=14)
    table.add_column("Req", justify="center", width=4)
    table.add_column("Est (h)", justify="right", width=7)

    for cat, item in all_tasks:
        done = item["id"] in completed
        check = "[green]x[/green]" if done else "[dim]o[/dim]"
        title_style = "[dim]" if done else ""
        title_end = "[/dim]" if done else ""
        req_mark = "[green]Y[/green]" if item.get("required") else "[dim]-[/dim]"

        table.add_row(
            check,
            item["id"],
            f"{title_style}{item['title']}{title_end}",
            cat.replace("_", " ").title(),
            req_mark,
            str(item.get("estimated_hours", "")),
        )

    console.print(table)

    last_updated = progress_data.get("last_updated", "never")
    console.print(f"\n  [dim]Last updated: {last_updated}[/dim]")
    console.print(
        f"\n  Mark an item complete: "
        f"[bold]onboard complete --engineer {engineer} --item <item-id>[/bold]\n"
    )


# ---------------------------------------------------------------------------
# onboard complete
# ---------------------------------------------------------------------------


@cli.command("complete")
@click.option(
    "--engineer",
    required=True,
    help="Engineer slug (e.g. jane-smith)",
)
@click.option(
    "--item",
    required=True,
    help="Task ID to mark complete (e.g. fe-env-001)",
)
def mark_complete(engineer, item):
    """
    Mark a checklist item as complete for an engineer.

    Updates the engineer's YAML plan and regenerates their markdown checklist
    to reflect the new completion state.
    """
    plan_path = ENGINEERS_DIR / f"{engineer}.yaml"
    if not plan_path.exists():
        console.print(
            f"[red]No plan found for engineer:[/red] '{engineer}'\n"
            f"Expected file: {plan_path}"
        )
        sys.exit(1)

    # Load raw YAML preserving structure
    with open(plan_path, encoding="utf-8") as f:
        plan = yaml.safe_load(f)

    # Find the task
    tasks_by_cat = plan.get("tasks", {})
    found_task = None
    for cat, items in tasks_by_cat.items():
        for task in items:
            if task["id"] == item:
                found_task = task
                break

    if not found_task:
        console.print(
            f"[red]Task ID not found:[/red] '{item}'\n"
            f"Run [bold]onboard status --engineer {engineer}[/bold] to see available task IDs."
        )
        sys.exit(1)

    # Update progress
    progress = plan.setdefault("progress", {"completed_items": [], "last_updated": ""})
    completed = progress.get("completed_items", []) or []

    if item in completed:
        console.print(
            f"[yellow]Already complete:[/yellow] '{item}' - {found_task['title']}"
        )
        return

    completed.append(item)
    progress["completed_items"] = completed
    progress["last_updated"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    # Recalculate percentage
    all_tasks_flat = [t for items in tasks_by_cat.values() for t in items]
    required_total = sum(1 for t in all_tasks_flat if t.get("required"))
    required_done = sum(1 for t in all_tasks_flat if t.get("required") and t["id"] in completed)
    progress["completion_percentage"] = (
        int((required_done / required_total) * 100) if required_total else 0
    )

    # Mark the task status in-place
    for cat, items in tasks_by_cat.items():
        for task in items:
            if task["id"] == item:
                task["status"] = "complete"

    plan["progress"] = progress

    with open(plan_path, "w", encoding="utf-8") as f:
        yaml.dump(plan, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    # Regenerate the markdown checklist
    _regenerate_checklist(engineer, plan)

    console.print()
    console.print(
        f"[bold green]Marked complete:[/bold green] {found_task['title']}\n"
        f"[dim]({item})[/dim]"
    )
    console.print(
        f"\nRequired progress: [bold]{progress['completion_percentage']}%[/bold] "
        f"({required_done}/{required_total})"
    )
    console.print(
        f"\n[dim]Run[/dim] [bold]onboard status --engineer {engineer}[/bold] "
        f"[dim]for the full view.[/dim]\n"
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict:
    """Load and parse a YAML file, exiting with a helpful message on failure."""
    if not path.exists():
        console.print(f"[red]Config file not found:[/red] {path}")
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _load_engineer_plan(slug: str) -> dict:
    """Load an engineer's plan YAML, exiting with a clear error if not found."""
    plan_path = ENGINEERS_DIR / f"{slug}.yaml"
    if not plan_path.exists():
        console.print(
            f"[red]No plan found for:[/red] '{slug}'\n"
            f"Expected file: {plan_path}\n\n"
            f"Create one with: [bold]onboard new --name \"...\" --role ... --start-date ...[/bold]"
        )
        sys.exit(1)
    return _load_yaml(plan_path)


def _slugify(name: str) -> str:
    """Convert a full name to a URL/filename-safe slug."""
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug


def _parse_version(version_str: str) -> tuple:
    """Parse a version string into a comparable tuple of ints."""
    parts = re.findall(r"\d+", version_str)
    return tuple(int(p) for p in parts[:3]) if parts else (0,)


def _version_meets_minimum(found: str, minimum: str) -> bool:
    """Return True if found_version >= minimum_version."""
    return _parse_version(found) >= _parse_version(minimum)


def _run_check(check: dict) -> dict:
    """
    Execute a single environment check and return a result dict with keys:
      status: 'pass' | 'fail' | 'skip'
      found_version: str or None
      note: str
    """
    commands_to_try = [check["command"]]
    if "fallback_command" in check:
        commands_to_try.append(check["fallback_command"])

    raw_output = None
    for cmd in commands_to_try:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
            )
            # Only accept output from successful runs to avoid Windows Store
            # redirect messages and other shell-level error strings.
            if result.returncode == 0:
                # Some tools (e.g. ssh -V) write version to stderr
                raw_output = result.stdout or result.stderr
                if raw_output:
                    break
        except FileNotFoundError:
            continue
        except subprocess.TimeoutExpired:
            return {
                "status": "fail",
                "found_version": None,
                "note": "Timed out",
            }
        except Exception as exc:
            return {
                "status": "fail",
                "found_version": None,
                "note": str(exc)[:60],
            }

    if not raw_output:
        hint = check.get("install_hint", "")
        return {
            "status": "fail",
            "found_version": "[dim]not found[/dim]",
            "note": "Not installed or not in PATH",
        }

    pattern = check.get("version_pattern")
    if not pattern:
        return {
            "status": "pass",
            "found_version": "[dim]n/a[/dim]",
            "note": "Running",
        }

    match = re.search(pattern, raw_output)
    if not match:
        return {
            "status": "fail",
            "found_version": "[dim]parse error[/dim]",
            "note": f"Could not parse version from output",
        }

    found_version = match.group(1)
    minimum = check.get("minimum_version", "0")

    if _version_meets_minimum(found_version, minimum):
        return {
            "status": "pass",
            "found_version": found_version,
            "note": "",
        }
    else:
        return {
            "status": "fail",
            "found_version": f"[yellow]{found_version}[/yellow]",
            "note": f"Upgrade needed (min {minimum})",
        }


def _regenerate_checklist(slug: str, plan: dict) -> None:
    """Re-render the markdown checklist from the updated plan."""
    jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)
    md_template = jinja_env.get_template("checklist.md.j2")

    completed = set(plan.get("progress", {}).get("completed_items", []))
    engineer = plan["engineer"]
    task_categories = plan.get("tasks", {})

    md_output = md_template.render(
        engineer=engineer,
        task_categories=task_categories,
        generated_at=datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        completed_items=completed,
    )

    md_path = ENGINEERS_DIR / f"{slug}.md"
    md_path.write_text(md_output, encoding="utf-8")


if __name__ == "__main__":
    cli()
