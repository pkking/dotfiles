# GPG key backup

Encrypted backup of the GPG key used for the Debian Developer application.

Nothing under `backup/` is applied by `chezmoi apply`: `.chezmoiroot` points to `dotfiles/`, so this directory stays outside the chezmoi source state.

## Files

| File | Contents | Protection |
| --- | --- | --- |
| `public-key-CDD9DD021DDB5943C333C9A779C5D7E0098E23F2.asc` | Public key | None needed |
| `private-key-CDD9DD021DDB5943C333C9A779C5D7E0098E23F2.tar.gpg.age` | Tar archive containing `private.asc` and `revocation.rev` | GnuPG AES256 symmetric encryption, then ASCII-armored age encryption |

- Fingerprint: `CDD9DD021DDB5943C333C9A779C5D7E0098E23F2`
- Short key ID: `79C5D7E0098E23F2`
- User ID: `lichaoran <pkwarcraft@gmail.com>`
- Key: ed25519 `[SCA]` primary, with cv25519 `[E]` encryption subkey `CAC3406B22252E74`
- Created 2026-12-05, expires 2028-12-04

GnuPG exports secret keys without passphrase protection. The passphrase layer on the archive is therefore the only passphrase protection of the backup: if the backup passphrase is lost, the backup cannot be restored. The archive is encrypted to the age recipients configured in `dotfiles/dot_config/chezmoi/chezmoi.yaml.tmpl` at creation time; if any recipient identity is rotated, re-encrypt the backup using the creation command shape (`tar ... | gpg --symmetric ... | age -r ...`) before discarding the old identity.

The archive has two encryption layers: age protects the 1591-byte archive, and inside it GnuPG symmetrically encrypts a tar containing `private.asc` and `revocation.rev` with AES256, iterated-and-salted SHA512 S2K, and MDC. The secret key in `private.asc` is itself passphrase-protected (iter+salt S2K, `[v4 protected]`); this backup uses the same passphrase value for the GnuPG layer and key protection, so expect one value to be accepted at both Steps 2 and 3, though those protections can be rotated independently. The age layer's protection is independent of that passphrase.

## Prerequisites

- GnuPG 2.4 and `age` installed.
- A real interactive terminal and an installed, working pinentry program. Check for one with `command -v pinentry pinentry-curses pinentry-gnome3 pinentry-qt pinentry-tty`; if none is present (as can happen with minimal images installed using `apt-get install --no-install-recommends gnupg`), install a pinentry implementation for the environment. Do not run the interactive steps from an agent shell, script, CI, or SSH session without a TTY.
- A container or throwaway environment can be used to rehearse the procedure: mount the backup file read-only. Step 0/1 and the failure modes are non-destructive.
- In the same terminal, set GnuPG's TTY:

  ```bash
  export GPG_TTY=$(tty)
  ```

- The machine's age identity at `~/.config/chezmoi/key.txt`.
- The passphrase used by this backup for both the GnuPG layer and the protected secret key; the same value is needed to decrypt the archive and import the key.

## Restore on a new machine

Run each step separately and check its result before continuing. These commands assume the repository is the current directory.

### Step 0 — check the age identity

```bash
age -d -i ~/.config/chezmoi/key.txt -o /dev/null backup/gnupg/private-key-CDD9DD021DDB5943C333C9A779C5D7E0098E23F2.tar.gpg.age
```

On tmpfs and copy-on-write filesystems, `shred` cannot guarantee physical overwrite; deleting the entire mode-700 temporary directory with `rm -rf` is the effective cleanup step.

After the import, check that the restored key is protected by a passphrase. If GnuPG did not ask for one, set it with `gpg --edit-key CDD9DD021DDB5943C333C9A779C5D7E0098E23F2` and the `passwd` command.

`revocation.rev` is only for a lost or compromised key. The raw `gpg --gen-revoke` output prefixes its armor header with a colon as GnuPG's anti-accident marker; remove only that leading colon on the first armor line before importing:

```bash
sed 's/^://' revocation.rev | gpg --import
```

Importing and publishing a revocation certificate is irreversible: once published, the key becomes unusable for signing and encryption. If the secret key is still available, it is better to generate a fresh revocation certificate with an explicit reason. The regression test in `scripts/test-gpg-backup-restore.sh` checks this colon-handling pipeline.
Enter the age identity passphrase if requested. Success is exit status 0. This checks only the age layer; it does not check the backup passphrase. If age reports `no identity matched any of the recipients`, this machine's identity is not among the recipients in this backup; see [Coverage](#coverage).

### Step 1 — decrypt only the age layer

Create a private working directory. Keep the same shell for the following steps so `$restore_dir` remains set.

