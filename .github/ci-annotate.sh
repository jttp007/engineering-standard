#!/usr/bin/env bash
# Temporary helper while the Dart and Flutter jobs are first brought up: the
# job logs need a signed-in reader, but check-run annotations are public, so
# a failing command's output (or a generated file) is repeated as annotations.
#   ci-annotate.sh run TITLE COMMAND...   run COMMAND; on failure annotate its output
#   ci-annotate.sh file TITLE PATH        annotate the contents of PATH as notices
set -u

emit() { # level title text
  local level=$1 title=$2 text=$3 size=3000 part=1 offset=0 chunk
  while [ "$offset" -lt "${#text}" ] && [ "$part" -le 9 ]; do
    chunk=${text:$offset:$size}
    chunk=${chunk//'%'/'%25'}
    chunk=${chunk//$'\r'/'%0D'}
    chunk=${chunk//$'\n'/'%0A'}
    printf '::%s title=%s (part %d)::%s\n' "$level" "$title" "$part" "$chunk"
    offset=$((offset + size))
    part=$((part + 1))
  done
}

mode=$1 title=$2
shift 2
case "$mode" in
  run)
    output=$("$@" 2>&1)
    status=$?
    printf '%s\n' "$output"
    if [ "$status" -ne 0 ]; then
      emit error "$title" "$(printf '%s' "$output" | tail -c 25000)"
    fi
    exit "$status"
    ;;
  file)
    emit notice "$title" "$(cat "$1")"
    ;;
esac
