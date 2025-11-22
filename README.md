# Formstack Attachment Downloader

Minimal script to download file attachments from Formstack form submissions. Only downloads files stored on Formstack servers (filters out external links like Google Drive).

## Quick Start

### Python Script

```bash
pip install requests urllib3
python download_attachments.py
```

### Bash Script (cURL only)

```bash
chmod +x download_attachments.sh
./download_attachments.sh
```

Requires `jq` for JSON parsing: `brew install jq` (macOS) or `apt-get install jq` (Linux)

## Configuration

Edit the script and set:

```python
API_TOKEN = "your_token_here"
FORM_ID = 12345
```

## API Endpoints

- **Get Submissions**: `GET /api/v2025/forms/{formId}/submissions?data=true`
- **Download File**: `GET /api/v2025/submissions/{submissionId}/upload?fieldId={fieldId}`

Both require: `Authorization: Bearer {token}` header

## Features

- Downloads only files stored on Formstack servers
- Automatically filters external links (Google Drive, Dropbox, etc.)
- Handles pagination automatically
- Skips already downloaded files
- Preserves original filenames when available

## Requirements

- Python 3.7+ with `requests` and `urllib3`
- Or bash with `curl` and `jq`

## Notes

Files stored on external services cannot be downloaded via API. The script automatically detects and skips these.
