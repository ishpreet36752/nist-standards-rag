"""Run retrieval ablations and a paired answer replay on the fixed 12-case suite."""

import argparse
import json
from pathlib import Path

from eval_suite import run_suite
from experiment import ROOT
from hybrid_search import MODEL_DIRECTORY, STRATEGIES, RevisionSearch, artifact_metadata, fetch_models


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-models", action="store_true")
    parser.add_argument("--compare-retrieval", action="store_true", help="compare all retrieval arms without generation")
    parser.add_argument("--variant", choices=STRATEGIES, default="terminology")
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIRECTORY)
    parser.add_argument("--model", default="qwen2.5-1.5b-instruct-q4_k_m")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8817/v1/chat/completions")
    parser.add_argument("--replay-model-arms", type=Path, help="reuse verified model outputs from the same retrieval and settings")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.fetch_models:
        fetch_models(args.model_dir)
        print(args.model_dir)
        return

    search = RevisionSearch(args.model_dir, STRATEGIES if args.compare_retrieval else (args.variant,))
    metadata = artifact_metadata(args.model_dir)
    args.retrieve_only = args.compare_retrieval
    if args.replay_model_arms:
        if args.compare_retrieval:
            parser.error("--replay-model-arms requires an answer run")
        replay = json.loads(args.replay_model_arms.read_text(encoding="utf-8"))
        if replay.get("search") != metadata:
            raise ValueError("Model replay used different search artifacts or settings")

    def run_variant(strategy):
        def select(question, library, chunks, index):
            return search.evidence(question, library, chunks, index)[strategy]

        print(f"Retrieval: {strategy}", flush=True)
        return run_suite(args, select_evidence=select, retrieval_method=strategy)

    if args.compare_retrieval:
        baseline = run_suite(args)
        variants = {"baseline": baseline, **{name: run_variant(name) for name in STRATEGIES}}
        report = {"search": metadata, "fixture_sha256": baseline["method"]["fixture_sha256"],
                  "publications": baseline["publications"], "variants": {
                      name: {"summary": result["summary"], "runs": result["runs"]} for name, result in variants.items()
                  }}
        print(json.dumps({name: result["summary"] for name, result in variants.items()}, indent=2))
        default = "hybrid-retrieval-results.json"
    else:
        report = {**run_variant(args.variant), "search": metadata}
        print(json.dumps(report["summary"], indent=2))
        default = "hybrid-answer-results.json"
    output = args.output or ROOT / "eval" / default
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(output)


if __name__ == "__main__":
    main()
