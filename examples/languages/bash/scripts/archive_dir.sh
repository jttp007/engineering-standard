#!/usr/bin/env bash
# Create a gzip tar archive of a directory atomically.
# Usage: archive_dir.sh [--] SOURCE_DIR DEST.tar.gz
# Exit codes: 0 success, 2 usage error, 3 refused (unsafe or existing target), 4 archive failed.
# Requires: bash 4.4+, GNU or BSD tar, mktemp.
set -Eeuo pipefail
IFS=$'\n\t'

readonly PROG="${0##*/}"

usage() { printf 'usage: %s [--] SOURCE_DIR DEST.tar.gz\n' "$PROG" >&2; }
die() { local code="$1"; shift; printf '%s: %s\n' "$PROG" "$*" >&2; exit "$code"; }

tmp=""
cleanup() { [[ -n "$tmp" && -e "$tmp" ]] && rm -f -- "$tmp"; return 0; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

main() {
  [[ "${1:-}" == "--" ]] && shift
  [[ $# -eq 2 ]] || { usage; exit 2; }
  local src="$1" dest="$2"

  [[ "$src" != -* || -d "$src" ]] || die 2 "source must not look like an option: $src"
  [[ -d "$src" && ! -L "$src" ]] || die 3 "source is not a real directory: $src"
  [[ ! -e "$dest" && ! -L "$dest" ]] || die 3 "destination already exists: $dest"

  local dest_dir
  dest_dir="$(dirname -- "$dest")"
  [[ -d "$dest_dir" && -w "$dest_dir" ]] || die 3 "destination directory is not writable: $dest_dir"

  # Create the temporary file next to the destination so the final mv is an atomic rename.
  tmp="$(mktemp -- "$dest_dir/.archive.XXXXXX")"

  # -C and -- keep odd file names (spaces, leading dashes, newlines) as data.
  if ! tar -czf "$tmp" -C "$src" -- . ; then
    die 4 "tar failed"
  fi
  mv -n -- "$tmp" "$dest"
  tmp=""
  printf 'created %s\n' "$dest"
}

main "$@"
