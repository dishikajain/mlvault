"""
MLVault CLI v2.0 — built with Click + Rich.

Commands
--------
  init        Initialise a new vault
  commit      Snapshot a dataset
  checkout    Restore a snapshot
  history     List all versions of a dataset
  diff        Compare two versions (row-level for CSV files)
  datasets    List all datasets
  delete      Delete a version or entire dataset
  info        Show details of a single version
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box

from ..core.registry import Registry

console = Console()

VAULT_ENV    = "MLVAULT_ROOT"
DEFAULT_ROOT = str(Path.home() / ".mlvault")


def _get_registry(vault: Optional[str]) -> Registry:
    root = vault or os.environ.get(VAULT_ENV, DEFAULT_ROOT)
    return Registry(root)


def _abort(msg: str) -> None:
    console.print(f"[bold red]Error:[/bold red] {msg}")
    sys.exit(1)


# ──────────────────────────────────────────────────────────────────────────────
#  CLI group
# ──────────────────────────────────────────────────────────────────────────────

@click.group()
@click.version_option("2.0.0", prog_name="mlvault")
def cli():
    """MLVault v2.0 — Data Versioning Tool for Machine Learning datasets."""


# ──────────────────────────────────────────────────────────────────────────────
#  init
# ──────────────────────────────────────────────────────────────────────────────

@cli.command()
@click.option("--vault", "-v", default=None, help="Path to vault root directory.")
def init(vault):
    """Initialise a new MLVault repository."""
    root = vault or os.environ.get(VAULT_ENV, DEFAULT_ROOT)
    Registry(root)
    console.print(f"[green]✓[/green] Vault initialised at [bold]{root}[/bold]")


# ──────────────────────────────────────────────────────────────────────────────
#  commit
# ──────────────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("dataset_name")
@click.argument("data_path")
@click.option("--tag",      "-t", required=True, help="Short label for this version.")
@click.option("--message",  "-m", default="",    help="Commit message.")
@click.option("--author",   "-a", default="unknown", help="Author name.")
@click.option("--metadata",       default=None,  help="JSON string of extra metadata.")
@click.option("--vault",    "-v", default=None,  help="Path to vault root directory.")
def commit(dataset_name, data_path, tag, message, author, metadata, vault):
    """Snapshot DATA_PATH as a new version of DATASET_NAME."""
    registry = _get_registry(vault)
    meta = None
    if metadata:
        try:
            meta = json.loads(metadata)
        except json.JSONDecodeError:
            _abort("--metadata must be a valid JSON string.")
    try:
        version = registry.commit(dataset_name, data_path, tag, message, author, meta)
    except (FileNotFoundError, ValueError) as exc:
        _abort(str(exc))

    console.print(
        f"[green]✓[/green] Committed [bold]{dataset_name}[/bold] "
        f"[cyan]{version.short_id}[/cyan]  tag=[yellow]{tag}[/yellow]  "
        f"{version.num_files} file(s)  {version.size_human}"
    )


# ──────────────────────────────────────────────────────────────────────────────
#  checkout
# ──────────────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("dataset_name")
@click.argument("tag_or_id")
@click.argument("dest_path")
@click.option("--vault", "-v", default=None, help="Path to vault root directory.")
def checkout(dataset_name, tag_or_id, dest_path, vault):
    """Restore a snapshot of DATASET_NAME identified by TAG_OR_ID to DEST_PATH."""
    registry = _get_registry(vault)
    try:
        version = registry.checkout(dataset_name, tag_or_id, dest_path)
    except (KeyError, FileNotFoundError) as exc:
        _abort(str(exc))
    console.print(
        f"[green]✓[/green] Checked out [bold]{dataset_name}[/bold] "
        f"tag=[yellow]{version.tag}[/yellow] → [bold]{dest_path}[/bold]"
    )


# ──────────────────────────────────────────────────────────────────────────────
#  history
# ──────────────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("dataset_name")
@click.option("--vault", "-v", default=None, help="Path to vault root directory.")
def history(dataset_name, vault):
    """Show all committed versions of DATASET_NAME."""
    registry = _get_registry(vault)
    versions = registry.history(dataset_name)

    if not versions:
        console.print(f"No versions found for dataset [bold]{dataset_name}[/bold].")
        return

    table = Table(
        title=f"📦  History — {dataset_name}",
        box=box.ROUNDED,
        header_style="bold magenta",
        show_lines=True,
    )
    table.add_column("Short ID",  style="cyan",   no_wrap=True)
    table.add_column("Tag",       style="yellow")
    table.add_column("Created",   style="green")
    table.add_column("Files",     justify="right")
    table.add_column("Size")
    table.add_column("Author")
    table.add_column("Message")

    for v in reversed(versions):
        size_val = v.size_bytes
        for unit in ("B", "KB", "MB", "GB"):
            if size_val < 1024:
                size_str = f"{size_val:.1f} {unit}"
                break
            size_val /= 1024
        else:
            size_str = f"{size_val:.1f} TB"

        table.add_row(
            v.short_id,
            v.tag,
            v.created_at[:19].replace("T", " "),
            str(v.num_files),
            size_str,
            v.author,
            v.message or "—",
        )
    console.print(table)


# ──────────────────────────────────────────────────────────────────────────────
#  diff  (upgraded — row-level CSV output)
# ──────────────────────────────────────────────────────────────────────────────

def _fmt_row(row: dict, max_cols: int = 6) -> str:
    """Format a row dict as a readable string, capping at max_cols columns."""
    items = list(row.items())[:max_cols]
    parts = [f"{k}={v!r}" for k, v in items]
    suffix = f" … +{len(row) - max_cols} more" if len(row) > max_cols else ""
    return "  ".join(parts) + suffix


@cli.command()
@click.argument("dataset_name")
@click.argument("tag_a")
@click.argument("tag_b")
@click.option("--vault",     "-v", default=None,  help="Path to vault root directory.")
@click.option("--max-rows",  "-n", default=20,    help="Max changed rows to display per file.", show_default=True)
@click.option("--no-detail", is_flag=True,        help="Skip row-level detail, show summary only.")
def diff(dataset_name, tag_a, tag_b, vault, max_rows, no_detail):
    """Compare two versions TAG_A and TAG_B of DATASET_NAME.

    For CSV files, shows exact rows and columns that changed.
    Use --no-detail for a quick summary only.
    """
    registry = _get_registry(vault)
    try:
        result = registry.diff(dataset_name, tag_a, tag_b)
    except KeyError as exc:
        _abort(str(exc))

    va, vb = result["version_a"], result["version_b"]

    # ── Header panel ──────────────────────────────────────────────────────
    size_diff = result["size_diff_bytes"]
    sign      = "+" if size_diff >= 0 else ""
    header    = (
        f"[bold]Dataset:[/bold] {dataset_name}\n"
        f"[bold]From:[/bold]    [cyan]{va['id']}[/cyan] ([yellow]{va['tag']}[/yellow])\n"
        f"[bold]To:[/bold]      [cyan]{vb['id']}[/cyan] ([yellow]{vb['tag']}[/yellow])\n"
        f"[bold]Size Δ:[/bold]  {sign}{size_diff:,} bytes   "
        f"[bold]Unchanged files:[/bold] {result['unchanged_count']}"
    )
    console.print(Panel(header, title="🔍  MLVault Diff", border_style="blue"))

    # ── File-level summary ────────────────────────────────────────────────
    if result["added"]:
        for p in result["added"]:
            console.print(f"  [green]+ NEW   {p}[/green]")
    if result["removed"]:
        for p in result["removed"]:
            console.print(f"  [red]- DEL   {p}[/red]")
    if result["modified"]:
        for p in result["modified"]:
            label = "[cyan]~ MOD[/cyan]"
            cd    = result["csv_diffs"].get(p)
            note  = f"  ({cd['summary']})" if cd else ""
            console.print(f"  {label}   {p}{note}")

    if not result["added"] and not result["removed"] and not result["modified"]:
        console.print("  [dim]No file-level changes detected.[/dim]")
        return

    # ── Row-level CSV detail ──────────────────────────────────────────────
    if no_detail or not result["csv_diffs"]:
        console.print()
        return

    for filename, cd in result["csv_diffs"].items():
        console.print()
        console.print(Panel(
            f"[bold]{filename}[/bold]  —  {cd['summary']}\n"
            f"Rows: [cyan]{cd['total_rows_a']}[/cyan] → [cyan]{cd['total_rows_b']}[/cyan]   "
            f"Unchanged: [dim]{cd['rows_unchanged_count']}[/dim]",
            title="📄  CSV Row-Level Diff",
            border_style="cyan",
        ))

        # Column changes
        if cd["columns_added"]:
            console.print(f"  [green]Columns added  :[/green] {', '.join(cd['columns_added'])}")
        if cd["columns_removed"]:
            console.print(f"  [red]Columns removed:[/red] {', '.join(cd['columns_removed'])}")

        # Added rows
        if cd["rows_added"]:
            console.print(f"\n  [green bold]▶  {len(cd['rows_added'])} row(s) ADDED:[/green bold]")
            for row in cd["rows_added"][:max_rows]:
                console.print(f"    [green]+  {_fmt_row(row)}[/green]")
            if len(cd["rows_added"]) > max_rows:
                console.print(f"    [dim]… and {len(cd['rows_added']) - max_rows} more added rows[/dim]")

        # Removed rows
        if cd["rows_removed"]:
            console.print(f"\n  [red bold]▶  {len(cd['rows_removed'])} row(s) REMOVED:[/red bold]")
            for row in cd["rows_removed"][:max_rows]:
                console.print(f"    [red]-  {_fmt_row(row)}[/red]")
            if len(cd["rows_removed"]) > max_rows:
                console.print(f"    [dim]… and {len(cd['rows_removed']) - max_rows} more removed rows[/dim]")

        # Modified rows — show each changed column
        if cd["rows_modified"]:
            console.print(f"\n  [yellow bold]▶  {len(cd['rows_modified'])} row(s) MODIFIED:[/yellow bold]")
            shown = 0
            for entry in cd["rows_modified"]:
                if shown >= max_rows:
                    remaining = len(cd["rows_modified"]) - shown
                    console.print(f"    [dim]… and {remaining} more modified rows[/dim]")
                    break
                console.print(f"    [yellow]~  Row ID = {entry['row_id']}[/yellow]")
                for chg in entry["column_changes"]:
                    console.print(
                        f"       [dim]column[/dim] [bold]{chg['column']}[/bold]"
                        f"  [red]{chg['old']!r}[/red] → [green]{chg['new']!r}[/green]"
                    )
                shown += 1

    console.print()


# ──────────────────────────────────────────────────────────────────────────────
#  datasets
# ──────────────────────────────────────────────────────────────────────────────

@cli.command(name="datasets")
@click.option("--vault", "-v", default=None, help="Path to vault root directory.")
def list_datasets(vault):
    """List all datasets in the vault."""
    registry = _get_registry(vault)
    names = registry.list_datasets()
    if not names:
        console.print("No datasets found.")
        return

    table = Table(title="📦  Datasets", box=box.SIMPLE_HEAVY, header_style="bold magenta")
    table.add_column("Name",     style="bold")
    table.add_column("Versions", justify="right")

    for name in names:
        count = len(registry.history(name))
        table.add_row(name, str(count))
    console.print(table)


# ──────────────────────────────────────────────────────────────────────────────
#  info
# ──────────────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("dataset_name")
@click.argument("tag_or_id")
@click.option("--vault", "-v", default=None, help="Path to vault root directory.")
def info(dataset_name, tag_or_id, vault):
    """Show detailed information about a single version."""
    registry = _get_registry(vault)
    try:
        version = registry.dataset(dataset_name).get_version(tag_or_id)
    except KeyError as exc:
        _abort(str(exc))

    console.print(Panel(
        f"[bold]Dataset  :[/bold] {version.dataset_name}\n"
        f"[bold]Tag      :[/bold] [yellow]{version.tag}[/yellow]\n"
        f"[bold]Full ID  :[/bold] [cyan]{version.version_id}[/cyan]\n"
        f"[bold]Created  :[/bold] {version.created_at}\n"
        f"[bold]Author   :[/bold] {version.author}\n"
        f"[bold]Message  :[/bold] {version.message or '—'}\n"
        f"[bold]Files    :[/bold] {version.num_files}\n"
        f"[bold]Size     :[/bold] {version.size_human}\n"
        f"[bold]Hash     :[/bold] {version.file_hash[:24]}…",
        title=f"ℹ️  Version  {version.short_id}",
        border_style="magenta",
    ))

    if version.metadata:
        console.print(f"[bold]Metadata :[/bold] {json.dumps(version.metadata, indent=2)}")

    if version.files:
        table = Table(box=box.MINIMAL, header_style="bold dim", show_header=True)
        table.add_column("File path")
        table.add_column("SHA-256 (preview)", style="dim")
        for f in version.files[:25]:
            table.add_row(f["path"], f["hash"][:16] + "…")
        if len(version.files) > 25:
            table.add_row(f"… and {len(version.files) - 25} more", "")
        console.print(table)


# ──────────────────────────────────────────────────────────────────────────────
#  delete
# ──────────────────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("dataset_name")
@click.option("--tag",  "-t",  default=None,  help="Tag (or short ID) of the version to delete.")
@click.option("--all",  "delete_all", is_flag=True, help="Delete the entire dataset.")
@click.option("--yes",  "-y",  is_flag=True,  help="Skip confirmation prompt.")
@click.option("--vault", "-v", default=None,  help="Path to vault root directory.")
def delete(dataset_name, tag, delete_all, yes, vault):
    """Delete a version or an entire dataset."""
    registry = _get_registry(vault)

    if delete_all:
        if not yes:
            click.confirm(f"Delete ALL versions of '{dataset_name}'?", abort=True)
        registry.delete_dataset(dataset_name)
        console.print(f"[red]✗[/red] Dataset [bold]{dataset_name}[/bold] deleted.")
    elif tag:
        if not yes:
            click.confirm(f"Delete version '{tag}' of '{dataset_name}'?", abort=True)
        try:
            registry.dataset(dataset_name).delete_version(tag)
        except KeyError as exc:
            _abort(str(exc))
        console.print(
            f"[red]✗[/red] Version [yellow]{tag}[/yellow] of "
            f"[bold]{dataset_name}[/bold] deleted."
        )
    else:
        _abort("Provide --tag <tag> to delete a version, or --all to delete the dataset.")


# ──────────────────────────────────────────────────────────────────────────────
#  Entry point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    cli()


if __name__ == "__main__":
    main()
