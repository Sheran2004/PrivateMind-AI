# PrivateMind AI

Privacy-first offline personal AI workspace built for local inference, encrypted data storage, intelligent document retrieval and user-controlled memory.

## Choose Your Edition

| Edition | AI Runtime | Installation | Offline | Live URL |
|---|---|---|---|---|
| Desktop | Local Ollama | Required | Yes | [Open Desktop](https://privatemind-ai.vercel.app) |
| Browser Offline | WebLLM / Qwen2.5 0.5B | Not required | After initial model download | [Open Browser AI](https://privatemind-browser.vercel.app) |
| Cloud Beta | Cloudflare Workers AI / Llama 3.1 8B | Not required | No | [Open Cloud AI](https://privatemind-cloud.sheran-privatemind.workers.dev) |

### Browser Offline Edition

- Runs AI directly inside a compatible WebGPU browser.
- No Python or Ollama installation required.
- Initial internet connection required for model downloads.
- AES-GCM encrypted browser storage.
- Local offline inference successfully tested.

### Cloud Edition

- Cloudflare Workers backend and Workers AI inference.
- Cloudflare D1 database.
- Separate encrypted user workspaces.
- Individual account registration and login.
- Invite-based beta registration.
- 20-account beta capacity.
- 10 daily chat attempts per user and 50 globally.
- Hosted inference requires internet connectivity.

Cloud data is encrypted at rest, not end-to-end encrypted.
Cloudflare processes AI prompts. Full desktop feature parity
and production security certification are not claimed.

### Documentation

- [Edition comparison and setup](editions/README.md)
- [Cloudflare deployment guide](editions/cloudflare/README.md)
- [Desktop release v0.2.0](https://github.com/Sheran2004/PrivateMind-AI/releases/tag/v0.2.0)

## Features

- Offline AI conversations using Ollama
- Adaptive AI model selection based on hardware resources
- AES-256-GCM encrypted SQLite vault
- Scrypt password-based key derivation
- Automatic vault locking after 15 minutes of inactivity
- PDF and text document intelligence
- BM25, semantic search and hybrid RRF retrieval
- Evidence-verified document question answering
- Context-aware conversational memory
- User-controlled long-term semantic memory
- PrivacyGuard sensitive information redaction
- Real-time CPU, RAM and GPU monitoring
- Inference performance metrics
- Encrypted backup verification and recovery
- Individual, selected and complete conversation deletion
- Local production application launcher

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI Runtime | Ollama |
| Language Models | Qwen 2.5 1.5B and 3B |
| Embeddings | all-minilm:22m |
| Database | SQLite, FTS5 |
| Encryption | AES-256-GCM |
| Key Derivation | Scrypt |

## Installation

### Requirements

- Windows 10 or 11
- Python 3.11
- Node.js 22
- npm
- Ollama
- 8 GB RAM recommended as a starting configuration
- NVIDIA GPU optional for lightweight inference

### Install Backend Dependencies

```powershell
py -3.11 -m venv .venv311
.\.venv311\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

### Download Local AI Models

```powershell
ollama pull qwen2.5:1.5b
ollama pull qwen2.5:3b
ollama pull all-minilm:22m
```

### Build Frontend

```powershell
cd desktop
npm ci
npm run build
cd ..
```

## Launch PrivateMind

Ensure Ollama is running.

Double-click:

```text
Start-PrivateMind.cmd
```

Open:

http://127.0.0.1:8001/workspace

New users will be prompted to create a master password.

Existing encrypted vaults are preserved.

## Data Storage

Application data is stored locally under:

```text
%LOCALAPPDATA%\PrivateMindAI\
```

The active encrypted database is:

```text
privatemind.vault
```

## Backup and Recovery

Create and verify backups from the Backup Management page.

Command-line backup management:

```powershell
python -m scripts.manage_vault_backup create
python -m scripts.manage_vault_backup list
python -m scripts.manage_vault_backup verify "<backup-path>"
python -m scripts.manage_vault_backup recover "<backup-path>" "<destination-path>"
```

Active database restoration:

```powershell
python -m scripts.manage_vault_backup restore "<backup-path>"
```

Stop the backend before restoring the active vault.

Existing backups may contain previously deleted records.

## Testing

The regression test run passed:

- 123 automated tests across 13 test suites
- 8 additional Secure Vault checks

Test coverage includes adaptive execution, security, encryption,
context management, memory, retrieval, backup recovery and
conversation deletion.

## Privacy and Limitations

The Desktop and Browser Offline editions run inference locally. The optional Cloud edition uses hosted Workers AI.

Internet access is required for initial dependencies and model downloads.

PrivacyGuard uses pattern-based sensitive information detection
and cannot guarantee detection of every sensitive value.

Vault encryption protects stored snapshots at rest. It does not
guarantee protection against malware, memory inspection or OS swap.

Legacy plaintext databases from earlier installations must be handled
separately.

PrivateMind is not intended to be publicly exposed on the internet
using its current local-server architecture.

## Project Status

Version: 0.3.0 Beta

Desktop v0.2.0 release retained. Browser Offline and Cloud beta deployed.

## Developer

Mohammad Sheran Asgar

B.Tech Computer Science and Engineering

## Public local-first portal (experimental)

The v0.2.0 release ZIP predates this portal; use the updated main branch until a new portable release is published.

The optional `web/` static portal is intended for a dedicated Vercel project.
It embeds the actual local workspace instead of copying the vault UI to the
public origin. The portal never sends vault passwords, tokens, documents,
chat content, memories, or API calls to the hosting provider. The local
backend remains bound to loopback. A compromised portal could still mislead
users; only approve your own trusted production origin.

1. Import this repository in Vercel. Set Root Directory to `web`, Framework Preset to Other; no build command is needed.
2. Copy the stable production HTTPS Vercel URL (not a preview URL).
3. Stop the existing local backend. From the updated project root, use:

```powershell
$env:PRIVATEMIND_WEB_ORIGIN = "https://YOUR-PROJECT.vercel.app"
.\.venv311\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --workers 1
````

Replace the example origin with your exact Vercel production URL, without a
trailing slash or path. Start Ollama as usual. Open the production URL in a
supported browser, click Open local workspace and grant loopback permission
if requested. If the frame is blocked, use Open local tab instead. The
backend's existing API origin and token protections remain unchanged.

The public shell caches only its own static assets for offline use. The
local workspace still requires the device's backend, vault, dependencies
and downloaded AI models. The first visit and asset caching require internet.
A browser may evict its cache or deny local network access. No cloud AI or
shared cloud database is supplied. To disable public embedding, remove the
environment variable and restart the backend.

Public portal browser integration and offline end-to-end testing are pending.
