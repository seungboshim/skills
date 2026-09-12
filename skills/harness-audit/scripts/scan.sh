#!/usr/bin/env bash
# harness-audit/scan.sh — ~/.claude 하네스(스킬·플러그인·마켓플레이스·프로젝트)를 한 번 훑어
# findings.json 하나로 낸다. 읽기 전용이다. 네트워크를 쓰지 않는다. 아무것도 고치지 않는다.
#
#   ./scan.sh                          # 기본 경로 전부 스캔, ~/.claude/harness-audit/ 에 저장
#   ./scan.sh --out /tmp/x.json        # 결과 경로 지정
#   ./scan.sh --no-projects            # 프로젝트 스캔(가장 느린 구간) 건너뛰기
#   ./scan.sh --quiet                  # 저장 경로만 출력
#   ./scan.sh --home ~/.claude --repo /path/to/marketplace --projects ~/Projects
#
# 출력 스키마는 references/findings-schema.md 를 정본으로 따른다.

set -uo pipefail
export LC_ALL="${LC_ALL:-en_US.UTF-8}"

HOME_DIR="$HOME/.claude"
REPO_ARG=""
PROJECTS_DIR="$HOME/Projects"
OUT=""
NO_PROJECTS=0
QUIET=0

while [ $# -gt 0 ]; do
  case "$1" in
    --home) HOME_DIR="${2:-}"; shift 2 ;;
    --repo) REPO_ARG="${2:-}"; shift 2 ;;
    --projects) PROJECTS_DIR="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --no-projects) NO_PROJECTS=1; shift ;;
    --quiet) QUIET=1; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "모르는 옵션: $1" >&2; exit 2 ;;
  esac
done

command -v jq >/dev/null 2>&1 || { echo "jq 가 필요하다: brew install jq" >&2; exit 1; }

# 끝 슬래시를 정리해둔다. 뒤에서 prefix 를 잘라낼 때 어긋나지 않게.
HOME_DIR="${HOME_DIR%/}"
PROJECTS_DIR="${PROJECTS_DIR%/}"
[ -n "$REPO_ARG" ] && REPO_ARG="${REPO_ARG%/}"
[ -n "$OUT" ] || OUT="$HOME/.claude/harness-audit/findings-$(date +%Y-%m-%d).json"

SKILLS_HOME="$HOME_DIR/skills"
PLUGINS_HOME="$HOME_DIR/plugins"
SETTINGS="$HOME_DIR/settings.json"
KM="$PLUGINS_HOME/known_marketplaces.json"
IP="$PLUGINS_HOME/installed_plugins.json"
BLOCKLIST="$PLUGINS_HOME/blocklist.json"

TMP=$(mktemp -d -t harnessaudit)
trap 'rm -rf "$TMP"' EXIT

# jsonl 누산기들 미리 비워둔다 (섹션이 하나도 못 채워도 빈 배열로 끝나게)
: > "$TMP/skills.jsonl"
: > "$TMP/bundles.jsonl"
: > "$TMP/marketplaces.jsonl"
: > "$TMP/installed.jsonl"
: > "$TMP/cache_versions.jsonl"
: > "$TMP/orphans_names.txt"
: > "$TMP/catalogs.jsonl"
: > "$TMP/repo_entries_all.jsonl"
: > "$TMP/projects.jsonl"
: > "$TMP/findings.jsonl"

SKILL_OVERRIDES=$(jq -c '.skillOverrides // {}' "$SETTINGS" 2>/dev/null)
[ -n "$SKILL_OVERRIDES" ] || SKILL_OVERRIDES='{}'

# 프로젝트/플러그인의 skills/ 밑에서 "스킬 하나"로 셀 이름을 뽑는다.
# find -L 로 훑어서 skills/ 자체나 개별 스킬이 심볼릭 링크인 경우도 들어가게 하고,
# 디렉터리는 SKILL.md 가 있어야 세고, 최상위 *.md 파일(README 제외)도 스킬 하나로 센다.
skill_entry_names() {
  local dir="$1" p bn
  [ -d "$dir" ] || return 0
  find -L "$dir" -mindepth 1 -maxdepth 1 2>/dev/null | while IFS= read -r p; do
    bn=$(basename "$p")
    if [ -d "$p" ]; then
      [ -e "$p/SKILL.md" ] && printf '%s\n' "$bn"
    elif [ -f "$p" ]; then
      case "$bn" in
        [Rr][Ee][Aa][Dd][Mm][Ee].md) : ;;
        *.md) printf '%s\n' "${bn%.md}" ;;
      esac
    fi
  done
}

