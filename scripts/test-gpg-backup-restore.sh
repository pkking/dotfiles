#!/usr/bin/env bash
set -euo pipefail

for command in age gpg tar; do
  if ! command -v "$command" >/dev/null 2>&1; then
    if [ -n "${CI:-}" ] || [ "${REQUIRE_TOOLS:-}" = 1 ]; then
      echo "FAIL: required command '$command' not found; GPG backup restore regression test cannot run in CI/required mode" >&2
      exit 1
    fi
    echo "SKIP: required command '$command' not found; GPG backup restore regression test not run"
    exit 0
  fi
done

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/gpg-backup-restore.XXXXXX")"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

export GNUPGHOME="$TMP_DIR/gnupg"
mkdir -m 700 "$GNUPGHOME"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

pass() {
  echo "PASS: $*"
}

# Create only disposable fixtures and keys under the temporary directory.
printf 'throwaway private key fixture\n' >"$TMP_DIR/private.asc"
printf 'throwaway revocation fixture\n' >"$TMP_DIR/revocation.rev"
printf '%s\n' 'throwaway-gpg-passphrase' >"$TMP_DIR/passphrase"

age-keygen -o "$TMP_DIR/age-identity" >/dev/null 2>&1
age-keygen -y "$TMP_DIR/age-identity" >"$TMP_DIR/age-recipient"
age-keygen -o "$TMP_DIR/wrong-age-identity" >/dev/null 2>&1

# Match the documented tar -> GPG symmetric -> age encryption pipeline.
tar -C "$TMP_DIR" -cf - private.asc revocation.rev |
  gpg --batch --pinentry-mode loopback --symmetric --cipher-algo AES256 \
    --passphrase-file "$TMP_DIR/passphrase" |
  age -r "$(<"$TMP_DIR/age-recipient")" -o "$TMP_DIR/backup.tar.gpg.age"

# Restore in reverse order, matching the README's layered decryption chain.
mkdir "$TMP_DIR/restored"
age -d -i "$TMP_DIR/age-identity" "$TMP_DIR/backup.tar.gpg.age" |
  gpg --batch --pinentry-mode loopback --decrypt \
    --passphrase-file "$TMP_DIR/passphrase" |
  tar -x -C "$TMP_DIR/restored"
cmp -s "$TMP_DIR/private.asc" "$TMP_DIR/restored/private.asc" ||
  fail "private.asc did not restore byte-identically"
cmp -s "$TMP_DIR/revocation.rev" "$TMP_DIR/restored/revocation.rev" ||
  fail "revocation.rev did not restore byte-identically"
pass "encrypted backup restores both members byte-identically"

if age -d -i "$TMP_DIR/wrong-age-identity" "$TMP_DIR/backup.tar.gpg.age" \
    >/dev/null 2>&1; then
  fail "backup unexpectedly decrypted with the wrong age identity"
fi
pass "backup is decryptable only with the throwaway age identity"

# Generate an isolated throwaway OpenPGP key and export only its public part.
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
  'GPG backup restore regression <gpg-backup-restore@example.invalid>' ed25519 sign 0 \
  >/dev/null 2>&1
fingerprint="$(gpg --batch --with-colons --list-keys \
  'gpg-backup-restore@example.invalid' | awk -F: '$1 == "fpr" {print $10; exit}')"
[ -n "$fingerprint" ] || fail "could not find throwaway public-key fingerprint"
gpg --batch --armor --export "$fingerprint" >"$TMP_DIR/public.asc"

sed '0,/^-----BEGIN PGP PUBLIC KEY BLOCK-----/s//:-----BEGIN PGP PUBLIC KEY BLOCK-----/' \
  "$TMP_DIR/public.asc" >"$TMP_DIR/colon-prefixed.asc"
if gpg --batch --import-options show-only --import \
    "$TMP_DIR/colon-prefixed.asc" >/dev/null 2>&1; then
  fail "GnuPG unexpectedly accepted the colon-prefixed armor header"
fi
pass "show-only import rejects the colon-prefixed armor header"

sed 's/^://' "$TMP_DIR/colon-prefixed.asc" >"$TMP_DIR/colon-removed.asc"
gpg --batch --import-options show-only --import \
  "$TMP_DIR/colon-removed.asc" >/dev/null 2>&1 ||
  fail "show-only import rejected the armor after removing the leading colon"
pass "show-only import accepts the armor after removing the leading colon"

echo "PASS: GPG backup restore regression test completed"
