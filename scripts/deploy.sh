#!/usr/bin/env bash
set -euo pipefail

# Required env vars: GCP_PROJECT_ID, GCP_REGION, GEMINI_MODEL,
# TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER, PLAN_RUN_SECRET
SERVICE_NAME="bloodbank-ai"
REGION="${GCP_REGION:-asia-south1}"

echo "1. Deploying $SERVICE_NAME to Cloud Run..."
# For demo/judging, change --min-instances=0 to --min-instances=1 to avoid cold starts
gcloud run deploy "$SERVICE_NAME" \
  --source . \
  --project "$GCP_PROJECT_ID" \
  --region "$REGION" \
  --allow-unauthenticated \
  --timeout=3600 \
  --min-instances=0 \
  --max-instances=1 \
  --no-cpu-throttling \
  --set-env-vars "GCP_PROJECT_ID=$GCP_PROJECT_ID,GCP_REGION=$REGION,GEMINI_LOCATION=${GEMINI_LOCATION:-global},GEMINI_MODEL=$GEMINI_MODEL,TWILIO_ACCOUNT_SID=$TWILIO_ACCOUNT_SID,TWILIO_AUTH_TOKEN=$TWILIO_AUTH_TOKEN,TWILIO_FROM_NUMBER=$TWILIO_FROM_NUMBER,CENTRE_NAME=${CENTRE_NAME:-Fatimid Thalassemia Centre},PLAN_RUN_SECRET=$PLAN_RUN_SECRET"

SERVICE_URL=$(gcloud run services describe "$SERVICE_NAME" --project "$GCP_PROJECT_ID" --region "$REGION" --format='value(status.url)')
echo "Deployed at: $SERVICE_URL"

echo "2. Updating PUBLIC_BASE_URL..."
gcloud run services update "$SERVICE_NAME" \
  --project "$GCP_PROJECT_ID" \
  --region "$REGION" \
  --update-env-vars "PUBLIC_BASE_URL=$SERVICE_URL"

echo "3. Creating Cloud Scheduler job (daily 9:00 AM PKT = Asia/Karachi)..."
gcloud scheduler jobs create http bloodbank-daily-plan \
  --project "$GCP_PROJECT_ID" \
  --location "$REGION" \
  --schedule="0 9 * * *" \
  --time-zone="Asia/Karachi" \
  --uri="$SERVICE_URL/plan/run" \
  --http-method=POST \
  --headers="X-Plan-Secret=$PLAN_RUN_SECRET" \
  --attempt-deadline=600s \
  || gcloud scheduler jobs update http bloodbank-daily-plan \
    --project "$GCP_PROJECT_ID" \
    --location "$REGION" \
    --schedule="0 9 * * *" \
    --time-zone="Asia/Karachi" \
    --uri="$SERVICE_URL/plan/run" \
    --http-method=POST \
    --update-headers="X-Plan-Secret=$PLAN_RUN_SECRET" \
    --attempt-deadline=600s

echo "Done! Live dashboard: $SERVICE_URL"
