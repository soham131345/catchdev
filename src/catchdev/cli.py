"""CatchDev command line: differential verification plus the v0.1 compatibility path."""
from __future__ import annotations

import difflib
import json
import os
import sys
from pathlib import Path

import click

from . import __version__, depcheck, differ, mapper
from . import report as legacy_report
from . import runner as legacy_runner
from .adapters import CAPABILITIES
from .config import ConfigError, load_config, ordered_checks
from .engine import Engine
from .evidence import EvidenceError, read_evidence, replay_policy, write_evidence
from .gitops import GitError
from .output import explain_text, print_evidence, write_markdown

EXIT_PASS = 0
EXIT_POLICY = 1
EXIT_ERROR = 2
EXIT_UNKNOWN = 3
EXIT_EXCEPTION = 4


def _utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


@click.group(invoke_without_command=True, context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "--version", prog_name="catch")
@click.option("--staged", is_flag=True, default=False, help="Legacy: check staged changes (default).")
@click.option("--commit", default=None, help="Legacy: check changes since a specific commit.")
@click.option("--all-tests", is_flag=True, default=False, help="Legacy: run all tests, not just affected ones.")
@click.option("--skip-deps", is_flag=True, default=False, help="Legacy: skip dependency checking.")
@click.option("--fail-on-suspicious", is_flag=True, default=False, help="Legacy: block suspicious dependencies.")
@click.option("--output", default=None, metavar="FILE", help="Legacy: also write Markdown to FILE.")
@click.pass_context
def main(ctx: click.Context, staged: bool, commit: str | None, all_tests: bool,
         skip_deps: bool, fail_on_suspicious: bool, output: str | None) -> None:
    """Run base and current; show exactly which checks your change broke."""
    _utf8()
    if ctx.invoked_subcommand is not None:
        return
    ctx.exit(_legacy(staged, commit, all_tests, skip_deps, fail_on_suspicious, output))


def _legacy(staged: bool, commit: str | None, all_tests: bool, skip_deps: bool,
            fail_on_suspicious: bool, output: str | None) -> int:
    base_ref_env = os.environ.get("GITHUB_BASE_REF")
    if commit is None and base_ref_env and not staged:
        commit = f"origin/{base_ref_env}"
    try:
        diff = differ.get_diff(staged=staged or not commit, commit=commit)
    except differ.GitError as exc:
        legacy_report.err_console.print(f"✗ {exc}", style="red", markup=False)
        return EXIT_ERROR
    if not diff.files:
        legacy_report.console.print("[green]✓ no changes detected[/green]")
        return EXIT_PASS
    affected = mapper.find_affected_tests(diff)
    results = legacy_runner.run_tests(affected, all_tests=all_tests, base_ref=commit or "HEAD")
    dep_risks = [] if skip_deps else depcheck.check_dependencies(diff.new_dependencies)
    legacy_report.print_report(diff, affected, results, dep_risks, fail_on_suspicious)
    if output:
        Path(output).write_text(legacy_report.render_markdown(diff, affected, results, dep_risks,
                                fail_on_suspicious=fail_on_suspicious), encoding="utf-8")
    return legacy_report.get_exit_code(results, dep_risks, fail_on_suspicious)


