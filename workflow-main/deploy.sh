#!/usr/bin/env bash
set -euo pipefail

IMAGE="europe-north2-docker.pkg.dev/alytiqa-455313/alytiqa/workflow:latest"
PROJECT="alytiqa-455313"
REGION="europe-north2"
SERVICE="workflow"

docker build . -t "${IMAGE}"
docker push "${IMAGE}"
gcloud run deploy "$SERVICE" \
    --image "$IMAGE" \
    --project "$PROJECT" \
    --region "$REGION"
