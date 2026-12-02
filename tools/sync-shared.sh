#!/bin/sh
# Copy canonical scripts from shared/scripts into each skill that uses them.
# Each skill must stay self-contained (users may copy a single skill folder),
# so shared scripts are duplicated; this keeps the copies identical.
#
# usage: tools/sync-shared.sh          copy shared scripts into skills
#        tools/sync-shared.sh --check  exit 1 if any copy differs (for CI)
set -eu

usage() {
  echo "usage: tools/sync-shared.sh [--check]"
  echo "  (no flag)  copy shared/scripts/* into the skills that use them"
  echo "  --check    report drift and exit 1 if any copy differs"
}

mode=sync
case "${1:-}" in
  '') ;;
  --check) mode=check ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

root=$(cd "$(dirname "$0")/.." && pwd)
shared="$root/shared/scripts"
skills="$root/plugins/dev-workflow/skills"

# script:skill,skill,...
MAP="
load_config.py:pr-review,commit,open-pr,investigate-bug,configure
save_config.py:commit,open-pr,investigate-bug,configure
setup_status.py:investigate-bug,configure
detect_host.py:pr-review,open-pr,investigate-bug
scan_secrets.py:pr-review,commit,open-pr,investigate-bug
validate_message.py:commit,open-pr,investigate-bug
detect_ticket.py:commit,open-pr,investigate-bug
"

drift=0
for entry in $MAP; do
  script=${entry%%:*}
  targets=${entry#*:}
  src="$shared/$script"
  if [ ! -f "$src" ]; then
    echo "missing canonical script: $src" >&2
    exit 2
  fi
  old_ifs=$IFS
  IFS=,
  for skill in $targets; do
    dest="$skills/$skill/scripts/$script"
    if [ "$mode" = check ]; then
      if ! cmp -s "$src" "$dest"; then
        echo "out of sync: $dest (run tools/sync-shared.sh)" >&2
        drift=1
      fi
    else
      mkdir -p "$skills/$skill/scripts"
      cp "$src" "$dest"
      chmod 755 "$dest"
      echo "synced $script -> $skill"
    fi
  done
  IFS=$old_ifs
done

if [ "$mode" = check ]; then
  if [ "$drift" -ne 0 ]; then
    exit 1
  fi
  echo "shared scripts in sync"
fi