```bash
restore_dir=$(mktemp -d)
chmod 700 "$restore_dir"
age -d -i ~/.config/chezmoi/key.txt -o "$restore_dir/backup.gpg" backup/gnupg/private-key-CDD9DD021DDB5943C333C9A779C5D7E0098E23F2.tar.gpg.age
```

Verify that the result is a GnuPG-encrypted packet, not an extracted archive. `file` is the definitive, zero-interaction check; expected output is `PGP symmetric key encrypted data - AES with 256-bit key salted & iterated - SHA512 .`:

```bash
file "$restore_dir/backup.gpg"
```

As an optional secondary check, inspect the packet listing:

```bash
gpg --list-packets "$restore_dir/backup.gpg"
```

This command needs the backup passphrase to descend into the packets. Cancelling the pinentry prompt is fine; the packet listing is still printed. `gpg: decryption failed: Bad session key` during this inspection is expected and harmless — it is not the failure described in Step 2. The listing should identify `symkey enc packet` / `symmetric key encrypted data` and AES256. The file is the GnuPG-encrypted tar; do not import it as a key.

### Step 2 — decrypt the GnuPG symmetric layer

```bash
gpg --output "$restore_dir/k.tar" --decrypt "$restore_dir/backup.gpg"
```

Enter the **backup passphrase** at the pinentry prompt. Verify the archive contents before extracting:

```bash
tar -tvf "$restore_dir/k.tar"
```

It must list exactly `private.asc` and `revocation.rev`.

### Step 3 — extract and import the private key

```bash
tar -xf "$restore_dir/k.tar" -C "$restore_dir"
gpg --import "$restore_dir/private.asc"
```

There are **two separate protected layers** in this procedure: the GnuPG-encrypted archive and the protected secret key. For this backup, the same passphrase value unlocks both, so if Step 2 already accepted a passphrase, try that same value for the import. In a real TTY, pinentry prompts for the key's passphrase during import. In a headless environment, retry with loopback pinentry and a file containing that passphrase:

```bash
gpg --batch --pinentry-mode loopback --passphrase-file <file> --import "$restore_dir/private.asc"
```

Do not treat the import counters or exit status as proof of success: without the key passphrase, GnuPG may exit 0 and report `imported: 1` and `secret keys read: 1` even though the secret key was not imported. Only `gpg --list-secret-keys` showing the `sec`/`ssb` entries verifies success (Step 4). A container or throwaway environment without a TTY can be useful for rehearsing this failure mode; mount the backup read-only.

**Do not** pass `k.tar` to `gpg --import`; the tar is an archive, not OpenPGP key data. **Do not** import `revocation.rev` during a normal restore: importing it revokes the key immediately.

### Step 4 — verify the import and passphrase protection

```bash
gpg --list-secret-keys CDD9DD021DDB5943C333C9A779C5D7E0098E23F2
```

Confirm the fingerprint has both a `sec` primary key and an `ssb` encryption subkey. Verify the secret-key export is passphrase-protected:

```bash
gpg --list-packets "$restore_dir/private.asc"
```

The secret-key packet listing should show `iter+salt S2K` and `[v4 protected]`. As an optional additional check, an empty-passphrase loopback signing attempt should fail with `signing failed: No passphrase given` when the primary key has signing capability. This is the expected result for this backup's ed25519 `[SCA]` primary key. A certification-only primary key instead may report `signing failed: Unusable secret key`; that variant is not itself a problem.

Optionally mark the key ultimately trusted on this machine:

```bash
printf '%s\n' 'CDD9DD021DDB5943C333C9A779C5D7E0098E23F2:6:' | gpg --import-ownertrust
```

### Step 5 — remove temporary plaintext

After verifying the import, remove the extracted secret material and plaintext archive, then the temporary directory:

```bash
shred -u "$restore_dir/private.asc" "$restore_dir/revocation.rev" "$restore_dir/k.tar"
rm -f "$restore_dir/backup.gpg"
rmdir "$restore_dir"
unset restore_dir
```

Do not leave plaintext secret material under `/tmp` (or elsewhere in the temporary restore directory). `backup.gpg` is GnuPG-encrypted, but is removed as well.

## Troubleshooting

