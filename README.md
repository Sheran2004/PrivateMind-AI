# PrivateMind AI

Privacy-first offline personal AI workspace built for local inference, encrypted data storage, intelligent document retrieval and user-controlled memory.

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

PrivateMind is designed to run locally without external AI APIs.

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

Version: 0.2.0

Local production release candidate.

## Developer

Mohammad Sheran Asgar

B.Tech Computer Science and Engineering