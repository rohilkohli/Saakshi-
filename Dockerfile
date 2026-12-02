# Saakshi server for Cloud Run. Deploy with ONE instance (see docs/RUNBOOK.md). Sales and the audit chain live in memory unless
# SAAKSHI_STORE=firestore is set, in which case they are written to Firestore and restored on start.
FROM python:3.12-slim
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
COPY saakshi ./saakshi
COPY web ./web
ENV HOST=0.0.0.0 PORT=8080 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --create-home --uid 10001 app
USER app
# SAAKSHI_ACCESS_CODE and SAAKSHI_SUPERVISOR_KEY are required (the server refuses to listen publicly without an access code).
CMD ["python", "-m", "saakshi.server"]
