#!/usr/bin/env python3
"""Repository hygiene audit for FraudWeave (tracked files, docs links, stale refs, README, paths, root)."""
from __future__ import annotations

import json
import re
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "docs" / "reports" / "repository-audit.json"
OUT_MD = ROOT / "docs" / "reports" / "repository-audit.md"

CATEGORIES = [
    "Essential application source",
    "Development infrastructure",
    "Testing and evaluation",
    "User documentation",
    "Historical documentation",
    "Agent-specific configuration",
    "Generated or unnecessary material",
]

ALLOWED_ROOT_TRACKED = {".gitignore", ".env.example", "docker-compose.yml", "README.md", "PLAN.md"}
ALLOWED_ROOT_ENTRIES = {
    ".git", ".github", ".gitignore", ".env.example", ".opencode", "PLAN.md", "README.md",
    "android", "backend", "corpus", "docker-compose.yml", "docs", "infra", "release",
    "scripts", "website",
}

TEXT_EXT_SKIP = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".apk", ".aab", ".jar", ".dex",
    ".pyc", ".so", ".dll", ".exe", ".zip", ".gz", ".tgz", ".pdf", ".woff", ".woff2",
    ".ttf", ".otf", ".db", ".sqlite",
}


def git_lines(*args: str) -> list[str]:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True)
    text = out.stdout.decode("utf-8", errors="replace")
    return [line for line in text.splitlines() if line.strip()]


def is_text_file(path: Path) -> bool:
    if path.suffix.lower() in TEXT_EXT_SKIP:
        return False
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if b"\x00" in data[:8192]:
        return False
    return True


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def classify(rel: str) -> str:
    p = rel.lower()
    name = Path(rel).name.lower()

    # Agent-specific configuration
    if rel.startswith(".opencode/") or rel in ("AGENTS.md", "CLAUDE.md") or rel.startswith((".claude/", ".cursor/")):
        return "Agent-specific configuration"

    # Historical documentation
    if rel.startswith("docs/archive/"):
        return "Historical documentation"

    # Generated or unnecessary material (unused legacy assets, caches, binaries)
    if rel in {
        "website/assets/screenshots/check.png",
        "website/assets/screenshots/history.png",
        "website/assets/screenshots/history.webp",
    }:
        return "Generated or unnecessary material"
    if p.endswith((".apk", ".aab", ".pyc", ".pyo", ".class", ".dex")):
        return "Generated or unnecessary material"
    parts = Path(rel).parts
    if any(part in ("__pycache__", ".ruff_cache", ".pytest_cache", ".mypy_cache", ".gradle",
                    "node_modules", ".idea", ".vscode") for part in parts):
        return "Generated or unnecessary material"

    # Testing and evaluation
    if rel.startswith((
        "backend/tests/", "backend/eval/", "android/app/src/test/",
        "android/app/src/androidTest/", "android/benchmark/", "android/scripts/",
        "corpus/", "docs/research/", "docs/reports/", "docs/model-cards/",
    )):
        return "Testing and evaluation"
    if rel in {
        "docs/accuracy-evaluation.md", "docs/accuracy-report-w3-4-regression.json",
        "docs/accuracy-report-w3-4.json", "docs/w15-external-eval.json",
        "docs/w15-load-report.json", "docs/w5-acceptance-report.json",
        "docs/restore-drill-report.json", "docs/website-analysis.md",
        "docs/corpus-w21.md", "docs/corpus-w22.md",
    }:
        return "Testing and evaluation"
    if rel.startswith("docs/w26/") and name.endswith(".json"):
        return "Testing and evaluation"

    # User documentation
    if rel in ("README.md", "PLAN.md") or rel.startswith("docs/"):
        return "User documentation"
    if rel in ("release/android/README.md", "release/android/RELEASE_NOTES.md"):
        return "User documentation"

    # Essential application source (Android runtime code and resources)
    if rel.startswith("android/app/src/main/"):
        return "Essential application source"

    # Development infrastructure
    if rel.startswith((".github/", "infra/", "scripts/", "backend/scripts/")):
        return "Development infrastructure"
    if rel in (".gitignore", ".env.example", "docker-compose.yml",
               "backend/Dockerfile", "backend/pyproject.toml", "backend/alembic.ini",
               "release/android/SHA256SUMS.txt", "release/android/signing-cert.sha256"):
        return "Development infrastructure"
    if rel.startswith("android/"):
        return "Development infrastructure"
    if rel in ("backend/data/seed_intel.json",):
        return "Essential application source"
    if rel.startswith("backend/") and not rel.startswith(("backend/app/", "backend/migrations/")):
        return "Development infrastructure"

    # Essential application source
    if rel.startswith(("android/app/src/main/", "backend/app/", "backend/migrations/", "website/")):
        return "Essential application source"

    return "Uncategorized"


