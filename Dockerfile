# Set SOURCE=local to test a release directory without contacting GitHub.
ARG SOURCE=github
FROM debian:bookworm-slim AS github
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gh
ARG MINI_LEAN_REPO=akaliutau/mini-lean
ARG MINI_LEAN_TAG
RUN --mount=type=secret,id=github_token \
    set -eu; \
    : "${MINI_LEAN_TAG:?Specify a mini-lean release tag}"; \
    asset="lean-${MINI_LEAN_TAG#v}-linux-amd64.tar.gz"; \
    if [ -s /run/secrets/github_token ]; then \
        GH_TOKEN="$(cat /run/secrets/github_token)" gh release download "$MINI_LEAN_TAG" \
            --repo "$MINI_LEAN_REPO" --pattern "$asset" --output /lean.tar.gz; \
    else \
        curl -fsSL --retry 3 -o /lean.tar.gz \
            "https://github.com/$MINI_LEAN_REPO/releases/download/$MINI_LEAN_TAG/$asset"; \
    fi

FROM scratch AS local
COPY *.tar.gz /lean.tar.gz

FROM ${SOURCE} AS archive

# Substitute your application's glibc-based image here.
FROM debian:bookworm-slim
ARG MINI_LEAN_SHA256
RUN --mount=type=bind,from=archive,source=/lean.tar.gz,target=/lean.tar.gz \
    set -eu; \
    printf '%s  /lean.tar.gz\n' "${MINI_LEAN_SHA256:?Specify the release SHA-256}" | sha256sum -c -; \
    mkdir -p /opt/lean; \
    tar -xzf /lean.tar.gz -C /opt/lean; \
    /opt/lean/bin/lean --version
ENV PATH="/opt/lean/bin:${PATH}" SCHRON_LEAN="/opt/lean/bin/lean"
CMD ["lean", "--stdin"]