# ── A+B. <home>/skills/ 각 항목과 window 번들 집계 ──────────────────────────
if [ -d "$SKILLS_HOME" ]; then
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    path="$SKILLS_HOME/$name"

    kind="dir"; link_target=""; skill_md_target=""; resolves="true"
    if [ -L "$path" ]; then
      kind="link"
      link_target=$(readlink "$path" 2>/dev/null || true)
      if [ -e "$path" ]; then resolves="true"; else resolves="false"; fi
    elif [ -L "$path/SKILL.md" ]; then
      kind="window"
      skill_md_target=$(readlink "$path/SKILL.md" 2>/dev/null || true)
      if [ -e "$path/SKILL.md" ]; then resolves="true"; else resolves="false"; fi
    fi

    if [ -e "$path/SKILL.md" ]; then has_skill_md="true"; else has_skill_md="false"; fi

    enabled=$(printf '%s' "$SKILL_OVERRIDES" | jq --arg n "$name" '(.[$n] // "on") != "off"' 2>/dev/null)
    [ -n "$enabled" ] || enabled="true"

    files=$(find "$path" -mindepth 1 2>/dev/null | grep -c . || true)
    bytes_kb=$(du -sk "$path" 2>/dev/null | awk '{print $1}')
    bytes=$(( ${bytes_kb:-0} * 1024 ))
    mtime_epoch=$(stat -f %m "$path" 2>/dev/null)
    mtime=""
    [ -n "$mtime_epoch" ] && mtime=$(date -u -r "$mtime_epoch" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null)

    bundle=""
    if [ "$kind" = "window" ] && [ -n "$skill_md_target" ]; then
      case "$skill_md_target" in
        "$SKILLS_HOME"/*)
          rest="${skill_md_target#"$SKILLS_HOME"/}"
          bundle="${rest%%/*}"
          ;;
      esac
    fi

    jq -n -c \
      --arg name "$name" --arg kind "$kind" \
      --arg link_target "$link_target" --arg skill_md_target "$skill_md_target" \
      --argjson resolves "$resolves" --argjson has_skill_md "$has_skill_md" \
      --argjson enabled "$enabled" --argjson files "${files:-0}" --argjson bytes "$bytes" \
      --arg mtime "$mtime" --arg bundle "$bundle" \
      '{name:$name, kind:$kind,
        link_target: (if $link_target=="" then null else $link_target end),
        skill_md_target: (if $skill_md_target=="" then null else $skill_md_target end),
        resolves:$resolves, has_skill_md:$has_skill_md, enabled:$enabled,
        files:$files, bytes:$bytes,
        mtime: (if $mtime=="" then null else $mtime end),
        bundle: (if $bundle=="" then null else $bundle end)}' \
      >> "$TMP/skills.jsonl" 2>/dev/null || continue

    # findings: broken-symlink / missing-skill-md
    if { [ "$kind" = "link" ] || [ "$kind" = "window" ]; } && [ "$resolves" = "false" ]; then
      subj="~/.claude/skills/$name"
      tgt="$link_target"
      [ "$kind" = "window" ] && { subj="$subj/SKILL.md"; tgt="$skill_md_target"; }
      jq -n -c --arg id "broken-symlink:$name" --arg subj "$subj" --arg tgt "$tgt" --argjson enabled "$enabled" \
        '{id:$id, rule:"broken-symlink", severity:"broken", subject:$subj,
          detail:("링크 대상 " + $tgt + " 이 없다"), enabled:$enabled}' >> "$TMP/findings.jsonl"
    fi
    if [ "$resolves" = "true" ] && [ "$has_skill_md" = "false" ]; then
      jq -n -c --arg id "missing-skill-md:$name" --arg subj "~/.claude/skills/$name" --argjson enabled "$enabled" \
        '{id:$id, rule:"missing-skill-md", severity:"broken", subject:$subj,
          detail:"디렉터리는 있는데 SKILL.md 가 없다", enabled:$enabled}' >> "$TMP/findings.jsonl"
    fi
  done < <(ls -1 "$SKILLS_HOME" 2>/dev/null)
fi
jq -s -c '.' "$TMP/skills.jsonl" > "$TMP/skills.json" 2>/dev/null || echo '[]' > "$TMP/skills.json"

# 번들 집계: window 들을 bundle 로 묶는다. files/bytes 는 같은 이름의 skills[] 항목(번들 루트 자체)을 재사용한다.
jq -c '[.[] | select(.kind=="window" and .bundle != null)] | group_by(.bundle) | map({
    name: .[0].bundle,
    windows: length,
    windows_enabled: ([.[] | select(.enabled)] | length),
    enabled_names: [.[] | select(.enabled) | .name]
  })' "$TMP/skills.json" > "$TMP/bundle_groups.json" 2>/dev/null || echo '[]' > "$TMP/bundle_groups.json"

while IFS= read -r bname; do
  [ -n "$bname" ] || continue
  root="$SKILLS_HOME/$bname"
  group=$(jq -c --arg n "$bname" '.[] | select(.name==$n)' "$TMP/bundle_groups.json")
  fb=$(jq -c --arg n "$bname" '[.[] | select(.name==$n)][0] // {files:0,bytes:0}' "$TMP/skills.json")
  bfiles=$(echo "$fb" | jq '.files // 0')
  bbytes=$(echo "$fb" | jq '.bytes // 0')

  : > "$TMP/heavy_tmp.jsonl"
  if [ -d "$root" ]; then
    du -sk "$root"/*/ 2>/dev/null | sort -rn | head -3 | while IFS=$'\t' read -r kb p; do
      bn=$(basename "$p")
      bb=$(( ${kb:-0} * 1024 ))
      jq -n -c --arg path "$bn" --argjson bytes "$bb" '{path:$path, bytes:$bytes}'
    done > "$TMP/heavy_tmp.jsonl"
  fi
  heavy=$(jq -s -c '.' "$TMP/heavy_tmp.jsonl" 2>/dev/null || echo '[]')

  jq -n -c --arg root "$root" --argjson group "$group" --argjson files "$bfiles" --argjson bytes "$bbytes" --argjson heavy "$heavy" \
    '$group + {root:$root, files:$files, bytes:$bytes, heavy:$heavy}' >> "$TMP/bundles.jsonl"

  # finding: dormant-bundle — 창의 20% 이하만 켜져 있는데 본체가 100MB 넘게 크다.
  # ponytail: 임계값은 지금 데이터(gstack)에 맞춘 고정값이다. 다른 기준이 필요해지면 --dormant-* 플래그로 뺀다.
  w=$(echo "$group" | jq '.windows'); we=$(echo "$group" | jq '.windows_enabled')
  dormant=$(awk -v w="$w" -v we="$we" -v b="$bbytes" \
                'BEGIN { print (w>0 && we*100/w <= 20 && b >= 104857600) ? 1 : 0 }')
  if [ "$dormant" = "1" ]; then
    jq -n -c --arg id "dormant-bundle:$bname" --arg subj "~/.claude/skills/$bname" \
      --argjson w "$w" --argjson we "$we" --argjson bb "$bbytes" \
      '{id:$id, rule:"dormant-bundle", severity:"heavy", subject:$subj,
        detail:("창 " + ($w|tostring) + "개 중 " + ($we|tostring) + "개만 켜져 있는데 본체가 " + ($bb|tostring) + "바이트다"),
        enabled:null}' >> "$TMP/findings.jsonl"
  fi
