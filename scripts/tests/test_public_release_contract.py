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

def _load_yaml(text: str) -> dict:
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        loaded = subprocess.check_output(
            ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load($stdin.read))"],
            input=text,
            text=True,
        )
        data = json.loads(loaded)
    else:
        data = yaml.safe_load(text)
    assert isinstance(data, dict), "ワークフローYAMLのルートはマッピングである必要があります"
    return data


def _workflow_triggers(data: dict) -> object:
    for key in ("on", True, "true"):
        if key in data:
            return data[key]
    return None


def _assert_read_only_permissions(permissions: object, label: str, *, require_contents_read: bool = False) -> None:
    assert isinstance(permissions, dict) and permissions, f"{label} の permissions は明示的な読み取り専用マッピングにしてください: {permissions!r}"
    for scope, level in permissions.items():
        assert isinstance(level, str) and level in {"read", "none"}, (
            f"{label} に不要な権限 {scope}: {level!r} を付与しないでください"
        )
    if require_contents_read:
        assert permissions.get("contents") == "read", f"{label} で contents: read を指定してください"


def _iter_strings(node: object):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _iter_strings(key)
            yield from _iter_strings(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_strings(item)


def _active_run_commands(steps: list) -> list[str]:
    commands: list[str] = []
    for step in steps:
        if not isinstance(step, dict) or "if" in step:
            continue
        run_block = step.get("run")
        if not isinstance(run_block, str):
            continue
        for line in run_block.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                commands.append(stripped)
    return commands


def _runs_on_tokens(runs_on: object) -> list[str]:
    if isinstance(runs_on, str):
        return [runs_on]
    if isinstance(runs_on, list):
        return [item for item in runs_on if isinstance(item, str)]
    if isinstance(runs_on, dict):
        return list(_iter_strings(runs_on))
    return []


workflows_dir = ROOT / ".github/workflows"
workflow_files = sorted(
    path for path in workflows_dir.iterdir() if path.is_file() and path.suffix in {".yml", ".yaml"}
)
assert workflow_files, "GitHub Actions workflowがありません"

SHA_PINNED_USES = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
parsed_workflows: dict[str, dict] = {}

for workflow_path in workflow_files:
    rel = workflow_path.relative_to(ROOT).as_posix()
    workflow = _load_yaml(workflow_path.read_text())
    parsed_workflows[workflow_path.name] = workflow

    _assert_read_only_permissions(workflow.get("permissions"), rel, require_contents_read=True)

    triggers = _workflow_triggers(workflow)
    trigger_names = set(triggers.keys()) if isinstance(triggers, dict) else ({triggers} if isinstance(triggers, str) else set(triggers or ()))
    assert "pull_request_target" not in trigger_names, f"{rel} で pull_request_target を使わないでください"

    for text_value in _iter_strings(workflow):
        assert "secrets." not in text_value, f"{rel} で secrets を参照しないでください"

    jobs = workflow.get("jobs")
    assert isinstance(jobs, dict) and jobs, f"{rel} に jobs が定義されていません"
    for job_name, job in jobs.items():
        assert isinstance(job, dict), f"{rel} の job {job_name} が不正です"
        if "permissions" in job:
            _assert_read_only_permissions(job.get("permissions"), f"{rel} ({job_name})")
        job_uses = job.get("uses")
        if job_uses is not None:
            assert isinstance(job_uses, str) and SHA_PINNED_USES.fullmatch(job_uses), (
                f"{rel} ({job_name}) のActionを完全SHAで固定してください: {job_uses!r}"
            )
        for index, step in enumerate(job.get("steps") or []):
            assert isinstance(step, dict), f"{rel} ({job_name}) step[{index}] が不正です"
            step_uses = step.get("uses")
            if step_uses is not None:
                assert isinstance(step_uses, str) and SHA_PINNED_USES.fullmatch(step_uses), (
                    f"{rel} ({job_name}) step[{index}] のActionを完全SHAで固定してください: {step_uses!r}"
                )
                if step_uses.split("@", 1)[0].lower() == "actions/checkout":
                    step_with = step.get("with")
                    assert isinstance(step_with, dict) and step_with.get("persist-credentials") is False, (
                        f"{rel} ({job_name}) step[{index}] のcheckoutで persist-credentials: false を指定してください"
                    )

assert "ios.yml" in parsed_workflows, "trusted iOS CIワークフローがありません"
ios_workflow = parsed_workflows["ios.yml"]
ios_triggers = _workflow_triggers(ios_workflow)
assert isinstance(ios_triggers, dict), "trusted iOS CIのトリガー形式が不正です"
assert set(ios_triggers.keys()) == {"push"}, f"外部PRからtrusted CIを起動しないでください: {sorted(ios_triggers.keys())}"
assert isinstance(ios_triggers["push"], dict) and ios_triggers["push"].get("branches") == ["main"], (
    "trusted iOS CIはmainブランチのpushのみにしてください"
)
ios_build_job = ios_workflow["jobs"].get("build-and-test")
assert isinstance(ios_build_job, dict), "trusted iOS CIに build-and-test ジョブがありません"
assert "self-hosted" in _runs_on_tokens(ios_build_job.get("runs-on")), "trusted iOS CIのrunner設定が不足しています"
assert "python3 scripts/tests/test_public_release_contract.py" in _active_run_commands(ios_build_job.get("steps") or []), (
    "trusted iOS CIで public release contract を実行してください"
)

assert "ios-owner-pr.yml" in parsed_workflows, "owner PR用ワークフローがありません"
owner_pr_workflow = parsed_workflows["ios-owner-pr.yml"]
owner_triggers = _workflow_triggers(owner_pr_workflow)
assert isinstance(owner_triggers, dict) and set(owner_triggers.keys()) == {"pull_request"}, (
    "owner PR CIのトリガーは pull_request のみにしてください"
)
assert isinstance(owner_triggers["pull_request"], dict) and owner_triggers["pull_request"].get("branches") == ["main"], (
    "owner PR CIはmain宛PRのみにしてください"
)
for job_name, job in owner_pr_workflow["jobs"].items():
    assert "self-hosted" not in _runs_on_tokens(job.get("runs-on")), (
        f"PRワークフローの {job_name} で self-hosted runner を使わないでください"
    )

owner_job = owner_pr_workflow["jobs"].get("owner-check")
assert isinstance(owner_job, dict), "owner PR CIに owner-check ジョブがありません"
owner_run_commands = _active_run_commands(owner_job.get("steps") or [])
for required_cmd in (
    "node --test scripts/tests/test_web_countdown.mjs",
    "node --test scripts/tests/test_web_accessibility_and_milestones.mjs",
    "python3 scripts/tests/test_widget_only_contract.py",
    "python3 scripts/tests/test_public_release_contract.py",
):
    assert required_cmd in owner_run_commands, f"owner PR CIの有効なstepで必須コマンドを実行してください: {required_cmd}"

owner_if = owner_job.get("if")
assert isinstance(owner_if, str) and owner_if.strip(), "owner PR CIのジョブif条件がありません"
expr = re.sub(r"\s+", " ", owner_if.strip())
if expr.startswith("${{") and expr.endswith("}}"):
    expr = expr[3:-2].strip()
assert "||" not in expr, f"owner PR CIのif条件で OR (||) を使わないでください: {expr}"
assert "(" not in expr and ")" not in expr, f"owner PR CIのif条件は単純なAND結合にしてください: {expr}"
clauses = {part.strip() for part in expr.split("&&") if part.strip()}
required_owner_conditions = {
    "github.repository == 'kandotrun/baby-countdown'",
    "github.event.pull_request.head.repo.full_name == github.repository",
    "github.event.pull_request.user.login == github.repository_owner",
    "github.actor == github.repository_owner",
    "github.triggering_actor == github.repository_owner",
}
missing_conditions = sorted(required_owner_conditions - clauses)
assert not missing_conditions, f"owner PR CIのif条件が不足しています: {missing_conditions}"

print("public release contract: PASS")
