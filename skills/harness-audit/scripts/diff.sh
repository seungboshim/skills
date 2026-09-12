#!/usr/bin/env bash
# harness-audit/diff.sh — findings.json 스냅샷 두 개를 비교해 새로 생긴/사라진/그대로인
# finding 과 totals 변화를 보여준다. 읽기 전용이다.
#
#   ./diff.sh <이전.json> <이후.json>
#   ./diff.sh                 # 인자 없으면 ~/.claude/harness-audit 에서 최근 두 개를 자동으로 고른다
#   ./diff.sh --json          # 사람이 읽는 텍스트 대신 JSON 으로 낸다

set -uo pipefail
export LC_ALL="${LC_ALL:-en_US.UTF-8}"

DIR="$HOME/.claude/harness-audit"
JSONOUT=0
ARGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --json) JSONOUT=1; shift ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) ARGS+=("$1"); shift ;;
  esac
done

command -v jq >/dev/null 2>&1 || { echo "jq 가 필요하다: brew install jq" >&2; exit 1; }

if [ "${#ARGS[@]}" -ge 2 ]; then
  OLD="${ARGS[0]}"; NEW="${ARGS[1]}"
elif [ "${#ARGS[@]}" -eq 1 ]; then
  echo "이전/이후 두 파일을 다 줘야 한다. 하나만 쓰려면 아예 인자 없이 자동 선택에 맡겨라." >&2
  exit 2
else
  FILES=$(ls -1 "$DIR"/findings-*.json 2>/dev/null | sort)
  N=$(printf '%s\n' "$FILES" | grep -c . || true)
  if [ "${N:-0}" -lt 2 ]; then
    echo "비교할 스냅샷이 모자란다 ($DIR 에 findings-*.json ${N:-0}개). scan.sh 를 두 번 이상 돌려라." >&2
    exit 1
  fi
  OLD=$(printf '%s\n' "$FILES" | tail -2 | head -1)
  NEW=$(printf '%s\n' "$FILES" | tail -1)
fi

[ -f "$OLD" ] || { echo "파일이 없다: $OLD" >&2; exit 1; }
[ -f "$NEW" ] || { echo "파일이 없다: $NEW" >&2; exit 1; }
jq -e . "$OLD" >/dev/null 2>&1 || { echo "유효한 JSON 이 아니다: $OLD" >&2; exit 1; }
jq -e . "$NEW" >/dev/null 2>&1 || { echo "유효한 JSON 이 아니다: $NEW" >&2; exit 1; }

OLD_IDS=$(jq -r '.findings[]?.id // empty' "$OLD" 2>/dev/null | sort -u)
NEW_IDS=$(jq -r '.findings[]?.id // empty' "$NEW" 2>/dev/null | sort -u)

NEW_ONLY=$(comm -13 <(printf '%s\n' "$OLD_IDS") <(printf '%s\n' "$NEW_IDS") | sed '/^$/d')
GONE_ONLY=$(comm -23 <(printf '%s\n' "$OLD_IDS") <(printf '%s\n' "$NEW_IDS") | sed '/^$/d')
SAME=$(comm -12 <(printf '%s\n' "$OLD_IDS") <(printf '%s\n' "$NEW_IDS") | sed '/^$/d')

NEW_COUNT=$(printf '%s\n' "$NEW_ONLY" | grep -c . || true)
GONE_COUNT=$(printf '%s\n' "$GONE_ONLY" | grep -c . || true)
SAME_COUNT=$(printf '%s\n' "$SAME" | grep -c . || true)

TOTALS_DIFF=$(jq -n --slurpfile o "$OLD" --slurpfile n "$NEW" '
  (($o[0].totals) // {}) as $ot | (($n[0].totals) // {}) as $nt |
  (([$ot, $nt] | map(keys) | add // []) | unique) as $ks |
  [$ks[] | {key:., old:($ot[.] // 0), new:($nt[.] // 0), delta:(($nt[.] // 0) - ($ot[.] // 0))}]
' 2>/dev/null)
[ -n "$TOTALS_DIFF" ] || TOTALS_DIFF='[]'

if [ "$JSONOUT" -eq 1 ]; then
  NEW_JSON=$(printf '%s\n' "$NEW_ONLY" | jq -R 'select(length>0)' | jq -s -c '.')
  GONE_JSON=$(printf '%s\n' "$GONE_ONLY" | jq -R 'select(length>0)' | jq -s -c '.')
  jq -n -c --arg old "$OLD" --arg new "$NEW" \
        --argjson new_findings "$NEW_JSON" --argjson gone_findings "$GONE_JSON" \
        --argjson unchanged_count "${SAME_COUNT:-0}" --argjson totals "$TOTALS_DIFF" \
        '{old:$old, new:$new, new_findings:$new_findings, gone_findings:$gone_findings,
          unchanged_count:$unchanged_count, totals:$totals}'
  exit 0
fi

echo "비교: $(basename "$OLD") → $(basename "$NEW")"
echo

echo "새로 생긴 항목 (${NEW_COUNT:-0}):"
if [ "${NEW_COUNT:-0}" -gt 0 ]; then
  printf '%s\n' "$NEW_ONLY" | while IFS= read -r id; do
    [ -n "$id" ] || continue
    rule=$(jq -r --arg id "$id" '[.findings[] | select(.id==$id)][0].rule // "?"' "$NEW")
    sev=$(jq -r --arg id "$id" '[.findings[] | select(.id==$id)][0].severity // "?"' "$NEW")
    echo "  + $id ($rule, $sev)"
  done
else
  echo "  (없음)"
fi

echo
echo "사라진 항목 (${GONE_COUNT:-0}):"
if [ "${GONE_COUNT:-0}" -gt 0 ]; then
  printf '%s\n' "$GONE_ONLY" | while IFS= read -r id; do
    [ -n "$id" ] || continue
    rule=$(jq -r --arg id "$id" '[.findings[] | select(.id==$id)][0].rule // "?"' "$OLD")
    sev=$(jq -r --arg id "$id" '[.findings[] | select(.id==$id)][0].severity // "?"' "$OLD")
    echo "  - $id ($rule, $sev)"
  done
else
  echo "  (없음)"
fi

echo
echo "그대로인 항목: ${SAME_COUNT:-0}건"

echo
echo "totals 변화:"
printf '%s' "$TOTALS_DIFF" | jq -r '.[] | "\(.key): \(.old) → \(.new) (" + (if .delta>=0 then "+" else "" end) + (.delta|tostring) + ")"'
