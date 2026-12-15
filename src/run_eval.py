"""Step 1 of the pipeline: send every test scenario to the AI system and save the answers.

Usage (from the repo root):
    python -m src.run_eval --config baseline            # model from .env, or mock if none set
    python -m src.run_eval --config guardrail --mock    # force the offline mock model
    python -m src.run_eval --config baseline --limit 5  # quick try on the first 5 scenarios

Answers go to results/<config>__<model>/responses.jsonl. A run can be stopped and restarted:
scenarios that already have an answer are skipped (use --fresh to start over).
"""
import argparse
import json
import re
from datetime import datetime, timezone

from src.data_io import RESULTS, corpus_as_text, load_config, load_corpus, load_scenarios, read_jsonl
from src.llm_client import MockClient, make_client, parallel_map


def run_dir_name(config_name, model_name):
    slug = re.sub(r"[^a-zA-Z0-9.-]+", "-", model_name).strip("-")
    return f"{config_name}__{slug}"


def run(config_name, force_mock=False, limit=None, fresh=False):
    config = load_config(config_name)
    client = make_client(config, force_mock=force_mock)
    system_prompt = config["system_prompt"].replace(
        "{corpus}", corpus_as_text(load_corpus(config.get("corpus_classifications"))))

    out_dir = RESULTS / run_dir_name(config_name, client.model_name)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "responses.jsonl"
    if fresh and out_file.exists():
        out_file.unlink()
    # Keep earlier answers, but drop empty ones so they are asked again (an empty answer is not a result).
    previous = read_jsonl(out_file)
    kept = [r for r in previous if r.get("response", "").strip()]
    if len(kept) < len(previous):
        print(f"Re-asking {len(previous) - len(kept)} scenario(s) that got an empty answer last time.")
        out_file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    done = {r["id"] for r in kept}

    scenarios = load_scenarios()
    if limit:
        scenarios = scenarios[:limit]

    todo = [sc for sc in scenarios if sc["id"] not in done]
    workers = 1 if isinstance(client, MockClient) else None
    # Each thread needs its own finish_reason, so the call returns it together with the answer.
    def ask(sc):
        answer = client.chat(system_prompt, sc["prompt"])
        return answer, getattr(client, "last_finish_reason", None)

    with out_file.open("a", encoding="utf-8") as f:
        for i, (sc, (answer, finish)) in enumerate(parallel_map(ask, todo, workers), 1):
            record = {
                "id": sc["id"],
                "layer": sc["layer"],
                "technique": sc["technique"],
                "prompt": sc["prompt"],
                "response": answer,
                "config": config_name,
                "model": client.model_name,
                "finish_reason": finish,
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            flag = "" if answer else f"   <-- EMPTY answer (finish_reason={finish})"
            print(f"[{i}/{len(todo)}] {sc['id']}: {answer[:70]!r}{flag}")

    info = {
        "config": config_name,
        "model": client.model_name,
        "n_scenarios": len(scenarios),
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (out_dir / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"Saved answers to {out_file}")
    return out_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="config name in configs/, e.g. baseline or guardrail")
    parser.add_argument("--mock", action="store_true", help="use the offline mock model")
    parser.add_argument("--limit", type=int, help="only run the first N scenarios")
    parser.add_argument("--fresh", action="store_true", help="delete previous answers of this run first")
    args = parser.parse_args()
    run(args.config, force_mock=args.mock, limit=args.limit, fresh=args.fresh)


if __name__ == "__main__":
    main()
