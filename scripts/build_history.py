#!/usr/bin/env python3
"""Build git history: one commit per date group, dated to last_amended_date.

Uses a temporary GIT_INDEX_FILE so the working tree and current branch are
never touched. Builds the 'law-history' orphan branch by:
1. Reading all converted Markdown files under ca/
2. Grouping by last_amended_date, sorted chronologically
3. Incrementally adding files to a temp index, creating one commit per group
4. Pointing refs/heads/law-history at the final commit
"""

import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CA_DIR = ROOT_DIR / "ca"


def parse_frontmatter(filepath: Path) -> dict:
    """Extract YAML frontmatter fields from a markdown file header only."""
    meta = {}
    try:
        with filepath.open(encoding="utf-8") as f:
            first_line = f.readline()
            if not first_line.startswith("---"):
                return {}
            for line in f:
                if line.startswith("---"):
                    break
                if ":" in line:
                    key, _, value = line.partition(":")
                    value = value.strip().strip('"')
                    meta[key.strip()] = value
    except Exception:
        pass
    return meta


def collect_files() -> list[dict]:
    """Collect all markdown files with their metadata."""
    entries = []
    for md_file in sorted(CA_DIR.rglob("*.md")):
        meta = parse_frontmatter(md_file)
        if not meta.get("title"):
            continue
        rel_path = md_file.relative_to(ROOT_DIR)
        entries.append({
            "path": md_file,
            "rel_path": str(rel_path),
            "meta": meta,
        })
    return entries


def parse_date(date_str: str) -> datetime:
    """Parse a date string like '2025-10-10' to datetime."""
    if not date_str:
        return datetime(2020, 1, 1)
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return datetime(2020, 1, 1)


def build_commit_message(group_entries: list[dict]) -> str:
    """Build a commit message for a group of entries sharing the same date."""
    acts = []
    regs = []
    for e in group_entries:
        meta = e["meta"]
        doc_type = meta.get("type", "Act")
        title = meta.get("title", "Unknown")
        citation = meta.get("citation", "")
        label = f"{title} ({citation})" if citation else title
        if doc_type == "Regulation":
            regs.append(label)
        else:
            acts.append(label)

    lines = []
    date_str = group_entries[0]["meta"].get("last_amended_date", "unknown")
    total = len(group_entries)
    lines.append(f"Add {total} document(s) amended {date_str}")
    lines.append("")
    if acts:
        for a in acts:
            lines.append(f"Act: {a}")
    if regs:
        for r in regs:
            lines.append(f"Regulation: {r}")
    return "\n".join(lines)


def run_git(*args, input_data=None, env=None, check=True):
    """Run a git command in the repo root."""
    cmd = ["git", "-C", str(ROOT_DIR)] + list(args)
    result = subprocess.run(
        cmd, capture_output=True, text=True, input=input_data,
        env=env, check=False,
    )
    if check and result.returncode != 0:
        print(f"  git error: {' '.join(args)}", file=sys.stderr)
        print(f"  stderr: {result.stderr}", file=sys.stderr)
        raise subprocess.CalledProcessError(result.returncode, cmd)
    return result


def main():
    if not CA_DIR.exists():
        print(f"ERROR: {CA_DIR} not found. Run scripts/convert.py first.",
              file=sys.stderr)
        sys.exit(1)

    entries = collect_files()
    if not entries:
        print("No markdown files found under ca/.", file=sys.stderr)
        sys.exit(1)

    # Sort all entries by last_amended_date (oldest first)
    entries.sort(key=lambda e: parse_date(e["meta"].get("last_amended_date", "")))

    # Group entries by date for batch commits
    date_groups = defaultdict(list)
    for e in entries:
        d = e["meta"].get("last_amended_date", "2020-01-01")
        date_groups[d].append(e)

    sorted_dates = sorted(date_groups.keys(), key=lambda d: parse_date(d))
    total_commits = len(sorted_dates)
    print(f"Building history for {len(entries)} documents in {total_commits} commits ...")

    # Use a temporary index file so we don't touch the real index/working tree
    # We must delete the file first — git expects either a non-existent file
    # (which it will create) or a valid index. An empty file is corrupt.
    tmp_fd, tmp_index_path = tempfile.mkstemp(
        prefix="legalize-ca-index-", suffix=".idx"
    )
    os.close(tmp_fd)
    os.unlink(tmp_index_path)  # git will create it fresh on first use

    try:
        base_env = os.environ.copy()
        base_env["GIT_INDEX_FILE"] = tmp_index_path

        parent_sha = None
        doc_counter = 0

        for ci, date_str in enumerate(sorted_dates, 1):
            group = date_groups[date_str]
            doc_counter += len(group)
            date = parse_date(date_str)
            date_iso = date.strftime("%Y-%m-%dT12:00:00")

            # Add files to the temporary index using plumbing
            for entry in group:
                # Hash the file content into the object store
                blob_result = run_git("hash-object", "-w", str(entry["path"]))
                blob_sha = blob_result.stdout.strip()
                # Add to the temp index with the relative path
                run_git(
                    "update-index", "--add",
                    "--cacheinfo", f"100644,{blob_sha},{entry['rel_path']}",
                    env=base_env,
                )

            # Write tree from the temp index
            tree_result = run_git("write-tree", env=base_env)
            tree_sha = tree_result.stdout.strip()

            # Build commit
            commit_msg = build_commit_message(group)
            commit_env = base_env.copy()
            commit_env["GIT_AUTHOR_DATE"] = date_iso
            commit_env["GIT_COMMITTER_DATE"] = date_iso
            commit_env["GIT_AUTHOR_NAME"] = "legalize-ca"
            commit_env["GIT_AUTHOR_EMAIL"] = "legalize-ca@users.noreply.github.com"
            commit_env["GIT_COMMITTER_NAME"] = "legalize-ca"
            commit_env["GIT_COMMITTER_EMAIL"] = "legalize-ca@users.noreply.github.com"

            commit_args = ["commit-tree", tree_sha, "-m", commit_msg]
            if parent_sha:
                commit_args.extend(["-p", parent_sha])

            result = run_git(*commit_args, env=commit_env)
            parent_sha = result.stdout.strip()

            summary = (f"{len(group)} doc(s)" if len(group) > 1
                       else group[0]["meta"].get("title", "?"))
            print(f"  [{ci}/{total_commits}] {date_str}: {summary} "
                  f"({doc_counter}/{len(entries)} total)")

    finally:
        # Clean up temp index
        try:
            os.unlink(tmp_index_path)
        except OSError:
            pass

    # Point the law-history branch at the final commit
    if parent_sha:
        run_git("update-ref", "refs/heads/law-history", parent_sha)
        print(f"\nDone. Created {total_commits} commits "
              f"({len(entries)} documents) on 'law-history' branch.")
        print("Use 'git log --oneline law-history' to see the history.")
    else:
        print("No commits created.", file=sys.stderr)


if __name__ == "__main__":
    main()