@main.command()
@click.option("--base", default=None, help="Base ref; defaults to run.base in .catchdev.toml.")
@click.option("--config", "config_path", default=".catchdev.toml", type=click.Path(), help="Manifest path.")
@click.option("--repo", default=".", type=click.Path(file_okay=False), help="Repository to verify.")
@click.option("--quick", is_flag=True, help="Optional affected-pytest selection; falls back to full suite when unsafe.")
@click.option("--deps/--no-deps", "dependencies", default=None, help="Run the optional PyPI dependency plugin.")
@click.option("--fail-on-suspicious", is_flag=True, help="Treat suspicious dependency observations as policy failures.")
@click.option("--redact-logs", is_flag=True, help="Redact values of declared environment variables in saved logs.")
@click.option("--output-json", default="catch-evidence.json", type=click.Path(), help="Evidence JSON path; empty disables.")
@click.option("--output-md", default="catch-report.md", type=click.Path(), help="Markdown report path; empty disables.")
@click.option("--artifact-dir", default=".catchdev", type=click.Path(), help="Local raw-log and parsed-report directory.")
def verify(base: str | None, config_path: str, repo: str, quick: bool,
           dependencies: bool | None, fail_on_suspicious: bool, redact_logs: bool, output_json: str,
           output_md: str, artifact_dir: str) -> None:
    """Execute configured checks against base and current snapshots."""
    try:
        resolved_config = Path(config_path)
        if not resolved_config.is_absolute():
            resolved_config = Path(repo) / resolved_config
        # Preserve the special missing-default behavior while supporting --repo.
        if not resolved_config.exists() and config_path == ".catchdev.toml":
            from .config import Config
            config = Config(source=str(resolved_config))
        else:
            config = load_config(resolved_config)
        if fail_on_suspicious:
            config.fail_on_suspicious = True
        evidence = Engine(repo, artifact_dir, redact_logs, quick).verify(config, base, dependencies)
        if output_json:
            write_evidence(evidence, output_json)
        if output_md:
            write_markdown(evidence, output_md)
        print_evidence(evidence)
        raise click.exceptions.Exit(evidence.exit_code)
    except (ConfigError, GitError, EvidenceError, OSError) as exc:
        legacy_report.err_console.print("CatchDev could not verify: " + str(exc), style="red", markup=False)
        raise click.exceptions.Exit(EXIT_ERROR) from exc


@main.command("list-checks")
@click.option("--config", "config_path", default=".catchdev.toml", type=click.Path())
def list_checks(config_path: str) -> None:
    """List checks in execution order with their adapter capabilities."""
    try:
        config = load_config(config_path)
        for check in ordered_checks(config.checks):
            capabilities = CAPABILITIES[check.runner]
            differential = check.mode == "differential"
            click.echo(f"{check.check_id}\t{check.runner}\t{check.mode}\t"
                       f"timeout={check.timeout}s\tretries={check.retries}\t"
                       f"compare={'yes' if differential else 'no'}\t"
                       f"needs={','.join(check.needs) or '-'}\n  {check.command}")
        if config.dependency_check:
            click.echo("dependencies\tPyPI plugin\tcustom-differential")
        if not config.checks and not config.dependency_check:
            click.echo("No checks configured.")
    except ConfigError as exc:
        raise click.ClickException(str(exc)) from exc


@main.command()
@click.argument("evidence_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--skip-digest", is_flag=True, help="Check schema without verifying the content digest.")
def validate(evidence_file: str, skip_digest: bool) -> None:
    """Validate evidence structure and content integrity without running code."""
    try:
        read_evidence(evidence_file, verify_digest=not skip_digest)
        click.echo(f"VALID: {evidence_file}")
    except EvidenceError as exc:
        raise click.ClickException(str(exc)) from exc


@main.command()
@click.argument("evidence_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--ai", "use_ai", is_flag=True, help="Preview: add schema-validated advisory explanation.")
@click.option("--provider", default="ollama", type=click.Choice(["gemini", "ollama", "anthropic", "openai", "openai-compatible"]))
@click.option("--model", default=None)
@click.option("--base-url", default=None)
@click.option("--allow-external", is_flag=True, help="Allow redacted evidence context to leave this machine.")
def explain(evidence_file: str, use_ai: bool, provider: str, model: str | None,
            base_url: str | None, allow_external: bool) -> None:
    """Explain deterministic evidence, optionally with cited AI advisory hypotheses."""
    try:
        data = read_evidence(evidence_file)
        click.echo(explain_text(data), nl=False)
        if use_ai:
            from .ai.service import generate
            from .ai.artifacts import write_artifact
            config_file = Path(".catchdev.toml")
            allowed = allow_external or (config_file.is_file() and load_config(config_file).ai_allow_external)
            request, response, counts = generate("explain", data, provider, model, base_url, allowed)
            write_artifact(".catchdev/ai/explanation.json", "catchdev.ai.explanation-artifact.v0", data, request, response, counts)
            click.echo("\nAI ADVISORY. These hypotheses cannot change the deterministic verdict.")
            click.echo(json.dumps(response.parsed_json, indent=2))
    except EvidenceError as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:
        from .ai.contracts import AIError
        if isinstance(exc, AIError):
            click.echo(f"AI assistance unavailable: {exc}. Deterministic verdict unchanged.", err=True)
            raise click.ClickException(str(exc)) from exc
        raise


