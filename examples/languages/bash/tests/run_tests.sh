#!/usr/bin/env bash
# Minimal test harness: each test runs in its own temporary directory.
set -Eeuo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
script="$here/../scripts/archive_dir.sh"
# Run through bash so the tests do not depend on the executable bit surviving checkout.
archive() { bash "$script" "$@"; }
pass=0
fail=0

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT

run_test() {
  local name="$1"
  local dir="$work/$name"
  mkdir -p -- "$dir"
  if ( cd "$dir" && "$name" ) >"$dir.log" 2>&1; then
    pass=$((pass + 1)); printf 'ok   %s\n' "$name"
  else
    fail=$((fail + 1)); printf 'FAIL %s\n' "$name"; sed 's/^/     /' "$dir.log"
  fi
}

expect_status() {
  local want="$1"; shift
  local got=0
  "$@" >/dev/null 2>&1 || got=$?
  [[ "$got" -eq "$want" ]] || { printf 'expected exit %s, got %s: %s\n' "$want" "$got" "$*" >&2; return 1; }
}

test_archives_awkward_file_names() {
  mkdir src
  : > "src/plain.txt"; : > "src/with space.txt"; : > "src/-dash.txt"; : > $'src/new\nline.txt'
  archive src out.tar.gz
  local listing; listing="$(tar -tzf out.tar.gz)"
  [[ "$listing" == *"with space.txt"* && "$listing" == *"-dash.txt"* && "$listing" == *"line.txt"* ]]
}

test_refuses_to_overwrite() {
  mkdir src; echo old > out.tar.gz
  expect_status 3 archive src out.tar.gz
  [[ "$(cat out.tar.gz)" == old ]]
}

test_missing_or_wrong_arguments() {
  expect_status 2 archive
  expect_status 2 archive only-one
  expect_status 2 archive a b c
}

test_source_must_be_a_real_directory() {
  : > file; ln -s . link-to-dir; mkdir real
  expect_status 3 archive file out1.tar.gz
  expect_status 3 archive link-to-dir out2.tar.gz
  expect_status 3 archive missing out3.tar.gz
  expect_status 3 archive real nodir/out4.tar.gz
}

test_option_like_source_is_not_parsed_as_an_option() {
  mkdir -- ./-src; : > ./-src/f
  expect_status 0 archive -- -src out.tar.gz
  tar -tzf out.tar.gz | grep -q '/f$\|^f$'
}

test_failed_archive_leaves_no_destination_and_no_temp_file() {
  mkdir src; : > src/secret; chmod 000 src/secret
  if [[ "$(id -u)" -eq 0 ]]; then
    # root can read everything; simulate failure with a fake tar earlier on PATH
    mkdir bin; printf '#!/bin/sh\nexit 1\n' > bin/tar; chmod +x bin/tar
    PATH="$PWD/bin:$PATH" expect_status 4 archive src out.tar.gz
  else
    expect_status 4 archive src out.tar.gz
  fi
  [[ ! -e out.tar.gz ]]
  [[ -z "$(find . -maxdepth 1 -name '.archive.*')" ]]
  chmod 644 src/secret
}

test_runs_from_any_working_directory() {
  mkdir src sub; : > src/a
  ( cd sub && archive ../src ../out.tar.gz )
  [[ -s out.tar.gz ]]
}

test_interrupt_cleans_up_the_temporary_file() {
  mkdir src bin
  # A slow fake tar lets us signal the script mid-run.
  printf '#!/bin/sh\nsleep 5\n' > bin/tar; chmod +x bin/tar
  PATH="$PWD/bin:$PATH" bash "$script" src out.tar.gz &
  local pid=$!
  sleep 0.5
  kill -TERM "$pid"
  wait "$pid" || true
  [[ ! -e out.tar.gz ]]
  [[ -z "$(find . -maxdepth 1 -name '.archive.*')" ]]
}

for t in $(declare -F | awk '{print $3}' | grep '^test_'); do run_test "$t"; done
printf '\n%s passed, %s failed\n' "$pass" "$fail"
[[ "$fail" -eq 0 ]]