done < <(jq -r '.[].name' "$TMP/bundle_groups.json" 2>/dev/null)
jq -s -c '.' "$TMP/bundles.jsonl" > "$TMP/bundles.json" 2>/dev/null || echo '[]' > "$TMP/bundles.json"

# ── D 먼저: 마켓플레이스 카탈로그 조회용 테이블. C 의 in_catalog 판정에 쓴다 ──
# 등록된 마켓플레이스마다 installLocation 밑의 .claude-plugin/marketplace.json 을 읽는다.
# (directory 소스는 installLocation 이 그 레포 자체라 이 한 경로로 다 처리된다)
if [ -f "$KM" ]; then
  while IFS= read -r mpname; do
    [ -n "$mpname" ] || continue
    loc=$(jq -r --arg n "$mpname" '.[$n].installLocation // empty' "$KM" 2>/dev/null)
    [ -n "$loc" ] || continue
    mf="$loc/.claude-plugin/marketplace.json"
    [ -f "$mf" ] || continue
    names=$(jq -c '[.plugins[].name]' "$mf" 2>/dev/null)
    [ -n "$names" ] || names='[]'
    jq -n -c --arg mp "$mpname" --argjson names "$names" '{($mp): $names}' >> "$TMP/catalogs.jsonl" 2>/dev/null || true
  done < <(jq -r 'keys[]' "$KM" 2>/dev/null)
