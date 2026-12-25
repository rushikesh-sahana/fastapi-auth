# Step-by-Step: Enable HTTPS in FastAPI + Docker + Nginx Using mkcert

## Goal

Enable trusted HTTPS for the local FastAPI rate-limit test stack at `https://fastapi-auth.localhost:8443`, using a locally generated mkcert certificate served by Nginx. FastAPI remains on the private Compose network and receives HTTP traffic from Nginx.

mkcert creates a local development CA and certificates trusted by the developer machine after its CA is installed. It does not configure Nginx, so the Compose and Nginx configuration must mount and serve the generated files. [mkcert documentation](https://github.com/FiloSottile/mkcert)

## Scope

- Local development and the `docker-compose.ratelimit-test.yml` stack only.
- Local hostname: `fastapi-auth.localhost`.
- Host ports: HTTP `8080`, HTTPS `8443`.
- Production certificates must come from a public CA such as Let’s Encrypt. Do not use the local mkcert CA for production or distribute its root CA private key.

## Phase 1 — Install mkcert and trust its local CA

1. Install mkcert using the official installation instructions for the workstation operating system.
2. On Linux, install the NSS utilities if Firefox is used:

   ```bash
   sudo apt install libnss3-tools
   ```

3. Install the local CA into supported workstation trust stores:

   ```bash
   mkcert -install
   ```

4. Restart browsers that were open during installation. If Firefox does not trust the certificate, confirm the NSS tools were installed and rerun `mkcert -install`.

**Done when:** the local CA is installed in the workstation trust store used by the browser and command-line clients.

## Phase 2 — Generate a certificate for the local hostname

1. Create a directory for local development certificate files and ensure it is ignored by Git:

   ```bash
   mkdir -p .local-certs
   ```

   Add `.local-certs/` to `.gitignore`.

2. Generate a certificate containing the hostname and loopback names used by local development:

   ```bash
   mkcert \
     -cert-file .local-certs/fastapi-auth-local.pem \
     -key-file .local-certs/fastapi-auth-local-key.pem \
     fastapi-auth.localhost localhost 127.0.0.1 ::1
   ```

3. Confirm both files exist. Keep the private key (`fastapi-auth-local-key.pem`) out of version control and do not copy mkcert’s `rootCA-key.pem` into the project. The root CA key can impersonate secure sites trusted by the workstation.

**Done when:** a certificate and matching private key exist locally, and the certificate includes `fastapi-auth.localhost` as a subject alternative name.

## Phase 3 — Configure the test Compose stack

1. In `docker-compose.ratelimit-test.yml`, mount the certificate files into the Nginx container as read-only files:

   ```yaml
   volumes:
     - ./.local-certs/fastapi-auth-local.pem:/etc/nginx/certs/fullchain.pem:ro
     - ./.local-certs/fastapi-auth-local-key.pem:/etc/nginx/certs/privkey.pem:ro
   ```

2. Publish the Nginx HTTPS listener to the workstation while retaining the existing HTTP test port:

   ```yaml
   ports:
     - "127.0.0.1:8080:80"
     - "127.0.0.1:8443:443"
   ```

3. Keep Redis, Postgres, and the API instances on the private Compose network. Do not publish their service ports as part of the HTTPS change.
4. Build an Nginx server block that listens on port 443 with TLS 1.2 and TLS 1.3, reads the mounted certificate and key paths, and proxies to the existing API upstream.
5. Keep the ACME/Let’s Encrypt configuration out of this local stack. mkcert is the local certificate issuer for this plan.
6. Optionally redirect HTTP requests to HTTPS. Because the host HTTPS port is `8443`, the redirect must include `:8443`; otherwise keep HTTP available for the existing load-balancer checks.

**Done when:** `docker compose config` accepts the service, Nginx mounts both files, and only Nginx publishes the HTTPS port.

## Phase 4 — Start and verify HTTPS

1. Rebuild and start the rate-limit test stack:

   ```bash
   docker compose -f docker-compose.ratelimit-test.yml up --build -d
   ```

2. Confirm containers are healthy and inspect Nginx startup logs if it fails:

   ```bash
   docker compose -f docker-compose.ratelimit-test.yml ps
   docker compose -f docker-compose.ratelimit-test.yml logs --tail=100 nginx
   ```

3. Verify the local HTTPS endpoint:

   ```bash
   curl -i https://fastapi-auth.localhost:8443/health
   ```

   Do not use `-k` for the normal check; a successful request without bypassing verification confirms the workstation trusts the local CA and the hostname matches the certificate.

4. Check that the certificate contains the expected local hostname:

   ```bash
   openssl s_client -connect fastapi-auth.localhost:8443 \
     -servername fastapi-auth.localhost </dev/null
   ```

5. Check the certificate's expiration date from the generated file:

   ```bash
   openssl x509 -in .local-certs/fastapi-auth-local.pem -noout -dates
   ```

   `notAfter` is the expiration time. To check what Nginx currently serves, run:

   ```bash
   openssl s_client -connect fastapi-auth.localhost:8443 \
     -servername fastapi-auth.localhost </dev/null 2>/dev/null \
     | openssl x509 -noout -dates
   ```

6. Run the rate-limit load-balancer checks with an HTTPS `BASE_URL` if the script’s requests follow the selected TLS route and its curl invocations trust the workstation CA. Keep the direct API diagnostic ports available as defined by the test Compose file.

**Done when:** the browser opens the HTTPS endpoint without a certificate warning, `/health` succeeds, and the Nginx proxy still reaches the API instances.

## Phase 5 — Rotation and cleanup

1. When the local certificate expires or the hostname changes, generate a replacement with mkcert using the same output paths.
2. Restart or reload Nginx so it reads the new files.
3. Remove `.local-certs/` when local HTTPS is no longer needed. Keep the mkcert root CA key only in mkcert’s private workstation data directory.
4. If the local CA should no longer be trusted, use `mkcert -uninstall` and restart browsers.

## Production separation

mkcert is only for local development. Production must use a public certificate for a domain you control, use a public-facing validation method, and keep its private key protected on the deployment host. The local `fastapi-auth.localhost` certificate is not valid for public clients.

## Completion criteria

- The test Nginx serves `https://fastapi-auth.localhost:8443` using a workstation-trusted mkcert certificate.
- The certificate and private key are mounted read-only and ignored by Git.
- The API, Redis, and Postgres stay private behind Nginx.
- Existing HTTP-based load-balancer checks remain usable or are explicitly configured to use HTTPS.