| Error | Cause | Fix |
| --- | --- | --- |
| `gpg: decryption failed: Bad session key` during `gpg --list-packets` in Step 1 / Verify-the-backup | Expected and harmless: the backup passphrase was declined or unavailable while inspecting the packets. | No action is needed; `file` is the definitive check for the encrypted GnuPG layer. |
| `gpg: decryption failed: Bad session key` in Step 2 after entering the passphrase | A pinentry/TTY problem (see the `problem with the agent` row), or a genuinely wrong backup passphrase. | Use a real terminal, install/enable pinentry, run `export GPG_TTY=$(tty)`, then retry Step 2; verify the backup passphrase if the problem persists. |
| `gpg: AES256.CFB encrypted data`<br>`gpg: problem with the agent: Timeout`<br>`gpg: problem with the agent: Inappropriate ioctl for device`<br>`gpg: decryption failed: Bad session key` | A TTY/pinentry failure can be misreported as a wrong backup passphrase. Common in an agent shell, script, CI, SSH without a TTY, or with `GPG_TTY` unset; a minimal image may also have no pinentry binary. | Use a real terminal, install/enable pinentry, run `export GPG_TTY=$(tty)`, then retry Step 2. |
| `gpg: error sending to agent: Inappropriate ioctl for device`<br>`gpg: error reading 'private.asc': Inappropriate ioctl for device`<br>`gpg: import from 'private.asc' failed: Inappropriate ioctl for device` | The GPG key's own passphrase was unavailable during import. This can also appear as `No passphrase given` or `Bad passphrase`. GnuPG may still exit 0 and print `imported: 1` / `secret keys read: 1`, while importing no secret key. | Retry Step 3 in a real TTY and answer the key-passphrase prompt, or use the loopback `--passphrase-file` command there. Verify with `gpg --list-secret-keys` showing `sec`/`ssb`; do not rely on counters or exit status. |
| `gpg: no valid OpenPGP data found.` | The tar archive was passed directly to `gpg --import`. | Extract the tar first and import only `private.asc` as in Step 3. |
| `no identity matched any of the recipients` | The age identity on this machine does not match any recipient stanza in the backup. This is not a GPG backup-passphrase error. | Check the identity and recipient coverage in Step 0 and [Coverage](#coverage). |

### Non-interactive use (trusted hosts only)

For scripted or agent use, GnuPG can read the backup passphrase via loopback pinentry, for example:

```bash
gpg --batch --pinentry-mode loopback --passphrase-file <(pass show path/to/backup-passphrase) --output "$restore_dir/k.tar" --decrypt "$restore_dir/backup.gpg"
```

For the Step 3 import in a headless environment, provide the passphrase that protects the imported secret key (the same value used in Step 2 for this backup):

```bash
gpg --batch --pinentry-mode loopback --passphrase-file <file-containing-key-passphrase> --import "$restore_dir/private.asc"
```

Alternatively, use `--passphrase-fd 0` and provide the relevant passphrase on standard input. These methods expose the passphrase through a process argument/environment or stdin and are for trusted hosts only. Prefer the interactive TTY procedure above where possible.

## Verify the backup

This non-destructive check writes the decrypted GnuPG layer only to `/dev/null`:

```bash
age -d -i ~/.config/chezmoi/key.txt backup/gnupg/private-key-CDD9DD021DDB5943C333C9A779C5D7E0098E23F2.tar.gpg.age | gpg --decrypt >/dev/null
```

This asks for the backup passphrase. It succeeds when the age identity of the machine and the backup passphrase both still work. The encrypted archive contents (`private.asc` and `revocation.rev`) cannot be listed or verified without the GPG passphrase: age-layer decryption and opening the GPG layer are separate checks, and only the latter proves the tar contents are intact. It does not import or validate the key; run it in a real TTY with pinentry available.
It proves only that this age identity can decrypt the age layer and that the supplied backup passphrase can decrypt the GnuPG layer. It does not import or validate the key. Run it in a real TTY with pinentry available.

Because one passphrase currently protects both the GnuPG layer and the secret key, a leaked passphrase opens both. When rotating, re-encrypt the GnuPG layer with a passphrase different from the secret key's own; the age layer's protection is independent of both.

## Coverage

The chezmoi configuration lists three age recipients—`debian-13@lcr-u7-3`, `popos home`, and `hk devel`—but this backup contains only two age recipient stanzas. Therefore, at most two of the three machines can decrypt this backup; verify each machine individually with:

```bash
age -d -i ~/.config/chezmoi/key.txt -o /dev/null backup/gnupg/private-key-CDD9DD021DDB5943C333C9A779C5D7E0098E23F2.tar.gpg.age
```

If a machine fails with `no identity matched any of the recipients`, re-encrypt the age layer for all intended recipients from the already-decrypted GnuPG-encrypted tar (`backup.gpg` in the restore procedure), keeping the same GnuPG passphrase-protected layer. Do not change the GnuPG passphrase layer as part of fixing age recipient coverage. When refreshing the backup from an agent-held protected key, validate the secret-key export before archiving: `gpg --export-secret-keys <FPR>` can emit a small stub (observed at 591 bytes, versus about 845–882 bytes for a genuine export) without prompting for a passphrase. Use `gpg --list-packets` to confirm the export contains `iter+salt S2K` / `[v4 protected]` packets; a suspiciously small output is a stub, not a validated secret-key backup.

Keep `revocation.rev` with the backup, but use it only when intentionally revoking this key. A revocation certificate should ideally also be stored somewhere outside this repository.