@main.command()
@click.argument("evidence_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--policy", "policy_file", type=click.Path(exists=True, dir_okay=False), default=None,
              help="Optional TOML or JSON replacement policy.")
@click.option("--exception-store", default=None, type=click.Path(), help="Optional SQLite store supplying active exceptions.")
def replay(evidence_file: str, policy_file: str | None, exception_store: str | None) -> None:
    """Offline policy replay; never executes commands from the evidence file."""
    try:
        decision = replay_policy(read_evidence(evidence_file), policy_file, exception_store)
        click.echo(json.dumps(decision, indent=2, sort_keys=True))
        raise click.exceptions.Exit(decision["exit_code"])
    except (EvidenceError, OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc


@main.command("init")
@click.option("--force", is_flag=True, help="Replace an existing .catchdev.toml.")
@click.option("--ai", "use_ai", is_flag=True, help="Preview: propose configuration using discovered manifests.")
@click.option("--provider", default="ollama", type=click.Choice(["gemini", "ollama", "anthropic", "openai", "openai-compatible"]))
@click.option("--model", default=None)
@click.option("--base-url", default=None)
@click.option("--allow-external", is_flag=True)
def init_config(force: bool, use_ai: bool, provider: str, model: str | None,
                base_url: str | None, allow_external: bool) -> None:
    """Create a safe starter or review an AI-proposed manifest before writing."""
    destination = Path(".catchdev.toml")
    if use_ai:
        from .ai.service import discover, generate
        from .ai.contracts import AIError
        pseudo = {"run_id": "init", "evidence_digest": "", "repository": {}, "revisions": {},
                  "policy": {}, "checks": [], "discovery": discover()}
        try:
            request, response, counts = generate("init", pseudo, provider, model, base_url, allow_external)
            lines = ["version = 1", "", "[run]", 'base = "origin/main"', ""]
            for check in response.parsed_json["checks"]:
                lines += [f"[checks.{check['id']}]", f"runner = {json.dumps(check['runner'])}",
                          f"command = {json.dumps(check['command'])}",
                          f"report = {json.dumps(check.get('report', ''))}", ""]
            lines += ["[policy]", 'allow = ["PASS", "PRE_EXISTING", "RESOLVED", "NOT_APPLICABLE"]', ""]
            proposed = "\n".join(lines)
            current = destination.read_text(encoding="utf-8") if destination.exists() else ""
            click.echo("".join(difflib.unified_diff(current.splitlines(True), proposed.splitlines(True), fromfile="current", tofile="proposed")))
            if destination.exists() and not force:
                raise click.ClickException("Existing configuration requires --force after reviewing the diff")
            if not click.confirm("Write this proposed configuration? Generated commands have not been executed"):
                click.echo("Not written.")
                return
            destination.write_text(proposed, encoding="utf-8")
            click.echo("Configuration written after approval. Review commands before catch verify.")
            return
        except AIError as exc:
            raise click.ClickException(f"AI configuration unavailable: {exc}") from exc
    if destination.exists() and not force:
        raise click.ClickException(".catchdev.toml already exists; use --force to replace it")
    destination.write_text('''version = 1

[run]
base = "origin/main"
dependencies = "revision-deps"
# install = "uv sync --frozen"
# env = ["DATABASE_URL"]

[checks.unit]
runner = "junit"
command = "python -m pytest -q --junitxml=catch-unit.xml"
report = "catch-unit.xml"
timeout = 600
retries = 1

[policy]
allow = ["PASS", "PRE_EXISTING", "RESOLVED", "NOT_APPLICABLE"]
''', encoding="utf-8")
    click.echo("Created .catchdev.toml. Run: catch verify --base HEAD~1")


from .v3cli import register as _register_v3
_register_v3(main)

if __name__ == "__main__":
    main()
