#!/bin/bash
# The runs on GitHub from a terminal. Needs gh.
#   github.sh start "PAIRS" "TOURS" [TRICKS] [CHEESE]   start a run; "none" leaves something out
#   github.sh runs                                      the last runs
#   github.sh run RUN                                   the jobs of a run and what is going on there
#   github.sh log JOB...                                what the driver says in a job
#   github.sh pictures RUN FOLDER                       all pictures and logs of a run
set -euo pipefail
cheese=repos/schlosserleo/cheese-tests/actions
what="${1:?start, runs, run, log or pictures}"; shift
case "$what" in
  start)
    gh api -X POST "$cheese/workflows/play.yml/dispatches" -f ref=main -f "inputs[pairs]=${1:-none}" \
      -f "inputs[tours]=${2:-none}" -f "inputs[tricks]=${3:-takeback,elsewhere,close,kill,cut,blink,rematch}" \
      -f "inputs[cheese]=${4:-master}"
    sleep 4; "$0" runs | head -1 ;;
  runs) gh api "$cheese/runs?per_page=10" -q '.workflow_runs[]|[.id,.display_title,.status,.conclusion]|@tsv' ;;
  run) gh api "$cheese/runs/$1/jobs?per_page=100" -q '.jobs[]|[.id,.name,.status,.conclusion,
    ([.steps[]|select(.status=="in_progress" or .conclusion=="failure")|.name[:60]]|join(", "))]|@tsv' ;;
  log)
    for job in "$@"; do
      echo "== $job"
      gh api "$cheese/jobs/$job/logs" | cut -c30- |
        grep -E "^[0-9:]{8} \[|^FAILED|^Expected|^In the data|^E: |error:" | grep -v '^##' | cut -c1-900 || true
    done ;;
  pictures)
    mkdir -p "$2"
    gh api "$cheese/runs/$1/artifacts?per_page=100" -q '.artifacts[]|select(.name|startswith("app-")|not)|[.id,.name]|@tsv' |
      while read -r id name; do
        gh api "$cheese/artifacts/$id/zip" > "$2/$name.zip"
        mkdir -p "$2/$name"; unzip -qo "$2/$name.zip" -d "$2/$name"; rm "$2/$name.zip"
      done
    find "$2" -type f ;;
esac
