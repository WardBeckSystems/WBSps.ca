# WBSps.ca local deployment

> **The archive online: https://wardbecksystems.github.io/WBSps.ca/** (repository: https://github.com/WardBeckSystems/WBSps.ca)

The archive site served from this machine, straight from the repository's `ONLINE - PRESERVATION SOCIETY ARCHIVE/` folder (the same folder GitHub Pages publishes).

```
git clone https://github.com/WardBeckSystems/WBSps.ca.git   # large: the site alone is most of a gigabyte
cd WBSps.ca/docker
docker compose up -d wbsps    # start the web container "WBSps.ca"
docker compose ps             # says "healthy" after about a minute
# then open http://localhost:8067 in a browser: the binder index
docker compose down           # stop it
```

Name the service (`wbsps`) as above unless you also want the FTP drop box below, which needs a password first.

- `ONLINE - PRESERVATION SOCIETY ARCHIVE/` is the web root. It and the originals are mounted read-only, so the container can never change the archive.
- It is bound to 127.0.0.1. To share it on your local network, change the port line in `docker-compose.yml` to `"8067:80"`.
- Nothing needs rebuilding in the container: after a `git pull`, refresh the browser.
- Databases, scripts and history bundles (in capitals or not), and any file or folder whose name starts with a dot (`.git`, `.env`), are never served.

## What a fresh clone does not have

- **Module repositories** (`ONLINE - PRESERVATION SOCIETY ARCHIVE/Github.WardBeckSystems/`) are git submodules, so their scans, drawings and PDFs are missing until you fetch them. A link to a missing one is handled as on GitHub Pages: it goes on to GitHub (internet needed). To have them all on this machine (hundreds of repositories, a long download), run `git submodule update --init --recursive WBSps.ca/Github.WardBeckSystems` in the clone.
- **`2026/`** is not needed here. It was the old web root and is now only the untracked working tree of the archive's page-building pipeline.

### The originals

`WBSps.env/` is the original collection that the "open original" links on the Everything page point to. It is not in any git repository, and a clone cannot fetch it: only a holder of the archive has it. Without it the site works and the container is healthy; those links answer "This original is not on this machine" (where there is a copy on Google Drive, the same card links to it).

If you have the folder, name it in `docker/.env` and recreate the container:

```
WBSPS_ORIGINALS=/path/to/WBSps.env
```

A path that does not exist stops the start with "bind source path does not exist".

## Local FTP Service

The stack includes a local Pure-FTPd service (`WBSps.ca-ftp`) bound to `127.0.0.1:21`. It is a drop box: it can read and write `docker/ftp-upload/` and nothing else. The rest of the project tree, including `.git` and `.env` files, is not mounted in the container.

- TLS is required (explicit FTP over TLS). Plain FTP logins are refused.
- On first start a self-signed certificate is written to `docker/ftp-tls/pure-ftpd.pem`. Your client will ask you to trust it. To use your own, put the certificate and private key together in that file and restart.
- Credentials are maintained in `docker/.env` (gitignored). The service does not start without `FTP_USER_PASS`.
- Account: `wbsps@wbsps.ca`
- In FileZilla Site Manager (`WBSps.ca (Local)`), set Encryption to "Require explicit FTP over TLS".
- Files arrive in `docker/ftp-upload/`; move them into the archive yourself after checking them.
- A container created before this change still has the old mount: run `docker compose up -d` again to recreate it.
