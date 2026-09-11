---
name: nodongyo-pet
description: Create, install, summon, hide, or change a macOS desktop pet that reacts to Codex work states. Use when the user says 노동요정, 데스크톱 펫, 펫 소환, 펫 만들기, 기존 펫 쓰기, 캐릭터 포즈 생성, 작업 상태를 펫으로 보여줘, or asks to turn 1–3 reference images into state-specific pet poses.
---

# Nodongyo Pet

Use the bundled `petctl.py` bridge and the native `NodongyoPet.app`. Keep the interaction playful and short.

## Resolve paths

Prefer the installed plugin root from `PLUGIN_ROOT`. If it is unavailable, resolve the plugin root as three parents above this `SKILL.md`.

```bash
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json doctor
```

If the doctor reports no app, explain that the companion app must be installed and point to the plugin's `assets/NodongyoPet.app` or installer. Do not substitute a browser page.

## Choose the workflow

- For “소환”, “기존 펫”, or a named installed pet: list pets, select the requested pet, and summon it.
- For “펫 만들기”, reference images, or custom poses: run the creation workflow.
- For a state change: call `state` directly.
- For “숨겨”: call `hide`. For “다시 보여줘”: call `show --launch`.

## Use an installed pet

List available pets:

```bash
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json list
```

If the user named one, use it. Otherwise use the current pet from `status`; if none is selected, offer the installed pet names in one compact question.

Summon it:

```bash
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json summon --pet <pet-id> --state idle --message "출근 완료!"
```

## Create a pet from references

Read [pose-recipes.md](references/pose-recipes.md) before generating. Use the built-in `$imagegen` path; do not require an API key for the normal workflow.

1. Obtain 1–3 reference images. Treat them as identity references, not edit targets. If a local reference has not been inspected, use `view_image` first.
2. Choose a lower-case kebab-case pet id and a display name. Reuse the user's name when supplied.
3. Generate four core assets with four separate image-generation calls: `idle`, `working`, `question`, and `done`. Preserve the same identity, proportions, palette, and medium in every prompt. Generate on a perfectly flat removable chroma-key background.
4. Copy each selected generated source from the built-in generated-images location into a workspace staging directory.
5. Remove the chroma key with the installed imagegen helper. Validate an alpha channel, transparent corners, subject coverage, and clean edges. Keep generated sources and alpha outputs separate.
6. If the model rejects a recognizable character transformation, do not evade the rejection by renaming it. Use the supplied cutout as `idle`, package a graceful fallback, tell the user which poses were skipped, and continue to summon the pet.
7. Create and install the package. Omitted states automatically reuse `idle`; generated core states remain distinct.

```bash
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json package \
  --id <pet-id> \
  --name "<display-name>" \
  --output <empty-staging-package-directory> \
  --state idle=<idle.png> \
  --state working=<working.png> \
  --state question=<question.png> \
  --state done=<done.png>

python3 "$PLUGIN_ROOT/scripts/petctl.py" --json install <staging-package-directory>
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json summon --pet <pet-id> --state idle --message "새 노동요정 등장!"
```

Never overwrite a non-empty staging package directory. `install` preserves the previous installed version as a timestamped backup.

## Change the visible state

Supported states: `idle`, `listening`, `working`, `question`, `done`, `error`, `recovery`.

```bash
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json state working --message "집중해서 처리 중"
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json state listening --song "artist — title" --message "이 곡으로 가자"
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json state question --message "네 선택이 필요해"
python3 "$PLUGIN_ROOT/scripts/petctl.py" --json state done --message "완료!"
```

Codex lifecycle hooks update `working`, `question`, `done`, and `error` automatically after the user reviews and trusts the plugin hooks. Manual state calls still work when hooks are disabled.

## Finish

Report the selected pet, which distinct poses were installed, the current state, and whether automatic hooks are trusted. Keep generation failures explicit; a fallback summon is still a successful partial result, not a generated-pose success.
