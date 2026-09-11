#!/bin/zsh
set -euo pipefail

MARKETPLACE_ROOT="${0:A:h}"
PLUGIN_ROOT="${MARKETPLACE_ROOT}/plugins/nodongyo-pet"
SOURCE_APP="${PLUGIN_ROOT}/assets/NodongyoPet.app"
DESTINATION_APP="${HOME}/Applications/NodongyoPet.app"

if [[ ! -d "${SOURCE_APP}" ]]; then
  echo "NodongyoPet.app이 패키지에 없습니다. 배포 ZIP을 다시 받아주세요."
  exit 1
fi

mkdir -p "${HOME}/Applications"
ditto "${SOURCE_APP}" "${DESTINATION_APP}"
/usr/bin/python3 "${PLUGIN_ROOT}/scripts/petctl.py" seed "${PLUGIN_ROOT}/assets/default-pets"

codex plugin marketplace add "${MARKETPLACE_ROOT}" --json || true
codex plugin add nodongyo-pet@personal --json || {
  echo "플러그인이 이미 설치되어 있다면 Codex에서 기존 노동요정을 제거한 뒤 이 파일을 다시 실행해주세요."
  exit 1
}

open "${DESTINATION_APP}"
echo
echo "설치 완료. Codex를 새로고침한 뒤 '\$nodongyo-pet' 또는 '노동요정 소환'이라고 말해보세요."
echo "처음 한 번은 Codex의 /hooks 화면에서 노동요정 훅을 검토하고 신뢰해야 자동 상태 전환이 켜집니다."
