# PrivateMind Cloud: Cloudflare Free beta

This is an isolated alternative to the original FastAPI/Ollama Docker Cloud edition. It reuses the existing edition UI from `../frontend` at build time without modifying it. The existing Desktop and Browser Offline deployments are unchanged. Cloudflare hosts the AI inference and encrypted D1 workspaces. Users need only a browser and internet connection, not local Python, Ollama or model installation.

## Setup (Windows PowerShell)

Prerequisites: Node.js 22+ (Node.js 24 recommended), npm, a free Cloudflare account, Wrangler OAuth login, and the D1 database created by the project owner. The supplied Wrangler configuration targets the owner's previously created **privatemind-cloud-db** database. For a different account, create your own D1 database and replace the database ID in wrangler.jsonc.

From the repository root:

```powershell
cd editions/cloudflare
node --test worker.test.mjs
node build.mjs
npx --yes wrangler@4.177.0 d1 execute privatemind-cloud-db --remote --file=./schema.sql
npx --yes wrangler@4.177.0 deploy
```

If prompted for a workers.dev subdomain, choose an available free subdomain. Do not enable a paid plan.

The initial deployed worker will refuse authenticated requests until secrets are configured. Generate a 32-byte random hex key:

```powershell
node -e "console.log(require('node:crypto').randomBytes(32).toString('hex'))"
npx --yes wrangler@4.177.0 secret put CLOUD_KEY
```

Paste the generated 64 hexadecimal characters into the secret prompt, not into code or Git. Store the key securely in a password manager outside the repository. This must remain unchanged across deployments, otherwise saved workspaces and credentials cannot be recovered.

Generate a separate beta invite and store it securely:

```powershell
node -e "console.log(require('node:crypto').randomBytes(24).toString('hex'))"
npx --yes wrangler@4.177.0 secret put BETA_INVITE
```

Paste the generated invitation into the secret prompt. Share this invitation only with trusted testers. Each tester chooses their own email and password; do not share your master password or Cloudflare account credentials. New user registration needs the invitation; existing users only need their credentials. Email verification and password recovery are not implemented.

## Deployment smoke test

Open the workers.dev URL printed by Wrangler. Create a test account with a unique 12+ character password and your beta invitation. Send a short question, sign out, sign back in, and verify saved history. Create a second test account and confirm the first account's chats are not visible. Verify document, memory, and backup workflows with dummy data. Do not use sensitive personal information while testing.

The Worker uses `@cf/meta/llama-3.1-8b-instruct` with at most 256 generated tokens per request. The server enforces a beta cap of 20 accounts, 10 chat attempts per user per UTC day, and 50 total chat attempts per UTC day. Cloudflare's independent free AI, D1 and Worker limits can be reached earlier. Failed inference may count toward the app's cap. There is no paid fallback. Stay on Workers Free.

## Architecture and privacy

- Browser derives a password-equivalent proof with PBKDF2-SHA-256 (600,000 iterations) using an account-specific salt from the Worker. Raw passwords are not sent to the Worker. The proof must be treated as a reusable credential; HTTPS and a trusted frontend are essential.
- Backend stores a server-secret-keyed HMAC verifier, not the raw password-equivalent proof. Login and registration have per-email, per-IP and global attempt caps.
- Sessions have hashed random token records, Secure/HttpOnly/SameSite cookies, and one-hour expiration. Mutating requests require the same origin.
- User data is encrypted per account with AES-256-GCM and HKDF-derived keys. Each authenticated account accesses only its own workspace. The server can decrypt data while processing requests. Emails, usage counters and session metadata are not encrypted.
- Cloudflare Workers AI processes chat prompts on hosted infrastructure. This is **not end-to-end encryption, not local inference, and not offline**. Users who require local inference should use the browser or desktop editions.
- Cloud workspace cap is 128 KiB. The same keyword-based document retrieval, opt-in memory, PrivacyGuard, deletion and portable encrypted JSON backup features are inherited from the existing beta UI. No desktop vault migration.
- Cloudflare quota, Worker CPU limits, availability and model service policies apply. D1 backup and secret retention must be planned independently. Deleted conversations may survive older backups and D1 recovery history.
- Invite-only beta with no email ownership verification, password recovery, dedicated account deletion, comprehensive abuse controls, or independent security review. Do not open registration to the general public until a managed authentication or independently reviewed account flow, privacy notice, and robust abuse controls are in place. This is a demonstration, not production-grade secure SaaS.
- Limits table stores per-day/per-hour counters; maintenance and cleanup should be added for a long-lived deployment.

## Validation

Five Node tests cover invite and credential checks, logout, account isolation, ciphertext storage, stale revision rejection, same-origin/validation protection, salt + PBKDF2 interoperability, mocked AI and per-user quota. Tests emulate D1 with local SQLite; real Cloudflare binding behavior and the actual AI model are not tested by these tests. Frontend production build succeeded. Actual deployment, quota performance, real inference, and full browser workflows remain unverified.

## Existing edition URLs

- Desktop portal: https://privatemind-ai.vercel.app
- Browser Offline: https://privatemind-browser.vercel.app
- Cloud: add the assigned workers.dev URL to the root README only after deployment and smoke testing.
