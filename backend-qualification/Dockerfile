# P01/P02/P03-CACHE qualification overlay for the Plane community backend image.
#
# The base image is pinned by tag and manifest-list digest resolved from the
# public registry on 2026-12-02 for Plane 1.5.1.
# Source commit: cefbcbce836f3b7519d09dd147baa125647d9a86.
# Only backend.patch is applied; no other upstream file is modified.
#
# Publication is gated: build this image only after the package review, and use
# the same image digest for api, worker, beat and migrator. The base manifest
# offers linux/amd64 and linux/arm64; a build targets the selected platform.

ARG PLANE_BACKEND_IMAGE=makeplane/plane-backend:v1.5.1@sha256:d7b76302e6e3f9b79cde7fc55deb2731cab7f9d1bb699df85ac5710ab2c75ae0
FROM ${PLANE_BACKEND_IMAGE}

LABEL org.opencontainers.image.title="plane-backend-qualified" \
      org.opencontainers.image.description="Independent Plane 1.5.1 backend with Redis TLS, notification recovery and scoped startup cache handling" \
      org.opencontainers.image.source="https://github.com/makeplane/plane" \
      org.opencontainers.image.revision="cefbcbce836f3b7519d09dd147baa125647d9a86" \
      ch.df.patch.licenses="AGPL-3.0-only" \
      org.opencontainers.image.base.digest="sha256:d7b76302e6e3f9b79cde7fc55deb2731cab7f9d1bb699df85ac5710ab2c75ae0" \
      ch.df.patch="P01,P02,P03-CACHE"

# The upstream image keeps the Django project at /code (Dockerfile.api copies
# plane/ there), so apps/api/... in the patch maps to /code/... and patch -p3
# strips the a/, apps/ and api/ components. Expectation hashes make a partial or
# fuzzed application fail the build instead of shipping silently.
COPY backend.patch /tmp/p01/backend.patch

RUN set -eu; \
    apk add --no-cache --virtual .p01-patch patch; \
    cd /code; \
    printf '%s  %s\n' \
        '694b404a25c8fd069ef52b10474b61441a592a403f74032d9ef779ab19d7e90b' plane/settings/redis.py \
        '4b8e526afa601ba3fd162b1bb8058464831392e666c887802edc42cc87d2bfce' plane/settings/common.py \
        '6386fc6ae36766e416a5b89a58cf1a09164ec7231aafe18e7e9f2dd27aeb1498' plane/bgtasks/email_notification_task.py \
        '60bc8618d9e786a12dd55077e31e931cc6ed0b6d92f523d272ac881c39ebe0f3' plane/bgtasks/issue_activities_task.py \
        'b0db5e03c2d755bf95c70696235834a81d6abc079dd56ebb5a1e8fb9d7d73dcd' plane/db/management/commands/clear_cache.py \
        'e07e2694654364705f7ff27c5a89670855de20cba179e99bc19cc737e939a56c' plane/tests/unit/utils/test_redis.py \
        > /tmp/p01/original.sha256; \
    sha256sum -c /tmp/p01/original.sha256; \
    patch -p3 --batch --fuzz=0 --no-backup-if-mismatch < /tmp/p01/backend.patch; \
    printf '%s  %s\n' \
        '578a334336195b70b37e0be904147b6af2899548387070c30caabae20fd83b45' plane/settings/redis.py \
        '0557cde0842ec4a98e07ace1c3b79b6c4f2edcaadc2776bb86cffd44fec646b9' plane/settings/common.py \
        '2ddf19439b89026429a6bbc25b8b1d385d08ec7b4c0cff4f8c5126e96a905231' plane/bgtasks/email_notification_task.py \
        'bf1375bd0df00c3b30f177c8bea9356101e725ef7e3d562939017618f354a8a1' plane/bgtasks/issue_activities_task.py \
        'fddeaba3c2a2fadb6b2d77f8ff538356e7d77d7f5c1cbf18f803390456753cdd' plane/db/management/commands/clear_cache.py \
        '754e7726a3744b61b900275687a21b9876ebc01e3d375460c837c8e3bee0b87a' plane/tests/unit/utils/test_redis.py \
        > /tmp/p01/expected.sha256; \
    sha256sum -c /tmp/p01/expected.sha256; \
    python -c 'import ast; from pathlib import Path; [ast.parse(Path(path).read_text()) for path in ("plane/settings/redis.py", "plane/settings/common.py", "plane/bgtasks/email_notification_task.py", "plane/bgtasks/issue_activities_task.py", "plane/db/management/commands/clear_cache.py", "plane/tests/unit/utils/test_redis.py")]'; \
    apk del .p01-patch; \
    rm -rf /tmp/p01 /var/cache/apk/*

# REDIS_SSL_CA_CERTS must point at a mounted CA bundle when the Redis endpoint
# uses a private CA; the system trust store applies when it is unset.
