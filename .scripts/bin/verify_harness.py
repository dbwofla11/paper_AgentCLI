#!/usr/bin/env python3
"""Fast structural checks for the local research harness; no network or writes."""
from __future__ import annotations

import argparse
import re
import subprocess
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = [
    ROOT / "docs/Harness-Graph.md",
    ROOT / "docs/Skill-Catalog.md",
    ROOT / "03-Trends/daily/README.md",
    ROOT / "04-Projects/validation/idea-review-persona.md",
    ROOT / "04-Projects/validation/paper-draft-logic-review.md",
    ROOT / ".scripts/bin/research_workflow.py",
    ROOT / ".scripts/bin/paper_record.py",
    ROOT / ".scripts/bin/idea_analysis.py",
    ROOT / ".scripts/bin/graphify_sync.py",
    ROOT / ".scripts/bin/harness_dashboard.py",
    ROOT / ".scripts/bin/harness_skill_guide.py",
    ROOT / ".scripts/bin/research_ui.py",
    ROOT / "100-views/assets/research-ui.css",
    ROOT / ".scripts/docs/research-workflow-map.json",
    ROOT / ".scripts/bin/thought_experiments_html.py",
    ROOT / ".scripts/bin/install_research_harness.py",
    ROOT / ".scripts/bin/research_harness_check.py",
    ROOT / ".scripts/bin/research_todo.py",
    ROOT / ".scripts/docs/paper-record.schema.json",
    ROOT / ".scripts/docs/idea-analysis.schema.json",
    ROOT / ".scripts/docs/research-todo.schema.json",
    ROOT / ".scripts/docs/literature-investigation.schema.json",
    ROOT / "100-views/paper-library.html",
    ROOT / "100-views/harness-dashboard.html",
    ROOT / "100-views/thought-experiments.html",
    ROOT / "04-Projects/validation/critic-output.schema.json",
    ROOT / "04-Projects/validation/personas/method-critic.md",
    ROOT / "04-Projects/validation/personas/repro-critic.md",
    ROOT / "04-Projects/validation/personas/novelty-critic.md",
    ROOT / "00-Inbox/concept-candidate-template.md",
    *(ROOT / f".omp/agents/{name}.md" for name in ("paper-analyst", "paper-verifier", "paper-reader", "idea-critic", "graph-extractor", "paper-searcher", "visual-designer")),
    ROOT / ".omp/config.example.yml",
    ROOT / ".research-harness-agent.example.json",
    ROOT / "04-Projects/thought-experiment-runs/PROGRESS_BACKEND.local.example.md",
    ROOT / ".scripts/bin/wiki.py",
    ROOT / "wiki-index.md",
]
CORE_SKILLS = (
    "paper-search", "paper-review", "review-index", "related-work",
    "paper-relations", "critical-validation", "thought-experiment-runner", "concept-note",
    "daily-digest-loop", "graphify",
    "paper-scheduler", "paper-summary", "keep-list", "paper-favorites",
    "thought-experiment-critique", "math-derivation",
)


def fail(message: str) -> int:
    print(f"FAIL: {message}")
    return 1


