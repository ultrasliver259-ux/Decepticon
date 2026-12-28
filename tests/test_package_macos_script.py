"""Exercise scripts/desktop/package-macos.sh with stubbed build tools."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = "bundle/macos/Decepticon OSS Desktop.app"

NODE_STUB = (
    """#!/bin/sh
case "$1" in
    -p) echo "$STUBS/no-npm-beside-node/npm-cli.js" ;;
    */tauri.js)
        resources="${CARGO_TARGET_DIR:-src-tauri/target}/release/%s/Contents/Resources"
        mkdir -p "$resources"
        cp "$STUBS/work_server" "$resources/work_server"
        ;;
esac
"""
    % APP
)

NPM_STUB = """#!/bin/sh
echo "$*" >"$STUBS/npm-args"
mkdir -p node_modules/@tauri-apps/cli
touch node_modules/@tauri-apps/cli/tauri.js
"""

DEV_RUST_STUB = """#!/bin/sh
target="${CARGO_TARGET_DIR:-$STUBS/shared-target}"
if [ "$1" = --print-target-dir ]; then echo "$target"; exit; fi
mkdir -p "$target/release"
cp "$STUBS/work_server" "$target/release/work_server"
"""


def write_executable(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


@pytest.mark.parametrize("custom_target", [False, True])
def test_packages_app_when_npm_is_not_beside_node(tmp_path: Path, custom_target: bool) -> None:
    repository = tmp_path / "repository"
    stubs = tmp_path / "stubs"
    (repository / "clients/desktop/src-tauri/src").mkdir(parents=True)
    (repository / "clients/desktop/src-tauri/tauri.conf.json").touch()
    script = repository / "scripts/desktop/package-macos.sh"
    script.parent.mkdir(parents=True)
    shutil.copy(ROOT / "scripts/desktop/package-macos.sh", script)
    write_executable(repository / "scripts/dev-rust.sh", DEV_RUST_STUB)
    write_executable(stubs / "work_server", "#!/bin/sh\n")
    write_executable(stubs / "uname", "#!/bin/sh\necho Darwin\n")
    write_executable(stubs / "rustc", "#!/bin/sh\necho host: aarch64-apple-darwin\n")
    write_executable(stubs / "node", NODE_STUB)
    write_executable(stubs / "npm", NPM_STUB)
    env = {**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}", "STUBS": str(stubs)}
    env.pop("CARGO_TARGET_DIR", None)
    if custom_target:
        env["CARGO_TARGET_DIR"] = str(tmp_path / "custom-target")

    completed = subprocess.run(
        ["bash", str(script)], env=env, capture_output=True, text=True, check=False
    )

    assert completed.returncode == 0, completed.stderr
    app = repository / "clients/desktop/src-tauri/target/release" / APP
    assert completed.stdout.splitlines()[-1] == str(app)
    assert (app / "Contents/Resources/work_server").is_file()
    assert (stubs / "npm-args").read_text().split()[0] == "ci"
