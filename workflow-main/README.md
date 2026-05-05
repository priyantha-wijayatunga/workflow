# Alytiqa Workflow

## Setup

```
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env
```

Fill in correct info in `.env`

## Develop

```
uv run uvicorn api.main:app --port 4141 --reload
```

## Tests

```
uv run pytest
```

## Deploy

```
gcloud auth login
bash deploy.sh
```
