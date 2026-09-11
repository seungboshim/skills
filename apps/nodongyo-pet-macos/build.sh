#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="${0:A:h}"
REPO_ROOT="${SCRIPT_DIR:h:h}"
OUTPUT_APP="${1:-${REPO_ROOT}/skillthon/dist/NodongyoPet.app}"
DEFAULT_PETS="${REPO_ROOT}/plugins/nodongyo-pet/assets/default-pets"
BUILD_CACHE="${REPO_ROOT}/skillthon/.build/nodongyo-pet-module-cache"
EMBEDDED_APP="${REPO_ROOT}/plugins/nodongyo-pet/assets/NodongyoPet.app"

mkdir -p "${OUTPUT_APP}/Contents/MacOS" "${OUTPUT_APP}/Contents/Resources" "${BUILD_CACHE}"
swiftc \
  -O \
  -module-cache-path "${BUILD_CACHE}" \
  -framework AppKit \
  "${SCRIPT_DIR}/Sources/main.swift" \
  -o "${OUTPUT_APP}/Contents/MacOS/NodongyoPet"
cp "${SCRIPT_DIR}/Info.plist" "${OUTPUT_APP}/Contents/Info.plist"

if [[ -d "${DEFAULT_PETS}" ]]; then
  mkdir -p "${OUTPUT_APP}/Contents/Resources/default-pets"
  ditto "${DEFAULT_PETS}" "${OUTPUT_APP}/Contents/Resources/default-pets"
fi

codesign --force --deep --sign - "${OUTPUT_APP}" >/dev/null
if [[ "${OUTPUT_APP}" != "${EMBEDDED_APP}" ]]; then
  ditto "${OUTPUT_APP}" "${EMBEDDED_APP}"
fi
echo "Built ${OUTPUT_APP}"
