FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir openai fastapi uvicorn pydantic pyyaml python-dotenv streamlit sqlalchemy chromadb
COPY . .
