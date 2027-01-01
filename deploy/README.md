# VBert on a Mac

Use a trusted private network without router port forwarding. Install Docker Desktop,
enable its CLI and make OpenSSL 3 available on PATH. From the project root:

```bash
bash deploy/prepare.sh
docker compose --env-file .env.compose up -d --build --force-recreate
```

The script generates .env.compose (IP and Unix IDs) and leaves .env.langgraph alone.
Never commit either file. Use the same explicit --env-file argument for every Compose
command, including automated deployments. Keep credentials and data on each host.

By default the script uses en0. Pass a different local private IPv4 address if needed.
VBert listens on that address on port 8443. Keep the Mac awake and Docker running.
The current web app stores drafts only. It never calls a model.

## Accounts

On a fresh installation create each local account once, entering a unique password
of at least 16 characters at the prompt. Save it in a password manager.

```bash
docker compose --env-file .env.compose exec web python accounts.py mella
docker compose --env-file .env.compose exec web python accounts.py daniel
```

There is no public signup. These are VBert logins only. Marketplace access is not
connected. Each article belongs to the signed-in user. SQLite stores salted scrypt
hashes. Sessions live in one web process for up to 12 hours and end on logout or
restart. Run one worker. To reset a password run the account command with --reset
and then restart web to invalidate active sessions.

Existing pre-account articles stay unassigned and hidden until an administrator
explicitly assigns them. Back up the database first. For example, to assign all
remaining unowned rows to mella, run:

```bash
docker compose --env-file .env.compose exec web python -c "import accounts; accounts.initialize('mella')"
```

## First connection

1. Send only `.local/VBert.cer` to each iPhone via AirDrop. Install the profile
   in Settings, then enable full trust in General > About > Certificate Trust Settings.
   Only trust the certificate you created. A trusted root can authenticate other sites too.
2. Open the HTTPS address printed by the script in Safari and sign in.
   Do not bypass certificate warnings. Only local development offers API docs.

Keep the whole .local directory private. Never send root.key or the runtime directory
to another device. Only the server certificate and key are mounted in the container.
For a new IP or before the 180-day server certificate expires, repeat the initial
prepare and up commands. Keep the same root. It expires after five years. A fresh setup
on another Mac generates a different root. Install that public certificate once per phone
and remove the old profile when the old server is retired.

## Apple Passwords on Mac and iPhone

1. Enable [iCloud Passwords and Keychain](https://support.apple.com/de-de/109016)
   on the Mac and iPhone using the same Apple Account for that person.
2. In Passwords on the Mac, add a login using the full HTTPS URL printed by
   `deploy/prepare.sh` (including port 8443), the VBert username and its password.
   Use a separate entry for each server. Keep each person's login in their own vault.
3. On the iPhone, open that URL in Safari, select the saved login and confirm
   AutoFill with Face ID or the device passcode. Check the username below the list.
4. Update the saved URL after an IP change. A fresh Mac mini installation has its
   own accounts and certificate. Follow First connection again.

## Change a password

Generate a new unique password in your password manager. Replace `mella` with
the intended account. Enter the password only at the hidden prompts.

```bash
docker compose --env-file .env.compose exec web python accounts.py mella --reset
docker compose --env-file .env.compose restart web
```

Restarting signs out both users. Update the saved login and verify it on the iPhone.
Resetting an account does not update any old bootstrap file under `.local/accounts/`.

## Operations

```bash
docker compose --env-file .env.compose ps
docker compose --env-file .env.compose logs --tail 50 web
docker compose --env-file .env.compose down
```

The host data directory persists across container recreation. Stop all VBert processes
before copying data as a consistent backup. Keep test and production data separate.
Never expose the local development entry point api:app on the LAN.