def scan_markdown_links(md_rel: str, text: str) -> tuple[int, list[dict], int, list[dict], int]:
    """Return (relative checked, broken, skipped, dir targets, total links)."""
    checked = 0
    broken: list[dict] = []
    skipped = 0
    dir_targets: list[dict] = []
    total = 0
    md_path = ROOT / md_rel
    in_fence = False
    fence_char = ""
    link_re = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+[\"'][^)]*[\"'])?\s*\)")
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            ch = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_char = ch
            elif ch == fence_char:
                in_fence = False
            continue
        if in_fence:
            continue
        # drop inline code spans so example links are not audited
        line_clean = re.sub(r"`[^`]*`", "", line)
        for m in link_re.finditer(line_clean):
            total += 1
            target = m.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1].strip()
            if not target or target.startswith("#"):
                skipped += 1
                continue
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("//"):
                skipped += 1
                continue
            clean = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not clean:
                skipped += 1
                continue
            if clean.startswith("/"):
                candidate = ROOT / clean.lstrip("/")
            else:
                candidate = (md_path.parent / clean).resolve()
            checked += 1
            if candidate.is_dir():
                dir_targets.append({"file": md_rel, "line": lineno, "target": target})
            elif not candidate.is_file():
                broken.append({"file": md_rel, "line": lineno, "target": target})
    return checked, broken, skipped, dir_targets, total


def scan_stale_references(files: list[str], archive_basenames: list[str]) -> list[dict]:
    hits: list[dict] = []
    # Moved prose docs: match basename anywhere in a line, unless the path
    # around the mention includes archive/w0-w22.
    name_patterns = []
    for base in sorted(set(archive_basenames)):
        if base.lower() == "readme.md":
            continue
        name_patterns.append((base, re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(base) + r"(?![A-Za-z0-9_])", re.IGNORECASE)))
    plan_early = re.compile(r"(?<![A-Za-z0-9_-])PLAN-early(?:\.md)?(?![A-Za-z0-9_])", re.IGNORECASE)
    report_pattern = re.compile(
        r"(?:docs/)?reports/w(?:17|18|19|20|21|22)[A-Za-z0-9_.\-]*\.md", re.IGNORECASE)
    for rel in files:
        if not rel.lower().endswith(".md") or rel.startswith("docs/archive/"):
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        text = read_text(path)
        for lineno, line in enumerate(text.splitlines(), 1):
            low_line = line.lower()
            found_spans: list[tuple[int, int, str]] = []
            for base, pat in name_patterns:
                for m in pat.finditer(line):
                    found_spans.append((m.start(), m.end(), m.group(0)))
            for m in plan_early.finditer(line):
                found_spans.append((m.start(), m.end(), m.group(0)))
            for m in report_pattern.finditer(line):
                found_spans.append((m.start(), m.end(), m.group(0)))
            seen = set()
            for start, end, mention in found_spans:
                key = (start, end)
                if key in seen:
                    continue
                seen.add(key)
                before = line[max(0, start - 180):start + end].lower()
                if "archive/w0-w22" in before:
                    continue
                # A same-named active file (for example docs/reports/w18-evaluation-corpus.md)
                # is not a moved document.
                mention_base = mention.replace("\\", "/").split("/")[-1]
                if (ROOT / "docs" / "reports" / mention_base).is_file():
                    continue
                hits.append({
                    "file": rel, "line": lineno, "mention": mention,
                    "snippet": line.strip()[:220],
                })
    return hits


