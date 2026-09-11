#!/usr/bin/env python3
"""Local bridge between Codex, pet image packages, and NodongyoPet.app."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


STATES = ("idle", "listening", "working", "question", "done", "error", "recovery")
MESSAGES = {
    "idle": "옆에서 조용히 대기 중",
    "listening": "이 곡 어때?",
    "working": "시키신 일 처리 중",
    "question": "잠깐, 네 선택이 필요해",
    "done": "다 됐어! 확인해봐",
    "error": "으악, 뭔가 꼬였어",
    "recovery": "다시 살려보는 중",
}
ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class PetCtlError(RuntimeError):
    pass


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def data_home(override: str | None = None) -> Path:
    if override:
        return Path(override).expanduser().resolve()
    configured = os.environ.get("NODONGYO_PET_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path.home() / "Library" / "Application Support" / "NodongyoPet"


def ensure_home(root: Path) -> None:
    (root / "pets").mkdir(parents=True, exist_ok=True)


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PetCtlError(f"missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise PetCtlError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise PetCtlError(f"expected a JSON object: {path}")
    return value


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def initial_state(root: Path) -> dict[str, Any]:
    pets = list_pets(root)
    pet_id = pets[0]["id"] if pets else "elmo"
    return {
        "pet_id": pet_id,
        "state": "idle",
        "message": MESSAGES["idle"],
        "song": "",
        "visible": True,
        "updated_at": now_iso(),
    }


def read_state(root: Path) -> dict[str, Any]:
    path = root / "state.json"
    if not path.exists():
        state = initial_state(root)
        write_json_atomic(path, state)
        return state
    state = read_json(path)
    base = initial_state(root)
    base.update(state)
    if base["state"] not in STATES:
        base["state"] = "idle"
    return base


def validate_manifest(package: Path) -> dict[str, Any]:
    package = package.resolve()
    manifest = read_json(package / "manifest.json")
    pet_id = manifest.get("id")
    name = manifest.get("name")
    states = manifest.get("states")
    if not isinstance(pet_id, str) or not ID_PATTERN.fullmatch(pet_id):
        raise PetCtlError("manifest id must be lower-case kebab-case")
    if not isinstance(name, str) or not name.strip():
        raise PetCtlError("manifest name must be a non-empty string")
    if not isinstance(states, dict) or "idle" not in states:
        raise PetCtlError("manifest states must include idle")
    for state, relative in states.items():
        if state not in STATES:
            raise PetCtlError(f"unsupported state: {state}")
        if not isinstance(relative, str) or not relative:
            raise PetCtlError(f"invalid image path for state: {state}")
        candidate = (package / relative).resolve()
        try:
            candidate.relative_to(package)
        except ValueError as exc:
            raise PetCtlError(f"state image leaves package: {relative}") from exc
        if not candidate.is_file():
            raise PetCtlError(f"missing state image: {relative}")
        if candidate.suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg"}:
            raise PetCtlError(f"unsupported image type: {relative}")
    return manifest


def list_pets(root: Path) -> list[dict[str, Any]]:
    pets_root = root / "pets"
    if not pets_root.exists():
        return []
    result: list[dict[str, Any]] = []
    for manifest_path in sorted(pets_root.glob("*/manifest.json")):
        try:
            manifest = validate_manifest(manifest_path.parent)
            result.append({
                "id": manifest["id"],
                "name": manifest["name"],
                "states": sorted(manifest["states"]),
            })
        except PetCtlError:
            continue
    return result


def install_package(package: Path, root: Path) -> dict[str, Any]:
    manifest = validate_manifest(package)
    ensure_home(root)
    target = root / "pets" / manifest["id"]
    staging = root / "pets" / f".{manifest['id']}.installing-{os.getpid()}"
    if staging.exists():
        shutil.rmtree(staging)
    shutil.copytree(package, staging)
    validate_manifest(staging)
    backup: Path | None = None
    if target.exists():
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = root / "pets" / f".{manifest['id']}.backup-{stamp}"
        target.rename(backup)
    staging.rename(target)
    return {"installed": manifest["id"], "path": str(target), "backup": str(backup) if backup else None}


def parse_state_assignments(values: list[str]) -> dict[str, Path]:
    parsed: dict[str, Path] = {}
    for value in values:
        if "=" not in value:
            raise PetCtlError(f"expected STATE=PATH, got: {value}")
        state, raw_path = value.split("=", 1)
        if state not in STATES:
            raise PetCtlError(f"unsupported state: {state}")
        image = Path(raw_path).expanduser().resolve()
        if not image.is_file():
            raise PetCtlError(f"missing image: {image}")
        parsed[state] = image
    if "idle" not in parsed:
        raise PetCtlError("at least --state idle=/path/to/image.png is required")
    return parsed


def create_package(pet_id: str, name: str, output: Path, assignments: list[str]) -> dict[str, Any]:
    if not ID_PATTERN.fullmatch(pet_id):
        raise PetCtlError("--id must be lower-case kebab-case")
    states = parse_state_assignments(assignments)
    output = output.expanduser().resolve()
    if output.exists() and any(output.iterdir()):
        raise PetCtlError(f"output directory is not empty: {output}")
    output.mkdir(parents=True, exist_ok=True)
    manifest_states: dict[str, str] = {}
    used_names: set[str] = set()
    for state, source in states.items():
        suffix = source.suffix.lower() or ".png"
        filename = f"{state}{suffix}"
        counter = 2
        while filename in used_names:
            filename = f"{state}-{counter}{suffix}"
            counter += 1
        used_names.add(filename)
        shutil.copy2(source, output / filename)
        manifest_states[state] = filename
    for state in STATES:
        manifest_states.setdefault(state, manifest_states["idle"])
    manifest = {"id": pet_id, "name": name.strip(), "version": 1, "states": manifest_states}
    write_json_atomic(output / "manifest.json", manifest)
    validate_manifest(output)
    return {"created": pet_id, "path": str(output), "states": sorted(states)}


def app_candidates() -> list[Path]:
    script = Path(__file__).resolve()
    plugin_root = script.parent.parent
    candidates: list[Path] = []
    if configured := os.environ.get("NODONGYO_PET_APP"):
        candidates.append(Path(configured).expanduser())
    candidates.extend([
        Path.home() / "Applications" / "NodongyoPet.app",
        plugin_root / "assets" / "NodongyoPet.app",
        plugin_root.parent.parent / "skillthon" / "dist" / "NodongyoPet.app",
    ])
    return candidates


def find_app() -> Path | None:
    return next((path.resolve() for path in app_candidates() if path.is_dir()), None)


def launch_app() -> Path:
    app = find_app()
    if app is None:
        checked = "\n".join(f"- {path}" for path in app_candidates())
        raise PetCtlError(f"NodongyoPet.app not found. Checked:\n{checked}")
    subprocess.Popen(
        ["/usr/bin/open", str(app)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return app


def update_state(root: Path, **updates: Any) -> dict[str, Any]:
    ensure_home(root)
    state = read_state(root)
    state.update({key: value for key, value in updates.items() if value is not None})
    state["updated_at"] = now_iso()
    write_json_atomic(root / "state.json", state)
    return state


def event_to_update(payload: dict[str, Any]) -> dict[str, Any] | None:
    event = payload.get("hook_event_name") or payload.get("event") or payload.get("hookEventName")
    if event == "SessionStart":
        return {"state": "idle", "message": "노동요정 출근 완료", "visible": True}
    if event in {"UserPromptSubmit", "SubagentStart"}:
        message = "동료 에이전트도 일하는 중" if event == "SubagentStart" else MESSAGES["working"]
        return {"state": "working", "message": message, "visible": True}
    if event == "PermissionRequest":
        return {"state": "question", "message": MESSAGES["question"], "visible": True}
    if event == "SubagentStop":
        return {"state": "working", "message": "동료 에이전트 작업 완료", "visible": True}
    if event == "Stop":
        return {"state": "done", "message": MESSAGES["done"], "visible": True}
    if event == "PostToolUse":
        response = payload.get("tool_response") or payload.get("toolResponse") or {}
        failed = payload.get("is_error") is True
        if isinstance(response, dict):
            failed = failed or response.get("isError") is True or response.get("success") is False
        if failed:
            return {"state": "error", "message": MESSAGES["error"], "visible": True}
    return None


def output(value: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))
    elif isinstance(value, str):
        print(value)
    else:
        print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="petctl", description="Control the Nodongyo desktop pet")
    parser.add_argument("--home", help="override NodongyoPet data directory")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("home", help="print the data directory")
    sub.add_parser("list", help="list installed pets")
    sub.add_parser("status", help="show current pet state")
    sub.add_parser("doctor", help="check app, data, and installed pets")

    package = sub.add_parser("package", help="create an installable pet package")
    package.add_argument("--id", required=True)
    package.add_argument("--name", required=True)
    package.add_argument("--output", required=True)
    package.add_argument("--state", action="append", default=[], metavar="STATE=PATH")

    install = sub.add_parser("install", help="install a pet package")
    install.add_argument("package")

    seed = sub.add_parser("seed", help="install every pet package in a directory")
    seed.add_argument("directory")

    summon = sub.add_parser("summon", help="select a pet, show it, and launch the app")
    summon.add_argument("--pet", required=True)
    summon.add_argument("--state", choices=STATES, default="idle")
    summon.add_argument("--message")
    summon.add_argument("--song")
    summon.add_argument("--no-launch", action="store_true")

    state = sub.add_parser("state", help="change the visible state")
    state.add_argument("state", choices=STATES)
    state.add_argument("--pet")
    state.add_argument("--message")
    state.add_argument("--song")
    state.add_argument("--launch", action="store_true")

    show = sub.add_parser("show", help="show the current pet")
    show.add_argument("--launch", action="store_true")
    sub.add_parser("hide", help="hide the current pet")

    event = sub.add_parser("event", help="consume a Codex hook event from stdin")
    event.add_argument("--launch", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = data_home(args.home)
    ensure_home(root)

    try:
        if args.command == "home":
            output(str(root), args.json)
        elif args.command == "list":
            output({"pets": list_pets(root)}, args.json)
        elif args.command == "status":
            output(read_state(root), args.json)
        elif args.command == "doctor":
            app = find_app()
            result = {
                "ok": app is not None and bool(list_pets(root)),
                "app": str(app) if app else None,
                "data_home": str(root),
                "pets": list_pets(root),
                "states": list(STATES),
            }
            output(result, args.json)
            return 0 if result["ok"] else 1
        elif args.command == "package":
            output(create_package(args.id, args.name, Path(args.output), args.state), args.json)
        elif args.command == "install":
            output(install_package(Path(args.package), root), args.json)
        elif args.command == "seed":
            directory = Path(args.directory).expanduser().resolve()
            installed = [install_package(folder, root) for folder in sorted(directory.iterdir()) if (folder / "manifest.json").is_file()]
            output({"installed": installed}, args.json)
        elif args.command == "summon":
            pet_ids = {pet["id"] for pet in list_pets(root)}
            if args.pet not in pet_ids:
                raise PetCtlError(f"pet is not installed: {args.pet}")
            state = update_state(root, pet_id=args.pet, state=args.state, message=args.message or MESSAGES[args.state], song=args.song, visible=True)
            app = None if args.no_launch else launch_app()
            output({"state": state, "app": str(app) if app else None}, args.json)
        elif args.command == "state":
            state = update_state(root, pet_id=args.pet, state=args.state, message=args.message or MESSAGES[args.state], song=args.song, visible=True)
            app = launch_app() if args.launch else None
            output({"state": state, "app": str(app) if app else None}, args.json)
        elif args.command == "show":
            state = update_state(root, visible=True)
            app = launch_app() if args.launch else None
            output({"state": state, "app": str(app) if app else None}, args.json)
        elif args.command == "hide":
            output(update_state(root, visible=False), args.json)
        elif args.command == "event":
            try:
                payload = json.load(sys.stdin)
            except (json.JSONDecodeError, OSError):
                payload = {}
            update = event_to_update(payload) if isinstance(payload, dict) else None
            if update:
                update_state(root, **update)
            if args.launch and find_app() is not None:
                launch_app()
            # Every supported hook event accepts an empty JSON object as a no-op response.
            print("{}")
        return 0
    except (PetCtlError, OSError) as exc:
        if args.command == "event":
            # Lifecycle decoration must never block Codex.
            print("{}")
            return 0
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"petctl: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
