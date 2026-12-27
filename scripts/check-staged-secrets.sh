#!/usr/bin/env bash
set -euo pipefail

warning_paths=$(git diff --cached --name-only --diff-filter=ACMRT -- \
  'dotfiles/dot_config/chezmoi/chezmoi.yaml.tmpl' '.chezmoi.yaml.tmpl')
if [[ -n "$warning_paths" ]]; then
  echo "WARNING: staged chezmoi encryption configuration changed. If recipients changed, run: chezmoi re-add --encrypt" >&2
fi

staged_files=$(git diff --cached --diff-filter=ACMRT --name-only -- '*.age')
[[ -n "$staged_files" ]] || exit 0

while IFS= read -r file; do
  [[ -n "$file" ]] || continue
  # Capture the staged blob before selecting its header, avoiding SIGPIPE for
  # large files when checking only the first two lines.
  if ! staged_content=$(git show ":$file"); then
    echo "ERROR: unable to read staged file: $file" >&2
    exit 1
  fi
  first_line=${staged_content%%$'\n'*}
  if [[ "$staged_content" == *$'\n'* ]]; then
    remainder=${staged_content#*$'\n'}
    second_line=${remainder%%$'\n'*}
    first_lines="$first_line"$'\n'"$second_line"
  else
    first_lines=$first_line
  fi
  if ! grep -Eq 'age-encryption\.org|BEGIN AGE ENCRYPTED' <<<"$first_lines"; then
    echo "ERROR: staged file $file does not appear to use age encryption." >&2
    echo "       Commit blocked; check the file or add it with chezmoi encryption." >&2
    exit 1
  fi
done <<<"$staged_files"