def scan_absolute_windows_paths(files: list[str]) -> list[dict]:
    hits: list[dict] = []
    pat = re.compile(r"(?i)[A-Z]:(?:\\{1,2}|/)(?:404|Users)(?![A-Za-z0-9])")
    for rel in files:
        if rel.startswith("docs/archive/"):
            continue
        path = ROOT / rel
        if not path.is_file() or not is_text_file(path):
            continue
        text = read_text(path)
        for lineno, line in enumerate(text.splitlines(), 1):
            for m in pat.finditer(line):
                ctx_start = max(0, m.start() - 30)
                ctx_end = min(len(line), m.end() + 50)
                hits.append({
                    "file": rel, "line": lineno,
                    "match": m.group(0),
                    "context": line[ctx_start:ctx_end].strip(),
                })
    return hits


def scan_readme() -> dict:
    path = ROOT / "README.md"
    text = read_text(path) if path.is_file() else ""
    milestone = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r"(?i)\bW(?:0|[1-9]|1[0-9]|2[0-8])\b", line):
            milestone.append({"line": lineno, "match": m.group(0), "snippet": line.strip()[:200]})
    tests_passed = []
    test_pat = re.compile(
        r"(?i)\btests?\s+passed\b|\ball\s+tests?\s+pass(?:ed)?\b|\btests?\s+pass(?:ed)?\b|"
        r"\b\d+\s+tests?\s+pass(?:ed)?\b|\bpytest\b[^\n]{0,40}\bpass(?:ed)?\b")
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in test_pat.finditer(line):
            tests_passed.append({"line": lineno, "match": m.group(0), "snippet": line.strip()[:200]})
    return {
        "exists": path.is_file(),
        "bytes": path.stat().st_size if path.is_file() else 0,
        "milestone_matches": milestone,
        "tests_passed_matches": tests_passed,
        "ok": path.is_file() and not milestone and not tests_passed,
    }