fi
jq -s -c 'add // {}' "$TMP/catalogs.jsonl" > "$TMP/catalogs.json" 2>/dev/null || echo '{}' > "$TMP/catalogs.json"

# ── C. <home>/plugins/ ───────────────────────────────────────────────────
# marketplaces[]
if [ -f "$KM" ]; then
  while IFS= read -r mpname; do
    [ -n "$mpname" ] || continue
    srctype=$(jq -r --arg n "$mpname" '.[$n].source.source // ""' "$KM" 2>/dev/null)
    case "$srctype" in
      github) r=$(jq -r --arg n "$mpname" '.[$n].source.repo // ""' "$KM"); src="github:$r" ;;
      directory) p=$(jq -r --arg n "$mpname" '.[$n].source.path // ""' "$KM"); src="directory:$p" ;;
      *) src="$srctype" ;;
    esac
    loc=$(jq -r --arg n "$mpname" '.[$n].installLocation // ""' "$KM" 2>/dev/null)
    if [ -n "$loc" ] && [ -e "$loc" ]; then on_disk="true"; else on_disk="false"; fi
    jq -n -c --arg name "$mpname" --arg source "$src" --argjson on_disk "$on_disk" \
      '{name:$name, source:$source, on_disk:$on_disk, registered:true}' >> "$TMP/marketplaces.jsonl"
  done < <(jq -r 'keys[]' "$KM" 2>/dev/null)
fi

# blocklist.json 이 등록 안 된 마켓플레이스를 가리키면 finding + 마켓플레이스 목록에도 추가
if [ -f "$BLOCKLIST" ]; then
  while IFS= read -r pluginat; do
    [ -n "$pluginat" ] || continue
    mp="${pluginat#*@}"
    known=$(jq -r --arg n "$mp" '.[$n] // empty' "$KM" 2>/dev/null)
    if [ -z "$known" ]; then
      if ! grep -qF "\"name\":\"$mp\"" "$TMP/marketplaces.jsonl" 2>/dev/null; then
        jq -n -c --arg name "$mp" '{name:$name, source:null, on_disk:false, registered:false}' >> "$TMP/marketplaces.jsonl"
      fi
      jq -n -c --arg id "blocklist-unknown-marketplace:$pluginat" --arg subj "$pluginat" \
        '{id:$id, rule:"blocklist-unknown-marketplace", severity:"mismatch", subject:$subj,
          detail:("차단 목록의 " + $subj + " 이 등록된 마켓플레이스를 가리키지 않는다"), enabled:null}' >> "$TMP/findings.jsonl"
    fi
  done < <(jq -r '.plugins[]?.plugin' "$BLOCKLIST" 2>/dev/null)
fi
jq -s -c '.' "$TMP/marketplaces.jsonl" > "$TMP/marketplaces.json" 2>/dev/null || echo '[]' > "$TMP/marketplaces.json"

