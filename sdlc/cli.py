"""`sdlc` — build the SDLC skill pack for a coding-agent vendor and install it.

    sdlc build   -v claude -v codex            render dist/<vendor>/
    sdlc install -v claude --scope user        build, then install into ~/.claude/skills
    sdlc install -v codex  --scope project     build, then install into ./.agents/skills
    sdlc uninstall -v claude --scope user
    sdlc install -v claude-plugin --scope user --namespace sdlc     a plugin: /sdlc:feature …
    sdlc install -v antigravity-plugin --scope user                  agy plugin: /sdlc:feature …
    sdlc install -v antigravity --scope project --no-skills          + agy's history hook, this repo only
    sdlc status                                what is installed where
    sdlc doctor                                check the installs for this repo, and recommend fixes
    sdlc vendors                               every target and its paths
"""

from __future__ import annotations

import sys
from pathlib import Path

import click

from . import doctor as doctor_mod
from . import installer, render
from .vendors import ALL, DEFAULT_NAMESPACE, VENDORS, get

VENDOR_CHOICE = click.Choice([*VENDORS, "all"])


def _vendors(keys: tuple[str, ...]) -> list:
    if not keys:
        raise click.UsageError("name at least one vendor: -v " + " / -v ".join([*VENDORS, "all"]))
    if "all" in keys:
        keys = (*ALL, *(k for k in keys if k != "all"))
    return [get(k) for k in dict.fromkeys(keys)]


def _ctx(v, prefix: str, namespace: str) -> render.Context:
    try:
        return render.Context(v, prefix, namespace)
    except render.TemplateError as exc:
        raise click.BadParameter(str(exc), param_hint="--namespace") from None


def _root(scope: str, project_dir: Path, home: Path) -> Path:
    return project_dir if scope == "project" else home


def _print_report(report: installer.Report) -> None:
    for line in report.lines:
        click.echo(line)
    for w in report.warnings:
        click.secho(f"  ! {w}", fg="yellow")


vendor_opt = click.option("-v", "--vendor", "vendors", multiple=True, type=VENDOR_CHOICE,
                          help="Target vendor (repeatable). 'all' = " + ", ".join(ALL)
                               + "; the plugins (claude-plugin, antigravity-plugin) are always named explicitly.")
scope_opt = click.option("--scope", type=click.Choice(["user", "project"]), required=True,
                         help="user = your home-directory prefs (every project); project = one repo.")
project_opt = click.option("--project-dir", type=click.Path(file_okay=False, path_type=Path),
                           default=Path("."), show_default=True, help="Project root for --scope project.")
home_opt = click.option("--home", type=click.Path(file_okay=False, path_type=Path),
                        default=Path.home(), show_default=False, help="Home directory for --scope user.")
prefix_opt = click.option("--prefix", default="", metavar="NS",
                          help="Namespace every skill name, e.g. 'sdlc-' → /sdlc-feature.")
namespace_opt = click.option(
    "--namespace", default=DEFAULT_NAMESPACE, show_default=True, metavar="NS",
    help="Plugin targets only (claude-plugin, antigravity-plugin): the plugin name, so skills are /NS:feature. Install several "
         "namespaces side by side to compare them.")
dry_opt = click.option("-n", "--dry-run", is_flag=True, help="Show what would change; write nothing.")
force_opt = click.option("--force", is_flag=True, help="Overwrite locally edited files.")


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(render.version(), prog_name="sdlc")
def cli() -> None:
    """Build and install the johnoscott SDLC skill pack for Claude Code, Codex, Cursor and Antigravity."""


@cli.command()
@vendor_opt
@prefix_opt
@namespace_opt
def build(vendors, prefix, namespace) -> None:
    """Render dist/<vendor>/ from src/."""
    for v in _vendors(vendors):
        out = render.build(_ctx(v, prefix, namespace))
        click.echo(f"built {v.label:<20} → {out.relative_to(render.REPO_ROOT)}")


@cli.command()
@vendor_opt
@scope_opt
@project_opt
@home_opt
@prefix_opt
@namespace_opt
@click.option("--hook/--no-hook", default=None,
              help="Install the Stop hook that logs feature history (default: on for project, off for user).")
@click.option("--own-artefacts/--no-own-artefacts", default=None,
              help="Make the artefacts skill THE way to publish: add a rule to the rules file and deny the "
                   "vendor's own publishing tools (Claude Code). Default: keep what the last install did.")
@click.option("--skills/--no-skills", default=True,
              help="--no-skills installs only the Stop hook (with --hook): e.g. agy's history hook for one "
                   "project, beside the user-scope antigravity-plugin.")
