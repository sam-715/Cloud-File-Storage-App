#!/bin/sh
# Runs inside the LocalStack container once S3 is ready.
# Creates the demo bucket so uploads work immediately. Idempotent.
set -e

BUCKET="${S3_BUCKET_NAME:-aws-cfsa}"

# awslocal is bundled in the LocalStack image and targets the local endpoint.
if awslocal s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  echo "LocalStack: bucket '$BUCKET' already exists."
else
  awslocal s3 mb "s3://$BUCKET"
  echo "LocalStack: created bucket '$BUCKET'."
fi