def verify() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    for path in REQUIRED:
        if not path.is_file():
            return fail(f"missing {path.relative_to(ROOT)}")
    daily = (ROOT / "03-Trends/daily/README.md").read_text(encoding="utf-8")
    if "03-Trends/daily/" not in daily:
        return fail("daily contract lacks the canonical path rule")
    catalog = (ROOT / "docs/Skill-Catalog.md").read_text(encoding="utf-8")
    if "보기 전용" not in catalog:
        return fail("catalog is not explicitly read-only")
    workflow = ROOT / ".scripts/bin/research_workflow.py"
    paths = json.loads((ROOT / ".scripts/docs/research-workflow-map.json").read_text(encoding="utf-8"))["paths"]
    if len({path["id"] for path in paths}) != len(paths):
        return fail("duplicate workflow path id")
    for path in paths:
        if not path.get("steps"):
            return fail(f"empty workflow path {path['id']}")
        for step in path["steps"]:
            source = f".agents/skills/{step['skill']}/SKILL.md" if step.get("skill") else step.get("source")
            if source and not (ROOT / source).is_file():
                return fail(f"workflow step references a missing source: {source}")
    for skill in CORE_SKILLS:
        if not (ROOT / ".agents/skills" / skill / "SKILL.md").is_file():
            return fail(f"missing installed skill {skill}")
    canonical_skills = ROOT / ".agents/skills"
    skill_sources = [canonical_skills / name for name in CORE_SKILLS]
    agents_text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    forbidden = re.compile(r"Read\(|`Read` 도구|WebSearch|WebFetch|spawn_agent|\.Codex/|CLAUDE\.md|\$[a-z]+(?:-[a-z]+)+|(?:^|[\s(`])/(?:paper|review|related|concept|keep|graphify|daily|thought|critical|math)[a-z-]*", re.MULTILINE)
    for source in skill_sources:
        if source.name not in agents_text:
            return fail(f"AGENTS.md is missing skill {source.name}")
        if source.name != "graphify" and forbidden.search((source / "SKILL.md").read_text(encoding="utf-8")):
            return fail(f"host-specific pattern in {source.name}")
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    for entry in (".omp/config.yml", "*.local.md"):
        if entry not in gitignore:
            return fail(f".gitignore is missing {entry}")
    agent_dir = ROOT / ".omp/agents"
    for agent in sorted(agent_dir.glob("*.md")):
        text = agent.read_text(encoding="utf-8")
        if not re.search(rf"^name:\s*{re.escape(agent.stem)}\s*$", text, re.MULTILINE):
            return fail(f"agent name does not match {agent.name}")
        if re.search(r"^\s*(?:model|thinking-level):", text, re.MULTILINE):
            return fail(f"agent specifies a model or thinking level: {agent.name}")
    critic = (agent_dir / "idea-critic.md").read_text(encoding="utf-8")
    if not re.search(r"^structured:\s*true\s*$", critic, re.MULTILINE):
        return fail("idea-critic must be structured")
    schema = json.loads((ROOT / "04-Projects/validation/critic-output.schema.json").read_text(encoding="utf-8"))
    critic_block = re.search(r"(?ms)^    critic:\s*\n(.*?)(?=^    critique_markdown:)", critic)
    if not critic_block:
        return fail("idea-critic structured critic schema is missing")
    block = critic_block.group(1)
    required_match = re.search(r"(?m)^      required:\s*\[([^\]]*)\]", block)
    if not required_match or [v.strip().strip("\"'") for v in required_match.group(1).split(",")] != schema["required"]:
        return fail("idea-critic required fields differ from critic schema")
    for field, definition in schema["properties"].items():
        line = re.search(rf"(?m)^        {re.escape(field)}:\s*(.*)$", block)
        if not line:
            return fail(f"idea-critic schema is missing {field}")
        for key in ("enum", "pattern"):
            if key not in definition:
                continue
            if key == "enum":
                value = re.search(r"enum:\s*\[([^\]]*)\]", line.group(1))
                actual = [v.strip().strip("\"'") for v in value.group(1).split(",")] if value else None
            else:
                value = re.search(r"pattern:\s*['\"]([^'\"]+)['\"]", line.group(1))
                actual = value.group(1) if value else None
            if actual != definition[key]:
                return fail(f"idea-critic {field} {key} differs from critic schema")
    shared_files = [ROOT / "AGENTS.md"]
    for name in ("CLAUDE.md", "README.md"):
        path = ROOT / name
        if path.exists() or not (ROOT / ".research-harness-manifest.json").is_file():
            shared_files.append(path)
    shared_files += [p for p in (ROOT / "docs").glob("*.md") if not p.name.startswith("lab-meeting")]
    shared_files += list(agent_dir.glob("*.md")) + list((ROOT / ".scripts/bin").glob("*.py"))
    model_ids = ("claude-" + "fable-5-1", "claude-" + "opus-5-5", "gpt-6-" + "astra")
    for path in shared_files:
        if ".example." not in path.name and any(value in path.read_text(encoding="utf-8") for value in model_ids):
            return fail(f"personal model id in {path.relative_to(ROOT)}")
    def skill_connected(alias: Path, source: Path) -> bool:
        if alias.is_symlink():
            return alias.resolve(strict=False) == source.resolve()
        manifest_path = ROOT / ".research-harness-manifest.json"
        if alias.is_dir() and manifest_path.is_file():
            from install_research_harness import digest_tree
            tracked = json.loads(manifest_path.read_text()).get("files", {}).get(alias.relative_to(ROOT).as_posix(), {})
            return tracked.get("kind") == "copy-tree" and digest_tree(alias) == digest_tree(source) == tracked.get("sha256")
        return False
    manifest_path = ROOT / ".research-harness-manifest.json"
    installed_hosts = set(json.loads(manifest_path.read_text(encoding="utf-8")).get("hosts", [])) if manifest_path.is_file() else {"claude", "codex"}
    if "claude" in installed_hosts:
        claude_skills = ROOT / ".claude/skills"
        for source in skill_sources:
            alias = claude_skills / source.name
            if not skill_connected(alias, source):
                return fail(f"Claude skill {source.name} must symlink to .agents/skills")
        for alias in claude_skills.iterdir():
            if alias.name not in {path.name for path in canonical_skills.iterdir() if path.is_dir()}:
                return fail(f"unexpected Claude-only skill {alias.name}; keep shared skills in .agents/skills")
    if "codex" in installed_hosts:
        codex_graphify = ROOT / ".codex/skills/graphify"
        if not skill_connected(codex_graphify, canonical_skills / "graphify"):
            return fail(".codex/skills/graphify must symlink to the canonical .agents skill")
    daily_skill = (ROOT / ".agents/skills/daily-digest-loop/SKILL.md").read_text(encoding="utf-8")
    for required_text in ("multimodal", "09:00 KST", "채팅으로만", "학회"):
        if required_text not in daily_skill:
            return fail(f"daily paper workflow is missing {required_text!r}")
    if "git push origin master" in daily_skill or "시사이슈 3건" in daily_skill:
        return fail("daily paper candidate flow contains legacy digest side effects")
    expected = {
        "upload": "paper-search",
        "collect": "paper-search",
        "daily": "daily-digest-loop",
        "review": "review-index",
        "idea": "critical-validation",
        "experiment": "thought-experiment-runner",
        "visualize": "graphify",
        "study-note": "concept-note",
        "concept-note": "concept-note",
        "derive": "math-derivation",
    }
    for stage in expected:
        result = subprocess.run([sys.executable, str(workflow), stage, "--json"], check=False, capture_output=True, text=True)
        if result.returncode != 0 or f'"next": "{expected[stage]}"' not in result.stdout:
            return fail(f"workflow router failed for {stage}")
    review_skill = (ROOT / ".agents/skills/paper-review/SKILL.md").read_text(encoding="utf-8")
    if "concept-candidates/" not in review_skill or "02-Concepts/" not in review_skill or "graphify_sync.py" not in review_skill:
        return fail("paper review must create Inbox-only concept candidates and sync canonical data to Graphify")
    for required_text in ("diagram-design", "self_check.py"):
        if required_text not in review_skill:
            return fail(f"paper review must draw the method figure with the diagram-design skill (missing {required_text!r})")
    for required_text in ("visual-explainer", "render.mjs"):
        if required_text not in review_skill:
            return fail(f"paper review must render the visual summary with the visual-explainer skill (missing {required_text!r})")
    review_template = (ROOT / "90-Templates/paper/review-template.md").read_text(encoding="utf-8")
    if "```mermaid" in review_template:
        return fail("review template must not contain a Mermaid block; the method figure is a diagram-design SVG")
    template_body = re.sub(r"<!--.*?-->", "", review_template, flags=re.S)
    if not re.search(r"^\*리뷰 작성: .*읽은 범위: .*\*$", template_body, flags=re.M):
        return fail("review template is missing the 읽은 범위 footer")
    critical_skill = (ROOT / ".agents/skills/critical-validation/SKILL.md").read_text(encoding="utf-8")
    for required_text in ("최소 2개", "evidence-bundle-vN", "method-critic.md", "idea_analysis.py"):
        if required_text not in critical_skill:
            return fail(f"critical-validation flow is missing {required_text!r}")
    ignore = (ROOT / ".graphifyignore").read_text(encoding="utf-8")
    for excluded in ("concept-candidates/", "critique-method.md", "analysis.json", "evidence-bundle-v*.json"):
        if excluded not in ignore:
            return fail(f"Graphify does not exclude transient research artifact {excluded}")
    if "!/01-Papers/reviews/**" not in ignore.splitlines():
        return fail("Graphify does not re-include the Git-ignored paper reviews")
    records = sorted((ROOT / "01-Papers/library").glob("*.json"))
    if records:
        validation = subprocess.run(
            [sys.executable, str(ROOT / ".scripts/bin/paper_record.py"), "validate", *map(str, records)],
            check=False,
            capture_output=True,
            text=True,
        )
        if validation.returncode != 0:
            return fail(f"paper JSON validation failed: {validation.stdout}{validation.stderr}")
    wiki = subprocess.run([sys.executable, str(ROOT / ".scripts/bin/wiki.py"), "index", "--check"],
                          cwd=ROOT, check=False, capture_output=True, text=True)
    if wiki.returncode != 0:
        return fail("wiki-index.md is stale or missing; run python3 .scripts/bin/wiki.py index "
                     f"({(wiki.stdout + wiki.stderr).strip()[-500:]})")
    for page, linked in (
        (ROOT / "100-views/paper-library.html", ("harness-dashboard.html", "thought-experiments.html")),
        (ROOT / "100-views/harness-dashboard.html", ("paper-library.html", "thought-experiments.html")),
        (ROOT / "100-views/thought-experiments.html", ("harness-dashboard.html", "paper-library.html")),
    ):
        content = page.read_text(encoding="utf-8")
        for target in linked:
            if target not in content:
                return fail(f"{page.relative_to(ROOT)} is missing navigation to {target}")
    print("PASS: harness structure and workflow routing verified")
    return 0


def main() -> int:
    try:
        return verify()
    except FileNotFoundError as error:
        return fail(f"missing {error.filename}")


if __name__ == "__main__":
    sys.exit(main())
