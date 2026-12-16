# Security

- Do not post credentials, API keys, or private recordings in public issues.
- The local catalog server (`scripts/library_server.py`) binds strictly to `127.0.0.1` and is not intended to be exposed directly to the public internet.
- For public hosting, use the static export (`apps/library/dist`) on Cloudflare Pages or another static host.