# installed[]
if [ -f "$IP" ]; then
  while IFS= read -r key; do
    [ -n "$key" ] || continue
    name="${key%@*}"; mp="${key#*@}"
    rec=$(jq -c --arg k "$key" '.plugins[$k][0] // empty' "$IP" 2>/dev/null)
    [ -n "$rec" ] || continue
    version=$(echo "$rec" | jq -r '.version // ""')
    installPath=$(echo "$rec" | jq -r '.installPath // ""')
    if [ -n "$installPath" ] && [ -d "$installPath" ]; then on_disk="true"; else on_disk="false"; fi
    enabled=$(jq -c --arg k "$key" '(.enabledPlugins[$k] // false)' "$SETTINGS" 2>/dev/null)
    [ -n "$enabled" ] || enabled="false"
    in_catalog=$(jq -c --arg mp "$mp" --arg name "$name" '(.[$mp] // []) | contains([$name])' "$TMP/catalogs.json" 2>/dev/null)
    [ -n "$in_catalog" ] || in_catalog="false"

    skills_n=0; commands_n=0; agents_n=0; hooks_b="false"; mcp_b="false"; skill_names='[]'
    if [ -n "$installPath" ] && [ -d "$installPath" ]; then
      if [ -d "$installPath/skills" ]; then
        skill_names=$(skill_entry_names "$installPath/skills" | jq -R 'select(length>0)' | jq -s -c '.')
        [ -n "$skill_names" ] || skill_names='[]'
        skills_n=$(echo "$skill_names" | jq 'length')
      elif [ -f "$installPath/SKILL.md" ]; then
        # skills/ 서브디렉터리 없이 플러그인 루트 자체가 스킬 하나인 형태 (예: handoff, prompt-dna)
        skill_names=$(jq -R -n --arg n "$name" '[$n]')
        skills_n=1
      fi
      [ -d "$installPath/commands" ] && commands_n=$(find -L "$installPath/commands" -mindepth 1 -maxdepth 1 -name '*.md' 2>/dev/null | grep -c . || true)
      [ -d "$installPath/agents" ] && agents_n=$(find -L "$installPath/agents" -mindepth 1 -maxdepth 1 -name '*.md' 2>/dev/null | grep -c . || true)
      if [ -d "$installPath/hooks" ] || [ -f "$installPath/hooks.json" ]; then hooks_b="true"; fi
      [ -f "$installPath/.mcp.json" ] && mcp_b="true"
    fi

    jq -n -c --arg name "$name" --arg mp "$mp" --arg version "$version" \
      --argjson enabled "$enabled" --argjson on_disk "$on_disk" --argjson in_catalog "$in_catalog" \
      --argjson skills "${skills_n:-0}" --argjson commands "${commands_n:-0}" --argjson agents "${agents_n:-0}" \
      --argjson hooks "$hooks_b" --argjson mcp "$mcp_b" --argjson skill_names "$skill_names" \
      '{name:$name, marketplace:$mp, version:$version, enabled:$enabled, on_disk:$on_disk, in_catalog:$in_catalog,
        skills:$skills, commands:$commands, agents:$agents, hooks:$hooks, mcp:$mcp, skill_names:$skill_names}' \
      >> "$TMP/installed.jsonl" 2>/dev/null || continue

    if [ "$in_catalog" = "false" ]; then
      jq -n -c --arg id "installed-not-in-catalog:$key" --arg subj "$key" \
        '{id:$id, rule:"installed-not-in-catalog", severity:"mismatch", subject:$subj,
          detail:("설치돼 있는데 (" + $subj + ") 그 마켓플레이스 카탈로그에 없다"), enabled:null}' >> "$TMP/findings.jsonl"
    fi

    # cache_versions: 이 플러그인 캐시 밑에 현재 버전 말고 남은 버전이 있는지
    pdir="$PLUGINS_HOME/cache/$mp/$name"
    if [ -d "$pdir" ]; then
      stale_bytes_total=0
      stale_names=""
      stale_count=0
      for v in "$pdir"/*/; do
        [ -d "$v" ] || continue
        vb=$(basename "$v")
        [ "$vb" = "$version" ] && continue
        kb=$(du -sk "$v" 2>/dev/null | awk '{print $1}')
        stale_bytes_total=$(( stale_bytes_total + ${kb:-0} * 1024 ))
        stale_names="$stale_names
$vb"
        stale_count=$(( stale_count + 1 ))
      done
      if [ "$stale_count" -gt 0 ]; then
        stale_json=$(printf '%s\n' "$stale_names" | jq -R 'select(length>0)' | jq -s -c '.')
        jq -n -c --arg plugin "$name" --arg mp "$mp" --arg current "$version" --argjson stale "$stale_json" --argjson bytes "$stale_bytes_total" \
          '{plugin:$plugin, marketplace:$mp, current:$current, stale:$stale, stale_bytes:$bytes}' >> "$TMP/cache_versions.jsonl"
        jq -n -c --arg id "stale-cache-version:$key" --arg subj "$key" --argjson n "$stale_count" \
          '{id:$id, rule:"stale-cache-version", severity:"heavy", subject:$subj,
            detail:("현재 버전 말고 이전 버전 " + ($n|tostring) + "개가 캐시에 남아 있다"), enabled:null}' >> "$TMP/findings.jsonl"
      fi
    fi
  done < <(jq -r '.plugins | keys[]' "$IP" 2>/dev/null)
fi
jq -s -c '.' "$TMP/installed.jsonl" > "$TMP/installed.json" 2>/dev/null || echo '[]' > "$TMP/installed.json"
jq -s -c '.' "$TMP/cache_versions.jsonl" > "$TMP/cache_versions.json" 2>/dev/null || echo '[]' > "$TMP/cache_versions.json"

# orphan_marketplace_dirs: marketplaces/ 에 있는데 known_marketplaces.json 키에 없는 디렉터리
MPDIR="$PLUGINS_HOME/marketplaces"
if [ -d "$MPDIR" ]; then
  known_keys=$(jq -r 'keys[]' "$KM" 2>/dev/null)
  for d in "$MPDIR"/*/; do
    [ -d "$d" ] || continue
    b=$(basename "$d")
    if ! printf '%s\n' "$known_keys" | grep -qx "$b"; then
      echo "$b" >> "$TMP/orphans_names.txt"
      jq -n -c --arg id "orphan-marketplace-dir:$b" --arg subj "$b" \
        '{id:$id, rule:"orphan-marketplace-dir", severity:"mismatch", subject:$subj,
          detail:("marketplaces/" + $subj + " 이 known_marketplaces.json 에 등록돼 있지 않다"), enabled:null}' >> "$TMP/findings.jsonl"
    fi
  done
