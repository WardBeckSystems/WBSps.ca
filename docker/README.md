# WBSps.ca local deployment

> **The archive online: https://wardbecksystems.github.io/WBSps.ca/** (repository: https://github.com/WardBeckSystems/WBSps.ca)

The whole archive site served from this machine, with every image, scan, PDF and drawing included. The public GitHub Pages site (`../site`, built by `2026/timelines/make_site.py`) has only the pages and their meta links.

```
cd docker
docker compose up -d          # start the container "WBSps.ca"
open http://localhost:8067    # the binder index
docker compose down           # stop it
```

- `2026/` is the web root. `WBSps.env/` (the originals) is served at `/WBSps.env/`, so the "open original" links work.
- Both are mounted read-only, so the container can never change the archive.
- It is bound to 127.0.0.1. To share it on your local network, change the port line in `docker-compose.yml` to `"8067:80"`.
- Nothing needs rebuilding in the container: re-run `tools/pipeline/run_all.sh` and refresh the browser.
- The timeline database, scripts and `.git` are never served.

## Local FTP Service

The stack includes a local Pure-FTPd service (`WBSps.ca-ftp`) bound to `127.0.0.1:21`. It is a drop box: it can read and write `docker/ftp-upload/` and nothing else. The rest of the project tree, including `.git` and `.env` files, is not mounted in the container.

- TLS is required (explicit FTP over TLS). Plain FTP logins are refused.
- On first start a self-signed certificate is written to `docker/ftp-tls/pure-ftpd.pem`. Your client will ask you to trust it. To use your own, put the certificate and private key together in that file and restart.
- Credentials are maintained in `docker/.env` (gitignored). The service does not start without `FTP_USER_PASS`.
- Account: `wbsps@wbsps.ca`
- In FileZilla Site Manager (`WBSps.ca (Local)`), set Encryption to "Require explicit FTP over TLS".
- Files arrive in `docker/ftp-upload/`; move them into the archive yourself after checking them.
- A container created before this change still has the old mount: run `docker compose up -d` again to recreate it.
