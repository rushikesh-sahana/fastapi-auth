# Local HTTPS Tasks with mkcert

These tasks implement the local HTTPS plan in `docs/mkcert-plan.md` for `docker-compose.ratelimit-test.yml`. mkcert is for workstation development only; production certificates require a public CA.

**Status key:** Not started · In progress · Done · Blocked

## Task 1 — Status: In progress

### Install mkcert and trust its local CA

**Scope**

- Install mkcert and platform trust-store prerequisites on the development workstation.
- Install mkcert's local CA into the system/browser trust stores.
- Restart browsers as needed and confirm the local CA is trusted.
- Keep mkcert's root CA private key in mkcert's private data directory; do not copy it into the repository.

**Done when**

- The development workstation trusts certificates issued by its mkcert local CA.
- The root CA private key is not in the project tree or version control.

**Depends on:** None

**Progress:** `mkcert` and `libnss3-tools` are installed. The CA still needs to be installed with `mkcert -install` from the workstation terminal. The agent environment cannot write the mkcert CA directory and cannot answer the interactive sudo prompt.

## Task 2 — Status: Done

### Generate an ignored certificate for the local hostname

**Scope**

- Generate a certificate and key for `fastapi-auth.localhost`, `localhost`, and loopback addresses using mkcert.
- Store generated files in `.local-certs/`.
- Add `.local-certs/` to `.gitignore`.
- Confirm the certificate SANs include the hostname used by the browser.

**Done when**

- Nginx can read the generated certificate and matching key.
- Certificate and key files are excluded from Git.

**Depends on:** Task 1

**Result:** Generated `.local-certs/fastapi-auth-local.pem` and `.local-certs/fastapi-auth-local-key.pem` for `fastapi-auth.localhost`, `localhost`, `127.0.0.1`, and `::1`. The certificate SANs were verified, and `.local-certs/` is ignored by Git. Browser trust still depends on completing Task 1.

## Task 3 — Status: In progress

### Configure HTTPS in the rate-limit test stack

**Scope**

- Mount the mkcert certificate and key into the Nginx service as read-only files.
- Configure Nginx to listen for HTTPS on container port 443 and proxy requests to the API instances.
- Publish host port 8443 for HTTPS while preserving host port 8080 for HTTP checks.
- Keep API, Redis, and Postgres ports private except for the existing local diagnostic API ports.
- Optionally redirect HTTP to HTTPS using the correct host HTTPS port, or preserve HTTP for the load-balancer script.

**Done when**

- `docker compose -f docker-compose.ratelimit-test.yml config` succeeds.
- Nginx starts with the configured certificate and serves the API over HTTPS.

**Depends on:** Task 2

**Progress:** Mounted the mkcert cert/key read-only, published localhost HTTPS on port 8443, and added a TLS Nginx upstream while preserving HTTP on port 8080. Compose config validation passes. Container startup still needs verification on the workstation.

## Task 4 — Status: In progress

### Verify local HTTPS and rate-limit behavior

**Scope**

- Rebuild and start the rate-limit test stack.
- Verify browser trust and a successful `curl` request without bypassing certificate validation.
- Verify the TLS hostname matches the certificate.
- Check the certificate expiration date with `openssl x509 -in .local-certs/fastapi-auth-local.pem -noout -dates` and confirm the served certificate with `openssl s_client`.
- Verify requests through Nginx still reach both API instances and share one Redis rate-limit bucket.
- Check Nginx and API logs if startup or health checks fail.

**Done when**

- `https://fastapi-auth.localhost:8443/health` succeeds without a certificate warning on the configured workstation.
- Existing load-balancer and shared-rate-limit checks still pass.

**Depends on:** Task 3

**Progress:** Compose configuration passes validation, and OpenSSL confirms the generated certificate covers `fastapi-auth.localhost`. Runtime HTTPS and the load-balancer script still need to be run on the workstation because this agent cannot connect to its Docker daemon or local network sockets.

**Workstation verification commands:**

```bash
mkcert -install
docker compose -f docker-compose.ratelimit-test.yml up --build -d
curl -i https://fastapi-auth.localhost:8443/health
BASE_URL=https://fastapi-auth.localhost:8443 ./scripts/test_rate_limit_lb.sh
```

## Task 5 — Status: Not started

### Document certificate rotation and production separation

**Scope**

- Document how to regenerate a local certificate and reload Nginx.
- Document local CA cleanup and safe handling of mkcert's root CA private key.
- State clearly that mkcert certificates are for development and production requires a public CA certificate.

**Done when**

- A developer can regenerate and verify local HTTPS without committing certificates or CA private keys.
- Local mkcert and production certificate procedures are clearly separated.

**Depends on:** Tasks 1–4