@force_opt
@dry_opt
def install(vendors, scope, project_dir, home, prefix, namespace, hook, own_artefacts, skills, force,
            dry_run) -> None:
    """Build, then install into the vendor's user or project prefs."""
    if hook is None:
        hook = scope == "project"
    root = _root(scope, project_dir, home)
    failed = skipped = 0
    for v in _vendors(vendors):
        ctx = _ctx(v, prefix, namespace)
        render.build(ctx)
        click.secho(f"{v.label} ({scope}) → {v.skills_dir(scope, root.resolve(), ctx.namespace)}"
                    f"{'  [dry run]' if dry_run else ''}", bold=True)
        try:
            report = installer.install(v, scope, root, hook=hook, own_artefacts=own_artefacts, force=force,
                                      dry_run=dry_run, skills=skills)
        except installer.InstallError as exc:
            click.secho(f"  ✗ {exc}", fg="red")
            failed += 1
            continue
        _print_report(report)
        skipped += report.skipped
    if skipped:
        click.secho(f"\n{skipped} file(s) differ from the build and were left alone; --force overwrites.", fg="yellow")
    if not failed and not dry_run:
        click.echo("\nRestart (or reload skills in) the agent so it picks up the new skills.")
    sys.exit(1 if failed else (3 if skipped else 0))


@cli.command()
@vendor_opt
@scope_opt
@project_opt
@home_opt
@namespace_opt
@force_opt
@dry_opt
def uninstall(vendors, scope, project_dir, home, namespace, force, dry_run) -> None:
    """Remove exactly what install put down, and our Stop-hook entry."""
    root = _root(scope, project_dir, home)
    failed = 0
    for v in _vendors(vendors):
        click.secho(f"{v.label} ({scope})", bold=True)
        try:
            _print_report(installer.uninstall(v, scope, root, namespace=namespace if v.plugin else "",
                                              force=force, dry_run=dry_run))
        except installer.InstallError as exc:
            click.secho(f"  ✗ {exc}", fg="red")
            failed += 1
    sys.exit(1 if failed else 0)


@cli.command()
@project_opt
@home_opt
def status(project_dir, home) -> None:
    """Show every install this tool can see, user and project."""
    for v in VENDORS.values():
        for scope, root in (("user", home), ("project", project_dir)):
            if v.plugin and scope == "project":
                continue  # Claude Code loads skills-dir plugins from the home directory only
            for ns in (installer.plugin_namespaces(v, scope, root) or [None]) if v.plugin else [""]:
                line = installer.status(v, scope, root, ns) if ns is not None else None
                where = v.skills_dir(scope, root.resolve(), ns or "<namespace>")
                mark = click.style("●", fg="green") if line else click.style("○", fg="bright_black")
                click.echo(f"{mark} {v.label:<20} {scope:<8} {where}" + (f"\n      {line}" if line else ""))


_MARK = {
    doctor_mod.OK: ("✔", "green"), doctor_mod.INFO: ("·", "bright_black"),
    doctor_mod.WARN: ("!", "yellow"), doctor_mod.ERROR: ("✗", "red"),
}


@cli.command()
@project_opt
@home_opt
@click.option("-q", "--quiet", is_flag=True, help="Show only problems and recommendations.")
def doctor(project_dir, home, quiet) -> None:
    """Check the installs that affect this repo, and recommend fixes. Changes nothing.

    Exit status: 0 healthy (warnings allowed), 1 at least one error.
    """
    report = doctor_mod.diagnose(project_dir, home)
    click.secho(f"sdlc doctor — {project_dir.resolve()}", bold=True)
    for section in ("Installs", "Conflicts", "Repo", "Board", "Tools"):
        rows = [f for f in report.findings if f.section == section
                and not (quiet and f.level in (doctor_mod.OK, doctor_mod.INFO))]
        if not rows:
            continue
        click.secho(f"\n{section}", bold=True)
        for f in rows:
            sym, color = _MARK[f.level]
            click.echo(f"  {click.style(sym, fg=color)} {f.message}")
        if section == "Repo" and not quiet:
            names = [s.name for s in render.load_skills()]
            click.echo(f"  {click.style('✔', fg='green')} skills: {', '.join(names)}")
            for hook, missing in report.readiness.items():
                click.echo(f"  {click.style('!', fg='yellow')} hook {hook}: needs {', '.join(missing)}")

    recs = report.recommendations()
    if recs:
        click.secho("\nRecommendations", bold=True)
        for n, fix in enumerate(recs, 1):
            click.echo(f"  {n}. {fix}")
    errors, warnings = report.errors, report.warnings
    verdict = ("healthy" if not (errors or warnings) else
               f"{errors} error(s), {warnings} warning(s)")
    click.secho(f"\n{verdict}", fg="red" if errors else ("yellow" if warnings else "green"), bold=True)
    sys.exit(1 if errors else 0)


@cli.command("vendors")
def vendors_cmd() -> None:
    """List vendor targets and the paths each scope uses."""
    for v in VENDORS.values():
        if v.plugin:
            click.secho(f"{v.key}  ({v.label}) — invoke as {v.invoke_prefix}<namespace>:<skill>, "
                        f"rules file {v.rules_file}", bold=True)
            click.echo(f"  project  plugin {v.project_skills_dir}/<namespace>/   hook inside the plugin")
            click.echo(f"  user     plugin ~/{v.user_skills_dir}/<namespace>/   hook inside the plugin")
            continue
        click.secho(f"{v.key}  ({v.label}) — invoke as {v.invoke_prefix}<skill>, rules file {v.rules_file}", bold=True)
        click.echo(f"  project  skills {v.project_skills_dir}/   hook {v.project_hook_config}")
        click.echo(f"  user     skills ~/{v.user_skills_dir}/   hook ~/{v.user_hook_config}")


if __name__ == "__main__":  # pragma: no cover
    cli()
