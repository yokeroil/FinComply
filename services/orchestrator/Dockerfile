FROM python:3.12-slim
WORKDIR /app
COPY services/shared/ /app/shared/
COPY services/orchestrator/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY services/orchestrator/ /app/
CMD ["python", "main.py"]
