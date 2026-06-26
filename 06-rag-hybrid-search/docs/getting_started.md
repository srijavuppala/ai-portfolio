# Getting Started

## Installation
Install the package with pip: `pip install myapp`

## Configuration
Set `DATABASE_URL` in your environment. Default is `sqlite:///./app.db`.

## API Keys
You need an `OPENAI_API_KEY` to use the AI features.

## Quick Start
```python
from myapp import Client
client = Client(api_key="your-key")
result = client.query("What is the status of order 123?")
```