fi
ORPHANS_JSON=$(jq -R 'select(length>0)' "$TMP/orphans_names.txt" 2>/dev/null | jq -s -c '.' 2>/dev/null)
[ -n "$ORPHANS_JSON" ] || ORPHANS_JSON='[]'

# ── D. 마켓플레이스 레포 (--repo, 없으면 directory 소스 자동 탐지) ─────────
REPO_PATHS=()
if [ -n "$REPO_ARG" ]; then
  REPO_PATHS+=("$REPO_ARG")
elif [ -f "$KM" ]; then
  while IFS= read -r p; do
    [ -n "$p" ] && REPO_PATHS+=("${p%/}")
  done < <(jq -r '.[] | select(.source.source=="directory") | .source.path' "$KM" 2>/dev/null)
fi

for rp in "${REPO_PATHS[@]:-}"; do
  [ -n "$rp" ] || continue
  mf="$rp/.claude-plugin/marketplace.json"
  [ -f "$mf" ] || continue
  # git 워크트리가 아닌 마켓플레이스 레포(예: 그냥 복사된 디렉터리)는 git ls-files 자체가
  # 항상 실패한다. 그걸 "미추적"으로 오해하면 안 되니 워크트리 여부를 먼저 한 번만 가른다.
  in_worktree="false"
  git -C "$rp" rev-parse --is-inside-work-tree >/dev/null 2>&1 && in_worktree="true"
  : > "$TMP/repo_one.jsonl"
  while IFS= read -r pname; do
    [ -n "$pname" ] || continue
    src_raw=$(jq -c --arg n "$pname" '[.plugins[] | select(.name==$n)][0].source' "$mf" 2>/dev/null)
    src_type=$(printf '%s' "$src_raw" | jq -r 'type' 2>/dev/null)
    if [ "$src_type" = "string" ]; then
      relpath=$(printf '%s' "$src_raw" | jq -r '.')
      stripped="${relpath#./}"
      abspath="$rp/$stripped"
      if [ -e "$abspath" ]; then exists="true"; else exists="false"; fi
      if [ "$in_worktree" = "true" ]; then
        cnt=$(git -C "$rp" ls-files -- "$stripped" 2>/dev/null | grep -c . || true)
        if [ "${cnt:-0}" -gt 0 ]; then tracked="true"; else tracked="false"; fi
      else
        tracked="null"
      fi
      jq -n -c --arg name "$pname" --arg source "$relpath" --argjson exists "$exists" --argjson tracked "$tracked" \
        '{name:$name, source:$source, exists:$exists, tracked:$tracked, external:false}' >> "$TMP/repo_one.jsonl"
      if [ "$exists" = "false" ] || { [ "$in_worktree" = "true" ] && [ "$tracked" = "false" ]; }; then
        jq -n -c --arg id "catalog-missing-file:$pname" --arg subj "$pname" \
          '{id:$id, rule:"catalog-missing-file", severity:"broken", subject:$subj,
            detail:("source 경로가 없거나 git 미추적: " + $subj), enabled:null}' >> "$TMP/findings.jsonl"
      fi
    else
      ext=$(printf '%s' "$src_raw" | jq -r 'if .source=="github" then "github:" + .repo else (.source // "external") end' 2>/dev/null)
      jq -n -c --arg name "$pname" --arg source "$ext" '{name:$name, source:$source, external:true}' >> "$TMP/repo_one.jsonl"
    fi
  done < <(jq -r '.plugins[].name' "$mf" 2>/dev/null)
  entries=$(jq -s -c '.' "$TMP/repo_one.jsonl" 2>/dev/null)
  [ -n "$entries" ] || entries='[]'
  jq -n -c --arg path "$rp" --argjson entries "$entries" '{path:$path, entries:$entries}' >> "$TMP/repo_entries_all.jsonl"
