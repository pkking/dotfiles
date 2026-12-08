# GPG key backup

Encrypted backup of the GPG key used for the Debian Developer application.

Nothing under `backup/` is applied by `chezmoi apply`: `.chezmoiroot` points to `dotfiles/`, so this directory stays outside the chezmoi source state.

## Files

| File | Contents | Protection |
| --- | --- | --- |
| `public-key-<FPR>.asc` | Public key | None needed |
| `private-key-<FPR>.tar.gpg.age` | Tar archive with `private.asc` (secret key export) and `revocation.rev` (revocation certificate) | Passphrase (GnuPG AES256 symmetric encryption), then age with the recipients from the chezmoi config |

- Fingerprint: `CDD9DD021DDB5943C333C9A779C5D7E0098E23F2`
- User ID: `lichaoran <pkwarcraft@gmail.com>`
- Created 2026-12-05, expires 2028-12-04

GnuPG exports secret keys without passphrase protection. The passphrase layer on the archive is therefore the only passphrase protection of the backup: if the backup passphrase is lost, the backup cannot be restored. The archive is encrypted to the age recipients configured in `dotfiles/dot_config/chezmoi/chezmoi.yaml.tmpl` at creation time; if any recipient identity is rotated, re-encrypt the backup using the creation command shape (`tar ... | gpg --symmetric ... | age -r ...`) before discarding the old identity.

## Restore on a new machine

Requirements: the machine's chezmoi age identity (`~/.config/chezmoi/key.txt`) and the backup passphrase.

```bash
cd ~/.local/share/chezmoi
mkdir -m 700 /tmp/gnupg-restore
chezmoi decrypt backup/gnupg/private-key-<FPR>.tar.gpg.age | gpg --decrypt | tar -x -C /tmp/gnupg-restore
gpg --import /tmp/gnupg-restore/private.asc
gpg --list-secret-keys CDD9DD021DDB5943C333C9A779C5D7E0098E23F2
shred -u /tmp/gnupg-restore/private.asc
rm -rf /tmp/gnupg-restore
```

On tmpfs and copy-on-write filesystems, `shred` cannot guarantee physical overwrite; deleting the entire mode-700 temporary directory with `rm -rf` is the effective cleanup step.

After the import, check that the restored key is protected by a passphrase. If GnuPG did not ask for one, set it with `gpg --edit-key CDD9DD021DDB5943C333C9A779C5D7E0098E23F2` and the `passwd` command.

`revocation.rev` is only for a lost or compromised key. The raw `gpg --gen-revoke` output prefixes its armor header with a colon as GnuPG's anti-accident marker; remove only that leading colon on the first armor line before importing:

```bash
sed 's/^://' revocation.rev | gpg --import
```

Importing and publishing a revocation certificate is irreversible: once published, the key becomes unusable for signing and encryption. If the secret key is still available, it is better to generate a fresh revocation certificate with an explicit reason. The regression test in `scripts/test-gpg-backup-restore.sh` checks this colon-handling pipeline.

## Verify the backup

```bash
chezmoi decrypt backup/gnupg/private-key-<FPR>.tar.gpg.age | gpg --decrypt >/dev/null
```

This asks for the backup passphrase. It succeeds when the age identity of the machine and the backup passphrase both still work. The encrypted archive contents (`private.asc` and `revocation.rev`) cannot be listed or verified without the GPG passphrase: age-layer decryption and opening the GPG layer are separate checks, and only the latter proves the tar contents are intact.
