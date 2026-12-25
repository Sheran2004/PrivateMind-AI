# Live Edition Links

- [Desktop Portal](https://privatemind-ai.vercel.app)
- [Browser Offline](https://privatemind-browser.vercel.app)
- [Cloudflare Cloud Beta](https://privatemind-cloud.sheran-privatemind.workers.dev)
- [Cloudflare setup and limitations](cloudflare/README.md)

The Docker/Ollama cloud instructions below are an optional
self-hosted alternative, not the live Cloudflare architecture.

# PrivateMind AI: Cloud and Browser Offline beta

The original desktop project and its public local-first portal are unchanged. These are new, isolated editions sharing one frontend codebase. No desktop database, vault, model, or real user data is included.

## Which one should I use?

| Feature | Existing Desktop | Browser Offline beta | Cloud beta |
|---|---|---|---|
| AI runtime | Local Ollama | WebLLM / Qwen2.5 0.5B, WebGPU | Hosted Ollama / Qwen2.5 1.5B |
| End-user installation | Python + Ollama | No app installation; compatible browser | No app installation |
| Internet | Initial setup | First load and model download, then intended offline | Required |
| Authentication | Local master password | Create a browser vault password | Separate email + password per account |
| Chat and history | Yes | Yes | Yes |
| Delete one, selected, all | Yes | Yes | Yes |
| Documents | PDF/text, hybrid retrieval | TXT/MD keyword retrieval | TXT/MD keyword retrieval |
| Memory | Semantic | Opt-in keyword matching | Opt-in keyword matching |
| PrivacyGuard | Desktop implementation | Basic pattern redaction | Basic pattern redaction |
| Backup | Encrypted vault files | Encrypted JSON export/import | Encrypted JSON export/import |
| System monitor | CPU/RAM/GPU + metrics | Browser capability/status | Server-managed AI/status |
| Storage | Local AES-GCM SQLite snapshot | AES-GCM encrypted IndexedDB | Separate encrypted server workspace per account |

Full parity with the original desktop is not claimed. PDF extraction, embedding/vector retrieval, evidence verification, adaptive model selection and detailed inference metrics are pending in the new editions. The two new editions use a 0.3.0 beta UI, not the existing React workspace. Backup files are not compatible with original desktop vault backups.

## Browser Offline: deploy to Vercel

In the GitHub repository, add these files and commit. Create a separate Vercel project, not the deployed desktop portal. Select root directory `editions/frontend`, framework Vite, install command `npm ci`, build command `npm run build`, output directory `dist`. Leave VITE_EDITION unset (or set it to browser).

Alternative CLI from PowerShell, from repository root:

```powershell
cd editions/frontend
npm ci
npm run build
npx vercel@latest deploy --prod
```

Select/create a new project such as privatemind-browser. Do not link to the existing privatemind-ai portal. Copy the assigned URL once deployed.

Use a supported WebGPU browser over HTTPS. Create your own 12+ character password (no email required). Select Download / load browser model and wait until complete. This downloads the model weights and runtime from WebLLM's configured model hosting; there is no hosted chat inference. Test a conversation while online, confirm the service worker has installed and browser cache is populated, disconnect Wi-Fi/network, reload the same URL, unlock and chat again. Browser cache eviction, private mode, device/GPU compatibility and storage limits may prevent offline loading. A browser can clear model and vault data; export a backup. Going offline before the initial download is complete will not work. Models can be large and inference quality and speed depend on the device.

Local frontend testing:

```powershell
cd editions/frontend
npm ci
npm run build
npm run preview -- --host 127.0.0.1
```

Use the preview URL printed by Vite. Do not use dev mode to verify offline caching. The browser edition does not send prompts to a remote inference API. A hosting provider sees normal website requests, and the initial model provider sees download requests. The origin's JavaScript can access unlocked state, so use a trusted published build.

## Optional self-hosted Cloud: Docker and Ollama

Cloud mode processes prompts and stores encrypted workspaces on the hosted server. Users need only the public HTTPS URL, their own email and their own password. It is NOT offline or end-to-end encrypted.

Vercel is appropriate for the static browser edition. This cloud design uses a long-running FastAPI process, persistent SQLite volume and Ollama model volume; deploy it on a Docker-capable VPS or equivalent persistent host. A host with sufficient RAM and compute, a domain/subdomain, and network connectivity is required. Hosting costs and resources depend on provider. Start with a small private beta, measure model performance before increasing traffic. The compose configuration includes one model and one concurrent inference. GPU acceleration is not configured; CPU inference may be slow.

On the server, clone the repository and enter editions:

```sh
cd editions
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Edit .env: set PUBLIC_HOST to your own DNS hostname (not an https:// URL), and set PRIVATEMIND_CLOUD_KEY to the generated 64 hexadecimal characters. Keep that key private and backed up securely. Never commit it. Point the hostname DNS to the server, configure firewall ports 80 and 443, then:

```sh
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:1.5b
docker compose ps
docker compose logs --tail=50 api
```

Caddy handles HTTPS and forwards to the private API network. Neither Ollama nor the API receives a public host port. Open https://YOUR_HOST/ once the certificate is issued. Check /api/health and create two separate test accounts. Verify chat, history, logout, relogin, isolation, backups, and deletion. The cloud key and named database volume must survive updates. Do not run docker compose down -v on a server with data. A server backup requires both encrypted database and the protected encryption key; losing the key makes encrypted workspaces unreadable.

Cloud beta safety: scrypt password hashes, per-account AES-256-GCM encryption keys derived from a persistent server secret, Secure/HttpOnly/SameSite cookie, one-hour session TTL, origin checks, revision conflict protection, basic per-IP throttling and 100-account cap. Server administrators can decrypt account data. There is no verified email, password reset, account deletion route, distributed rate limiting or full abuse protection. Restrict initial exposure to test users until independent security review, abuse/availability controls, monitoring, recovery/account management and privacy notices are complete. Do not treat this prototype as a production secure SaaS. Passwords and data from the desktop do not transfer automatically. Backups may retain previously deleted data.

## Developer validation

```powershell
python -m pip install -r editions/cloud/requirements.txt
python -m unittest discover -s editions/cloud -p "test*.py" -v
cd editions/frontend
npm ci
node --test src/intelligence.test.js
npm run build
$env:VITE_EDITION = "cloud"
npm run build
Remove-Item Env:VITE_EDITION
```

Validation performed while preparing this upgrade: 5 cloud API tests passed (including mocked Ollama), 4 JavaScript tests passed (including encrypted backup), both frontend production builds passed. Live hosted Ollama, Docker/HTTPS deployment, actual GPU inference, browser vault UI and offline restart have not been verified. The WebLLM bundle triggers a Vite size warning. Browser Offline and Cloudflare beta are now deployed. Local browser offline inference and live Cloud functionality were reported working by the developer.

## Publishing

Keep existing desktop release v0.2.0 and portal intact. Publish this upgrade as a beta first. After the new URLs are verified, add them to the repository root README and optionally create a landing page with the three edition links. Never publish actual vaults, cloud database, .env secrets or downloaded model files.