def run_audit() -> dict:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tracked = sorted(git_lines("ls-files"))
    total_bytes = 0
    inventory = []
    for rel in tracked:
        p = ROOT / rel
        size = p.stat().st_size if p.is_file() else 0
        cat = classify(rel)
        inventory.append({"path": rel, "category": cat, "bytes": size})
        total_bytes += size
    cat_stats = []
    for cat in CATEGORIES + (["Uncategorized"] if any(i["category"] == "Uncategorized" for i in inventory) else []):
        items = [i for i in inventory if i["category"] == cat]
        cat_stats.append({
            "category": cat,
            "files": len(items),
            "bytes": sum(i["bytes"] for i in items),
            "percent_files": round(len(items) / len(inventory) * 100, 1) if inventory else 0.0,
        })

    issues: list[dict] = []

    def add(sev: str, check: str, message: str, **extra):
        item = {"severity": sev, "check": check, "message": message}
        item.update(extra)
        issues.append(item)

    # Markdown links
    md_files = [f for f in tracked if f.lower().endswith(".md") and (ROOT / f).is_file()]
    md_checked = md_skipped = md_total = 0
    md_broken: list[dict] = []
    md_dirs: list[dict] = []
    for rel in md_files:
        c, b, s, d, t = scan_markdown_links(rel, read_text(ROOT / rel))
        md_checked += c
        md_skipped += s
        md_total += t
        md_broken.extend(b)
        md_dirs.extend(d)
    for b in md_broken:
        add("error", "markdown_links", f"Broken relative markdown link in {b['file']}:{b['line']} -> {b['target']}", **b)
    markdown_checks = {
        "markdown_files": len(md_files),
        "total_links": md_total,
        "relative_checked": md_checked,
        "skipped_external_or_anchor": md_skipped,
        "broken": md_broken,
        "directory_targets": md_dirs,
    }

    # Moved-doc stale references
    archive_dir = ROOT / "docs" / "archive" / "w0-w22"
    archive_basenames = []
    if archive_dir.is_dir():
        archive_basenames = [p.name for p in archive_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".md"]
    stale = scan_stale_references(md_files, archive_basenames)
    for h in stale:
        add("warning", "stale_reference",
            f"Stale reference to moved archive doc in {h['file']}:{h['line']}: {h['mention']}", **h)
    stale_checks = {
        "archive_docs_checked": len(archive_basenames),
        "files_scanned": len([f for f in md_files if not f.startswith("docs/archive/")]),
        "hits": stale,
    }

    # README
    readme = scan_readme()
    if not readme["ok"]:
        if not readme["exists"]:
            add("error", "readme", "README.md is missing")
        for h in readme["milestone_matches"]:
            add("warning", "readme_milestones",
                f"README milestone string at line {h['line']}: {h['match']}", **h)
        for h in readme["tests_passed_matches"]:
            add("warning", "readme_claims",
                f"README test-pass claim at line {h['line']}: {h['match']}", **h)

    # Absolute Windows paths
    abs_hits = scan_absolute_windows_paths(tracked)
    for h in abs_hits:
        add("error", "absolute_paths",
            f"Absolute Windows path in {h['file']}:{h['line']} ({h['match']})", **h)
    abs_checks = {
        "files_scanned": len([f for f in tracked if not f.startswith("docs/archive/") and (ROOT / f).is_file() and is_text_file(ROOT / f)]),
        "hits": abs_hits,
    }

    # Root entries
    root_tracked = sorted(f for f in tracked if "/" not in f)
    unexpected_tracked = sorted(f for f in root_tracked if f not in ALLOWED_ROOT_TRACKED)
    for f in unexpected_tracked:
        add("warning", "root_files", f"Unexpected tracked file in repository root: {f}", file=f)
    working_entries = []
    unexpected_working = []
    ignored_working = []
    for p in sorted(ROOT.iterdir(), key=lambda x: x.name.lower()):
        if p.name == ".git":
            continue
        is_ignored = subprocess.run(["git", "check-ignore", "-q", p.name], cwd=ROOT).returncode == 0
        kind = "dir" if p.is_dir() else "file"
        size = None if p.is_dir() else p.stat().st_size
        entry = {"name": p.name, "kind": kind, "bytes": size, "ignored": is_ignored}
        if p.name not in ALLOWED_ROOT_ENTRIES:
            if is_ignored:
                entry["note"] = "ignored local item"
            else:
                entry["note"] = "unexpected non-ignored entry"
                unexpected_working.append(entry)
                working_entries.append(entry)
            ignored_working.append(entry)
        else:
            working_entries.append(entry)
    root_checks = {
        "tracked_root_files": root_tracked,
        "unexpected_tracked": unexpected_tracked,
        "working_tree_entries": working_entries,
        "unexpected_working_tree_nonignored": unexpected_working,
        "ignored_local_items_at_root": ignored_working,
    }
    for e in ignored_working:
        if e["name"] == "greeting.json":
            add("warning", "root_files",
                "Ignored local file at repository root: greeting.json (3.9 MB; listed in .gitignore under private notes)",
                **e)
        else:
            add("info", "root_files",
                f"Ignored local item at repository root: {e['name']}/ ({e['note']})", **e)

    # License state
    license_files = sorted(p.name for p in ROOT.iterdir()
                           if p.is_file() and re.match(r"(?i)(licen[cs]e|copying|unlicense)", p.name))
    readme_text = read_text(ROOT / "README.md") if (ROOT / "README.md").is_file() else ""
    license_info = {
        "files_present": license_files,
        "exists": bool(license_files),
        "readme_mentions_all_rights_reserved": "all rights reserved" in readme_text.lower(),
        "readme_mentions_no_license": "no open-source license" in readme_text.lower(),
        "status": "No LICENSE file; README documents public source with no open-source license published, all rights reserved."
                  if not license_files else "LICENSE-like file present: " + ", ".join(license_files),
    }
    if not license_info["exists"]:
        add("info", "license", "No LICENSE file present; README documents no open-source license published and all rights reserved.")

    # Summary
    sev_counts = Counter(i["severity"] for i in issues)
    summary = {
        "tracked_files": len(tracked),
        "tracked_bytes": total_bytes,
        "category_count": len(cat_stats),
        "severity_counts": {
            "error": sev_counts.get("error", 0),
            "warning": sev_counts.get("warning", 0),
            "info": sev_counts.get("info", 0),
        },
        "total_issues": len(issues),
        "markdown_relative_links_checked": md_checked,
        "markdown_broken_links": len(md_broken),
        "stale_reference_hits": len(stale),
        "readme_ok": readme["ok"],
        "absolute_windows_path_hits": len(abs_hits),
        "unexpected_tracked_root_files": len(unexpected_tracked),
        "unexpected_nonignored_root_entries": len(unexpected_working),
        "ignored_local_root_items": len(ignored_working),
        "license_file_present": license_info["exists"],
        "uncategorized_files": sum(1 for i in inventory if i["category"] == "Uncategorized"),
    }
    return {
        "generated_at": generated_at,
        "root": str(ROOT),
        "scope": "tracked files from git ls-files at audit time; checks exclude docs/archive for stale refs and absolute paths",
        "summary": summary,
        "categories": cat_stats,
        "inventory": inventory,
        "checks": {
            "markdown_links": markdown_checks,
            "stale_references": stale_checks,
            "readme": readme,
            "absolute_windows_paths": abs_checks,
            "root_files": root_checks,
            "license": license_info,
        },
        "issues": issues,
    }


