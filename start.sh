#!/bin/bash
export PYTHONPATH=$PWD
uv run fastapi dev backend/api/server.py

#venv start
.\.venv\Scripts\Activate.ps1

#docker start database postgre
docker compose up -d revision-database

# Test commands (run from the project root)
#
# Run the Python test suite.
# uv run python -m unittest discover -s tests
#
# Start the isolated PostgreSQL test container for the retrieval benchmark.
# docker compose -f compose.test.yaml up -d --wait
#
# Run all 40 retrieval questions in PowerShell. This prints ranked terms and
# definitions as JSON lines, without calling an LLM.
# $env:RUN_RETRIEVAL_INTEGRATION = "1"
# uv run python -m unittest tests.automated_rag_tests.test_discrete_mathematics_retrieval
# Remove-Item Env:RUN_RETRIEVAL_INTEGRATION
#
# Same retrieval benchmark in Bash or Git Bash.
# RUN_RETRIEVAL_INTEGRATION=1 uv run python -m unittest tests.automated_rag_tests.test_discrete_mathematics_retrieval
#
# Run or resume the Nemotron and Liquid comparison (PowerShell or Bash).
# Reuses the saved retrieval context and requires the configured OpenRouter key.
# Writes progress to tests/llm_impact_tests/discrete_mathematics_llm_answers.json.
# uv run python -m tests.llm_impact_tests.run_llm_impact_tests
#
# Optional smaller batch (up to 10 outstanding model requests).
# uv run python -m tests.llm_impact_tests.run_llm_impact_tests --max-requests 10
#
# Stop the isolated test container when finished.
# docker compose -f compose.test.yaml stop