done

REPO_COUNT=$(grep -c . "$TMP/repo_entries_all.jsonl" 2>/dev/null || true)
REPO_COUNT="${REPO_COUNT:-0}"
if [ "$REPO_COUNT" -eq 0 ]; then
  REPO_JSON="null"; REPO_PATH_ROOTS="null"; REPO_ENTRIES_TOTAL=0
elif [ "$REPO_COUNT" -eq 1 ]; then
  REPO_JSON=$(cat "$TMP/repo_entries_all.jsonl")
  REPO_PATH_ROOTS=$(jq -c '.path' "$TMP/repo_entries_all.jsonl")
  REPO_ENTRIES_TOTAL=$(jq '.entries | length' "$TMP/repo_entries_all.jsonl")
else
  REPO_JSON=$(jq -s -c '.' "$TMP/repo_entries_all.jsonl")
  REPO_PATH_ROOTS=$(jq -s -c '[.[].path]' "$TMP/repo_entries_all.jsonl")
  REPO_ENTRIES_TOTAL=$(jq -s '[.[].entries | length] | add // 0' "$TMP/repo_entries_all.jsonl")
fi

# ── E. 프로젝트 (<projects> 아래 maxdepth 4 의 .claude 디렉터리) ───────────
if [ "$NO_PROJECTS" -eq 0 ] && [ -d "$PROJECTS_DIR" ]; then
  while IFS= read -r cdir; do
    [ -n "$cdir" ] || continue
    proj_dir="${cdir%/.claude}"
    relpath="${proj_dir#"$PROJECTS_DIR"/}"
    [ "$relpath" = "$proj_dir" ] && relpath=$(basename "$proj_dir")

    skills_n=0; skill_names='[]'
    if [ -d "$cdir/skills" ]; then
      skill_names=$(skill_entry_names "$cdir/skills" | jq -R 'select(length>0)' | jq -s -c '.')
      [ -n "$skill_names" ] || skill_names='[]'
      skills_n=$(echo "$skill_names" | jq 'length')
    fi
    agents_n=0; agent_names='[]'
    if [ -d "$cdir/agents" ]; then
      agent_names=$(find -L "$cdir/agents" -mindepth 1 -maxdepth 1 -name '*.md' 2>/dev/null \
                      | xargs -I{} basename {} .md 2>/dev/null | grep -vix readme | jq -R . | jq -s -c '.')
      [ -n "$agent_names" ] || agent_names='[]'
      agents_n=$(echo "$agent_names" | jq 'length')
    fi
    has_settings="false"; hooks_json='[]'
    if [ -f "$cdir/settings.json" ]; then
      has_settings="true"
      hooks_json=$(jq -c '.hooks // {} | keys' "$cdir/settings.json" 2>/dev/null)
      [ -n "$hooks_json" ] || hooks_json='[]'
    fi

    jq -n -c --arg path "$relpath" --argjson skills "${skills_n:-0}" --argjson agents "${agents_n:-0}" \
      --argjson hooks "$hooks_json" --argjson has_settings "$has_settings" \
      --argjson skill_names "$skill_names" --argjson agent_names "$agent_names" \
      '{path:$path, skills:$skills, agents:$agents, hooks:$hooks, has_settings:$has_settings,
        skill_names:$skill_names, agent_names:$agent_names}' >> "$TMP/projects.jsonl" 2>/dev/null || continue
  done < <(find "$PROJECTS_DIR" -maxdepth 4 \( -name node_modules -o -name worktrees -o -name .git \) -prune \
              -o -type d -name .claude -print 2>/dev/null)
fi
jq -s -c '.' "$TMP/projects.jsonl" > "$TMP/projects.json" 2>/dev/null || echo '[]' > "$TMP/projects.json"

