#!/usr/bin/env python3
"""公開リポジトリとしての安全境界を静的に検証する。"""
from pathlib import Path
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]

required_files = [
    ROOT / "AGENTS.md",
    ROOT / "LICENSE",
    ROOT / "SECURITY.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "web/wrangler.example.jsonc",
]
for path in required_files:
    assert path.exists(), f"公開用ファイルがありません: {path.relative_to(ROOT)}"

tracked = set(
    subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
)
for path in required_files:
    assert path.relative_to(ROOT).as_posix() in tracked, f"公開用ファイルが未追跡です: {path.relative_to(ROOT)}"
assert "web/wrangler.jsonc" not in tracked, "実デプロイ設定を追跡しないでください"
assert "web/wrangler.example.jsonc" in tracked, "公開用Wranglerサンプルが未追跡です"

example = (ROOT / "web/wrangler.example.jsonc").read_text()
example_config = json.loads(example)
assert example_config["account_id"] == "YOUR_CLOUDFLARE_ACCOUNT_ID"
assert example_config["routes"] == [
    {
        "pattern": "baby.example.com",
        "custom_domain": True,
        "zone_name": "example.com",
    }
]
assert not re.search(r'"account_id"\s*:\s*"[0-9a-f]{32}"', example), "実account IDがサンプルに残っています"

project = (ROOT / "ios/project.yml").read_text()
assert "DEVELOPMENT_TEAM:" not in project, "個人のApple Team IDを公開設定に固定しないでください"

agents = (ROOT / "AGENTS.md").read_text()
readme = (ROOT / "README.md").read_text()
public_metadata = "\n".join((agents, readme, project))
assert not re.search(r"DEVELOPMENT_TEAM(?:\s*[:=+]|\s+)\s*[A-Z0-9]{10}", public_metadata), "Apple Team IDが公開メタデータに残っています"
assert not re.search(r"/Users/[A-Za-z0-9._-]+", public_metadata), "個人のmacOSホームパスが公開メタデータに残っています"
assert not re.search(r"self-hosted runner（[^）]*(?:Mac|macOS)[^）]*）", public_metadata), "個人所有runnerの説明が公開メタデータに残っています"

for phrase in ("## プライバシー", "外部送信", "wrangler.example.jsonc", "非公式"):
    assert phrase in readme, f"READMEに公開時の説明が不足しています: {phrase}"

workflows_dir = ROOT / ".github/workflows"
workflow_files = sorted(
    path for path in workflows_dir.iterdir() if path.is_file() and path.suffix in {".yml", ".yaml"}
)
assert workflow_files, "GitHub Actions workflowがありません"

for workflow_path in workflow_files:
    rel = workflow_path.relative_to(ROOT).as_posix()
    workflow_text = workflow_path.read_text()
    active_lines = [line for line in workflow_text.splitlines() if not line.lstrip().startswith("#")]
    active_text = "\n".join(active_lines)
    for phrase in ("permissions:", "contents: read"):
        assert phrase in active_text, f"{rel} のセキュリティ設定不足: {phrase}"
    if "actions/checkout" in active_text:
        assert "persist-credentials: false" in active_text, (
            f"{rel} のcheckoutで persist-credentials: false を指定してください"
        )
    assert not re.search(r":\s*write(?:\s|$)|write-all", active_text), (
        f"{rel} に不要なwrite権限を付与しないでください"
    )
    for forbidden in ("pull_request_target:", "secrets."):
        assert forbidden not in active_text, f"{rel} で禁止設定を使わないでください: {forbidden}"
    for line in active_lines:
        stripped = line.lstrip()
        if re.match(r"^(?:-\s*)?uses:\s", stripped):
            assert re.match(
                r"^(?:-\s*)?uses:\s+['\"]?[^@'\"\s]+@[0-9a-f]{40}['\"]?(?:\s+#.*)?\s*$",
                stripped,
            ), f"{rel} のActionを完全SHAで固定してください: {stripped}"

ios_workflow = (workflows_dir / "ios.yml").read_text()
for phrase in ("push:", "branches: [main]", "self-hosted", "python3 scripts/tests/test_public_release_contract.py"):
    assert phrase in ios_workflow, f"trusted iOS CIの設定不足: {phrase}"
for forbidden in ('branches: ["**"]', "pull_request:"):
    assert forbidden not in ios_workflow, f"外部PRからtrusted CIを起動しないでください: {forbidden}"

owner_pr_path = workflows_dir / "ios-owner-pr.yml"
assert owner_pr_path.is_file(), "owner PR用ワークフローがありません"
owner_pr_workflow = owner_pr_path.read_text()
assert "self-hosted" not in owner_pr_workflow, "PRワークフローでself-hosted runnerを使わないでください"
for phrase in (
    "pull_request:",
    "branches: [main]",
    "node --test scripts/tests/test_web_countdown.mjs",
    "python3 scripts/tests/test_widget_only_contract.py",
    "python3 scripts/tests/test_public_release_contract.py",
):
    assert phrase in owner_pr_workflow, f"owner PR CIの設定不足: {phrase}"

owner_if_match = re.search(
    r"^  owner-check:\n(?:    (?!steps:)[^\n]*\n)*?^(    )if:\s*(?:[>|][-+]?\s*\n((?:\1[ \t]+.*\n)+)|([^\n]+))",
    owner_pr_workflow,
    re.MULTILINE,
)
assert owner_if_match, "owner PR CIのジョブif条件がありません"
owner_if_block = owner_if_match.group(2) or owner_if_match.group(3) or ""
for condition in (
    "github.repository == 'kandotrun/baby-countdown'",
    "github.event.pull_request.head.repo.full_name == github.repository",
    "github.event.pull_request.user.login == github.repository_owner",
    "github.actor == github.repository_owner",
    "github.triggering_actor == github.repository_owner",
):
    assert condition in owner_if_block, f"owner PR CIのif条件が不足しています: {condition}"

print("public release contract: PASS")