def render_markdown(data: dict) -> str:
    s = data["summary"]
    c = data["checks"]
    lines = [
        "# FraudWeave Repository Audit",
        "",
        f"Generated: {data['generated_at']} by `scripts/audit_repo.py`.",
        "",
        "Scope: every tracked file from `git ls-files` at run time. Checks for stale moved-doc references and "
        "absolute Windows paths exclude `docs/archive/`; markdown relative links include tracked archive docs.",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Tracked files classified | {s['tracked_files']:,} |",
        f"| Total tracked bytes | {s['tracked_bytes']:,} |",
        f"| Categories | {s['category_count']} |",
        f"| Uncategorized files | {s['uncategorized_files']} |",
        f"| Errors | {s['severity_counts']['error']} |",
        f"| Warnings | {s['severity_counts']['warning']} |",
        f"| Info | {s['severity_counts']['info']} |",
        f"| Markdown relative links checked | {s['markdown_relative_links_checked']} |",
        f"| Broken markdown links | {s['markdown_broken_links']} |",
        f"| Stale moved-doc references | {s['stale_reference_hits']} |",
        f"| README milestone/claim issues | {'none' if s['readme_ok'] else 'yes'} |",
        f"| Absolute Windows path hits (outside archive) | {s['absolute_windows_path_hits']} |",
        f"| Unexpected tracked root files | {s['unexpected_tracked_root_files']} |",
        f"| Unexpected non-ignored root entries | {s['unexpected_nonignored_root_entries']} |",
        f"| Ignored local items at root | {s['ignored_local_root_items']} |",
        f"| LICENSE file present | {'yes' if s['license_file_present'] else 'no'} |",
        "",
        "## Category totals",
        "",
        "| Category | Files | Bytes | % of files |",
        "|---|---:|---:|---:|",
    ]
    for row in data["categories"]:
        lines.append(f"| {row['category']} | {row['files']:,} | {row['bytes']:,} | {row['percent_files']:.1f}% |")
    lines += ["", "## Checks", ""]

    lines += ["### Markdown relative links", "",
              f"- Markdown files scanned: {c['markdown_links']['markdown_files']}; total links found: "
              f"{c['markdown_links']['total_links']}; relative links checked: "
              f"{c['markdown_links']['relative_checked']}; external/anchor links skipped: "
              f"{c['markdown_links']['skipped_external_or_anchor']}.",
              f"- Broken relative links: {len(c['markdown_links']['broken'])}."]
    for b in c["markdown_links"]["broken"]:
        lines.append(f"  - `{b['file']}:{b['line']}` -> `{b['target']}`")
    if c["markdown_links"]["directory_targets"]:
        lines.append(f"- Directory targets (exist, not files): {len(c['markdown_links']['directory_targets'])}.")
        for d in c["markdown_links"]["directory_targets"][:20]:
            lines.append(f"  - `{d['file']}:{d['line']}` -> `{d['target']}`")
    lines.append("")

    lines += ["### Stale references to moved docs", "",
              f"- Archive document names indexed: {c['stale_references']['archive_docs_checked']}; "
              f"active markdown files scanned: {c['stale_references']['files_scanned']}.",
              f"- Stale mentions without an `archive/w0-w22` path: {len(c['stale_references']['hits'])}."]
    for h in c["stale_references"]["hits"]:
        lines.append(f"  - `{h['file']}:{h['line']}` `{h['mention']}`: {h['snippet']}")
    lines.append("")

    r = c["readme"]
    lines += ["### README hygiene", "",
              f"- `README.md` exists: {'yes' if r['exists'] else 'no'} ({r['bytes']:,} bytes).",
              f"- Milestone strings W0-W28 found: {len(r['milestone_matches'])}.",
              f"- 'tests passed' style claims found: {len(r['tests_passed_matches'])}."]
    for h in r["milestone_matches"]:
        lines.append(f"  - line {h['line']}: `{h['match']}`")
    for h in r["tests_passed_matches"]:
        lines.append(f"  - line {h['line']}: `{h['match']}`")
    lines.append("")

    a = c["absolute_windows_paths"]
    lines += ["### Absolute Windows paths outside docs/archive", "",
              f"- Text files scanned: {a['files_scanned']}; hits: {len(a['hits'])}."]
    for h in a["hits"]:
        lines.append(f"  - `{h['file']}:{h['line']}` `{h['match']}` - {h['context']}")
    lines.append("")

    rf = c["root_files"]
    lines += ["### Root directory", "",
              f"- Tracked root files: {', '.join('`' + f + '`' for f in rf['tracked_root_files']) or 'none'}.",
              f"- Unexpected tracked root files: {', '.join(rf['unexpected_tracked']) or 'none'}.",
              f"- Unexpected non-ignored working-tree root entries: "
              f"{', '.join(e['name'] for e in rf['unexpected_working_tree_nonignored']) or 'none'}."]
    if rf["ignored_local_items_at_root"]:
        lines.append("- Ignored local items at root (not tracked, gitignored):")
        for e in rf["ignored_local_items_at_root"]:
            size = f", {e['bytes']:,} bytes" if e.get("bytes") is not None else ""
            lines.append(f"  - `{e['name']}{'/' if e['kind'] == 'dir' else ''}` ({e['note']}{size})")
    lines.append("")

    lic = c["license"]
    lines += ["### License state", "",
              f"- LICENSE-like files in root: {', '.join(lic['files_present']) or 'none'}.",
              f"- README says no open-source license published: {'yes' if lic['readme_mentions_no_license'] else 'no'}; "
              f"mentions all rights reserved: {'yes' if lic['readme_mentions_all_rights_reserved'] else 'no'}.",
              f"- Statement: {lic['status']}",
              "", "## Issues", ""]
    for sev in ("error", "warning", "info"):
        items = [i for i in data["issues"] if i["severity"] == sev]
        lines.append(f"### {sev.capitalize()} ({len(items)})")
        lines.append("")
        if not items:
            lines.append("- none")
        else:
            for it in items:
                lines.append(f"- [{it['check']}] {it['message']}")
        lines.append("")

    lines += ["## Tracked file inventory", "",
              "| Path | Category | Bytes |", "|---|---|---:|"]
    for row in data["inventory"]:
        lines.append(f"| `{row['path']}` | {row['category']} | {row['bytes']:,} |")
    lines.append("")
    return "\n".join(lines)


def main():
    data = run_audit()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(render_markdown(data), encoding="utf-8")
    s = data["summary"]
    print("FraudWeave repository audit")
    print(f"tracked_files={s['tracked_files']} tracked_bytes={s['tracked_bytes']:,} uncategorized={s['uncategorized_files']}")
    for row in data["categories"]:
        print(f"  {row['category']}: {row['files']} files, {row['bytes']:,} bytes")
    print(f"errors={s['severity_counts']['error']} warnings={s['severity_counts']['warning']} info={s['severity_counts']['info']}")
    print(f"md_links_checked={s['markdown_relative_links_checked']} broken={s['markdown_broken_links']} "
          f"stale={s['stale_reference_hits']} readme_ok={s['readme_ok']} abs_paths={s['absolute_windows_path_hits']}")
    print(f"root_tracked_unexpected={s['unexpected_tracked_root_files']} "
          f"root_nonignored_unexpected={s['unexpected_nonignored_root_entries']} "
          f"license_present={s['license_file_present']}")
    print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
