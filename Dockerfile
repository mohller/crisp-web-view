# Runs the crisp interactive showcase locally or on Hugging Face Spaces
# (Docker SDK, cpu-basic free tier). See PLAN.md for hosting rationale.
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first so this layer is cached across app-code-only edits.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# No CRPropa3-data/AstroPhoMes prefetch here: the MVP demos (Cross-Section
# Explorer, Nuclear Decay Explorer, Cosmic Journey Simulator) only use
# self-contained crisp models (GDR_atlas/PSB_model/SimProp_model + the
# bundled nubase decay table). If CRPropa_model/Photomeson are ever added,
# fetch their tables here -- see data_setup/prefetch.py.

COPY . .

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
