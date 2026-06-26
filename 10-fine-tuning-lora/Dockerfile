FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir openai fastapi uvicorn pydantic python-dotenv pyyaml
COPY . .
CMD ["python", "src/serve.py"]
