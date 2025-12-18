# Data Storage Directory

This directory contains persistent user data and application files.

## Structure

```
data/
├── uploads/          # User-uploaded files
│   ├── avatars/      # User profile avatars (auth service)
│   ├── receipts/     # Budget receipt uploads (budget service)
│   └── documents/    # General document uploads (fin-ed service)
├── rag/              # RAG system data
│   └── pdfs/         # PDF documents for RAG processing
└── temp/             # Temporary files (can be safely cleared)
```

## Docker Volumes

The following Docker named volumes persist user uploads:
- `auth_uploads` → `/app/uploads` (auth service)
- `budget_receipts` → `/app/storage/receipts` (budget service)  
- `fined_uploads` → `/app/uploads` (fin-ed service)

These volumes ensure data persists across container restarts and rebuilds.

## Backup

Regular backups of this directory are recommended for production deployments.
