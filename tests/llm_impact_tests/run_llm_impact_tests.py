"""Replay the 40 worksheet questions with the frozen retrieval context.

Run from the project root with an OpenRouter API key configured:
    uv run python -m tests.llm_impact_tests.run_llm_impact_tests

The JSON report is updated after each attempt. Re-running resumes unanswered
requests. Use --max-requests to run a smaller batch within a provider quota.
"""

import argparse
import asyncio
from contextlib import AsyncExitStack
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import mkstemp

from openai import APIConnectionError, APIStatusError

from backend.llm.OpenRouterProvider import OpenRouterProvider
from backend.models.query_models import RetrievedDocument
from backend.services.rag import generate_answer, reasnoningmodel_hardcoded, smallmodel
from tests.automated_rag_tests.test_discrete_mathematics_retrieval import QUESTIONS, QUESTION_ROW


DIRECTORY = Path(__file__).resolve().parent
CONTEXT_FILE = DIRECTORY / "discrete_mathematics_retrieval_contexts.jsonl"
OUTPUT_FILE = DIRECTORY / "discrete_mathematics_llm_answers.json"
MODEL_IDS = (reasnoningmodel_hardcoded(), smallmodel())
REQUEST_INTERVAL = 3.2


def load_cases() -> list[dict]:
    questions = QUESTION_ROW.findall(QUESTIONS.read_text(encoding="utf-8"))
    contexts = [
        json.loads(line)
        for line in CONTEXT_FILE.read_text(encoding="utf-8").splitlines()
    ]
    expected_ids = list(range(1, 41))
    if [int(number) for number, _, _ in questions] != expected_ids:
        raise ValueError("The worksheet must contain questions 1 through 40 in order.")
    if [row["question_id"] for row in contexts] != expected_ids:
        raise ValueError("The context snapshot must contain questions 1 through 40 in order.")

    return [
        {"question_id": row["question_id"], "question": question, "context": row["results"]}
        for (_, question, _), row in zip(questions, contexts, strict=True)
    ]


def save_report(report: dict, path: Path) -> None:
    descriptor, filename = mkstemp(dir=path.parent, suffix=".tmp")
    temporary_path = Path(filename)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def has_answer(entry: dict | str | None) -> bool:
    answer = entry.get("answer") if isinstance(entry, dict) else entry
    return isinstance(answer, str) and bool(answer.strip())


async def run(api_key: str, max_requests: int, output_path: Path = OUTPUT_FILE) -> int:
    cases = load_cases()
    inputs = json.dumps({"models": MODEL_IDS, "cases": cases}, sort_keys=True).encode("utf-8")
    signature = hashlib.sha256(inputs).hexdigest()

    if output_path.exists():
        report = json.loads(output_path.read_text(encoding="utf-8-sig"))
        if report["input_sha256"] != signature:
            raise ValueError(f"{output_path.name} belongs to different inputs. Move it before starting a new run.")
    else:
        report = {
            "input_sha256": signature,
            "models": MODEL_IDS,
            "questions": [{**case, "answers": dict.fromkeys(MODEL_IDS)} for case in cases],
        }
        save_report(report, output_path)

    pending = [
        (row, model)
        for row in report["questions"]
        for model in MODEL_IDS
        if not has_answer(row["answers"][model])
    ]
    total = len(cases) * len(MODEL_IDS)
    completed = total - len(pending)
    if not pending:
        print(f"All {total} answers are saved in {output_path}.")
        return 0

    first_row, first_model = pending[0]
    print(f"{completed}/{total} answers already saved. Next: Q{first_row['question_id']:02} {first_model}.")
    loop = asyncio.get_running_loop()
    next_request = loop.time()
    async with AsyncExitStack() as stack:
        providers = {}
        for model in MODEL_IDS:
            provider = OpenRouterProvider(api_key, model)
            provider.client.max_retries = 0
            stack.push_async_callback(provider.close)
            providers[model] = provider

        for row, model in pending[:max_requests]:
            question_id = row["question_id"]
            documents = [
                RetrievedDocument(term_id=f"{question_id}-{rank}", **result)
                for rank, result in enumerate(row["context"], 1)
            ]
            await asyncio.sleep(max(0, next_request - loop.time()))
            next_request = loop.time() + REQUEST_INTERVAL
            print(f"Q{question_id:02} {model} ... ", end="", flush=True)
            stop_reason = None
            try:
                answer = "".join([
                    chunk async for chunk in generate_answer(row["question"], documents, providers[model])
                ])
                if not answer.strip():
                    raise RuntimeError("The provider returned an empty answer.")
                row["answers"][model] = {"answer": answer}
                completed += 1
            except APIConnectionError:
                stop_reason = "Could not connect to OpenRouter."
                row["answers"][model] = {"error": stop_reason}
            except APIStatusError as exc:
                error = f"OpenRouter returned HTTP {exc.status_code}."
                row["answers"][model] = {"error": error, "status_code": exc.status_code}
                if exc.status_code in {401, 403, 404, 429}:
                    stop_reason = error
            except RuntimeError as exc:
                row["answers"][model] = {"error": str(exc)}
            save_report(report, output_path)
            print(row["answers"][model].get("error", "saved"))
            if stop_reason:
                print(f"Run paused. Progress saved to {output_path}.", file=sys.stderr)
                return 1

    print(f"{completed}/{total} answers saved to {output_path}.")
    return 0 if completed == total or len(pending) > max_requests else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-requests", type=int, default=80)
    args = parser.parse_args()
    if args.max_requests < 1:
        parser.error("--max-requests must be positive.")
    api_key = (os.getenv("OPEN_ROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEY") or "").strip()
    if not api_key:
        parser.error("Set OPEN_ROUTER_API_KEY or OPENROUTER_API_KEY.")
    try:
        return asyncio.run(run(api_key, args.max_requests))
    except (ImportError, OSError, ValueError) as exc:
        print(f"Run stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
