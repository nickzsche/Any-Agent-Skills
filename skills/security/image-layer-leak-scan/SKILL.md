---
name: image-layer-leak-scan
description: Use when a container image is about to be pushed or shared, or was already published, and you need to know whether it holds secrets - including files a later RUN rm deleted and build arguments kept in the image history.
---

# Image Layer Leak Scan

Reads a `docker save` archive and lists credentials in every layer and in the image history.
Looking inside a running container misses three things:

- **`RUN rm .env` deletes nothing.** Each instruction adds a layer. `rm` adds a marker file
  (`.wh..env`) that hides the original, which is still in the earlier layer for anyone who
  can pull the image.
- **`--build-arg` values are saved.** BuildKit writes them into the history of every later `RUN`
  in the same stage, so `docker history --no-trunc` prints the token.
- **Overwriting a file keeps the old version** for the same reason.

## When to use

- Before the first push of an image, or before a private repository of images becomes public.
- A Dockerfile copies the whole project (`COPY . .`) or uses `ARG` for a token.
- A secret was found in an image and you must know which layer and which instruction added it.

Not for: known vulnerabilities in packages (use an image vulnerability scanner), deciding what
to leave out of the build context (`dockerignore-audit`), or secrets in a Git repository.

## Inputs

- An archive made with `docker save IMAGE -o image.tar`. Docker 25 and newer and the older
  format both work, with plain or gzip layers.
- `--json` adds the blob of each layer and the full build command. Secret values are left out there too.

## Steps

1. `docker save IMAGE -o image.tar`, then `python3 scripts/layer_scan.py image.tar`.
2. **If the image was ever pushed, revoke the secret first.** Rebuilding does not
   remove copies that were already pulled.
3. For a file finding, look at the `from:` line. Add the file to `.dockerignore`, or copy only what the build needs.
4. For a secret needed during the build, replace `ARG` or `COPY` with a secret mount, which is
   never written to a layer:

   ```dockerfile
   RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
   ```

   ```bash
   docker build --secret id=npmrc,src=$HOME/.npmrc -t shop:2 .
   ```

5. For an `ENV` finding, pass the value when the container starts (`--env-file`, or a secret from the orchestrator).
6. Rebuild and repeat step 1 on the new image. Delete the old tag from the registry.

Do not add another `rm`, and do not rely on `--squash`: neither changes the history.

## Expected output

One heading per image with the number of findings and how many are hidden from the running
container, then one line per finding: layer, path and type. `ENV` and `history` lines give the
name and the length of the value, never the value. Exit status 0 with no findings, 1 with
findings, 2 when the archive cannot be read.

## Worked example

`examples/image.tar` was built with this Dockerfile. The BusyBox base layer was removed to keep the file small, and the secrets are fake.

```dockerfile
FROM busybox:stable
ARG NPM_TOKEN
ENV DB_PASSWORD=not-a-real-password
COPY .env /app/.env
COPY conf /app/conf
RUN rm -r /app/.env /app/conf
RUN echo done > /app/ok
```

In the running container `ls -A /app` shows only `ok`. The archive shows more:

```bash
$ python3 scripts/layer_scan.py examples/image.tar
shop:1: 4 finding(s), 2 hidden from the running container
  layer 1: app/.env: env file (deleted in layer 3, still in the image)
    from: COPY .env /app/.env # buildkit
  layer 2: app/conf/.npmrc: npm auth token (deleted in layer 3, still in the image)
    from: COPY conf /app/conf # buildkit
  ENV: DB_PASSWORD: value of 19 characters
  history: NPM_TOKEN: value of 20 characters
$ echo $?
1
```

Proof that the deleted file can be read. The blob name comes from `--json`:

```bash
$ tar -xOf examples/image.tar blobs/sha256/641e580c810b2ff749a4047b94810214775b8bfd6b7f8f41ea64b3077622c912 | tar -xzO app/.env
API_KEY=not-a-real-key
```

## Failure cases

- **`no manifest.json inside`**: the file comes from `docker export` (one flat filesystem, so
  no layers) or `buildx --output type=oci`. Load the image and use `docker save`.
- **`is not a tar or gzip layer`**: the layer uses zstd. Run the script with Python 3.14 or
  newer, or rebuild without `compression=zstd`.
- **A private key from a package's test data** (`.../test/*.pem`): its content is a real key format, but
  the key is public. Check the path before revoking anything.
- **`ENV` finding that is not secret** (`TOKEN_TTL=3600`): names are matched, not meaning.
- **Clean result, but the secret has an unusual name or format**: only common file names, key
  formats and variable names are known. Files over 1 MiB are matched by name only. Search a layer yourself with
  `tar -xOf image.tar BLOB | tar -xzO | grep -a TEXT`.
- **Multi-stage build**: earlier stages are not in the final image and so not in the archive. They are in an exported
  build cache (`--cache-to type=registry,mode=max`). Do not push that to a public registry.
- **Multi-platform image**: `docker save` may hold only the local platform. Repeat for the others with `--platform`.

## Verify

```bash
python3 scripts/layer_scan.py --self-test
```

The cases follow the whiteout rules of the OCI image specification: single files, whole
directories, opaque directories and overwritten files. After the fix, inspect the new image itself:
`docker history --no-trunc IMAGE` must not show the value, and the scan must report `0 finding(s)`.