# ── F. findings 정렬: severity(broken→mismatch→heavy) 다음 enabled 먼저 ───
jq -s -c 'sort_by(
    (if .severity=="broken" then 0 elif .severity=="mismatch" then 1 else 2 end),
    (if (.enabled // false) then 0 else 1 end)
  )' "$TMP/findings.jsonl" > "$TMP/findings.json" 2>/dev/null || echo '[]' > "$TMP/findings.json"

# ── G. totals ──────────────────────────────────────────────────────────
SKILLS_TOTAL=$(jq 'length' "$TMP/skills.json")
SKILLS_ENABLED=$(jq '[.[] | select(.enabled)] | length' "$TMP/skills.json")
SKILLS_LIVE=$(jq '[.[] | select(.enabled and .resolves and .has_skill_md)] | length' "$TMP/skills.json")
PLUGINS_INSTALLED=$(jq 'length' "$TMP/installed.json")
PLUGINS_ENABLED=$(jq '[.[] | select(.enabled)] | length' "$TMP/installed.json")
PLUGIN_SKILLS=$(jq '[.[].skills] | add // 0' "$TMP/installed.json")
# "config 있음" = skills/agents/settings.json 중 하나라도 있다. settings.json 유무만 보면
# 스킬만 심볼릭 링크로 꽂아둔 프로젝트(예: work/unboxx/unboxx)가 전부 빠진다.
PROJECTS_WITH_CONFIG=$(jq '[.[] | select(.has_settings or .skills>0 or .agents>0)] | length' "$TMP/projects.json")
PROJECTS_SCANNED=$(jq 'length' "$TMP/projects.json")

TOTALS_JSON=$(jq -n -c \
  --argjson skills "$SKILLS_TOTAL" --argjson skills_enabled "$SKILLS_ENABLED" --argjson skills_live "$SKILLS_LIVE" \
  --argjson plugins_installed "$PLUGINS_INSTALLED" --argjson plugins_enabled "$PLUGINS_ENABLED" \
  --argjson plugin_skills "$PLUGIN_SKILLS" --argjson repo_entries "$REPO_ENTRIES_TOTAL" \
  --argjson projects_with_config "$PROJECTS_WITH_CONFIG" --argjson projects_scanned "$PROJECTS_SCANNED" \
  '{skills:$skills, skills_enabled:$skills_enabled, skills_live:$skills_live,
    plugins_installed:$plugins_installed, plugins_enabled:$plugins_enabled, plugin_skills:$plugin_skills,
    repo_entries:$repo_entries, projects_with_config:$projects_with_config, projects_scanned:$projects_scanned}')

# ── 최종 조립 ──────────────────────────────────────────────────────────
mkdir -p "$(dirname "$OUT")" 2>/dev/null

jq -n -c \
  --arg scanned_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --arg claude_home "$HOME_DIR" --argjson marketplace_repo "$REPO_PATH_ROOTS" --arg projects_dir "$PROJECTS_DIR" \
  --slurpfile skills "$TMP/skills.json" --slurpfile bundles "$TMP/bundles.json" \
  --slurpfile marketplaces "$TMP/marketplaces.json" --slurpfile installed "$TMP/installed.json" \
  --slurpfile cache_versions "$TMP/cache_versions.json" --argjson orphan_dirs "$ORPHANS_JSON" \
  --argjson repo "$REPO_JSON" --slurpfile projects "$TMP/projects.json" --slurpfile findings "$TMP/findings.json" \
  --argjson totals "$TOTALS_JSON" \
  '{
    schema: 1,
    scanned_at: $scanned_at,
    roots: {claude_home:$claude_home, marketplace_repo:$marketplace_repo, projects_dir:$projects_dir},
    skills: $skills[0],
    bundles: $bundles[0],
    plugins: {marketplaces:$marketplaces[0], installed:$installed[0], cache_versions:$cache_versions[0],
              orphan_marketplace_dirs:$orphan_dirs},
    repo: $repo,
    projects: $projects[0],
    findings: $findings[0],
    totals: $totals
  }' > "$OUT"

if [ "$QUIET" -eq 1 ]; then
  echo "$OUT"
else
  BROKEN=$(jq '[.findings[] | select(.severity=="broken")] | length' "$OUT")
  MISMATCH=$(jq '[.findings[] | select(.severity=="mismatch")] | length' "$OUT")
  HEAVY=$(jq '[.findings[] | select(.severity=="heavy")] | length' "$OUT")
  echo "스캔 완료: skills ${SKILLS_TOTAL} (live ${SKILLS_LIVE}) · plugins ${PLUGINS_INSTALLED}/${PLUGINS_ENABLED} enabled · repo entries ${REPO_ENTRIES_TOTAL} · projects ${PROJECTS_SCANNED}"
  echo "findings: broken ${BROKEN} · mismatch ${MISMATCH} · heavy ${HEAVY}"
  echo "저장: $OUT"
fi
