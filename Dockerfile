FROM python:3.15-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY config ./config
ENV JOB_RADAR_PROFILE=/app/config/profile.example.toml JOB_RADAR_DB=/app/var/seen.sqlite
EXPOSE 8000
CMD ["uvicorn", "job_radar.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
