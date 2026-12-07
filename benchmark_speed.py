"""
Local LLM benchmark client for LM Studio's OpenAI-compatible API.
Run: python benchmark_speed.py
Requires: requests
"""

import argparse
import csv
import json
import statistics
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = ROOT / "config.json"
DEFAULTS = {
    "base_url": "http://localhost:1235/v1",
    "repeats": 3,
    "max_token_tests": [100, 500, 2000],
    "temperature": 0.7,
    "request_timeout_seconds": 600,
    "connect_timeout_seconds": 15,
    "warmup_max_tokens": 50,
    "results_dir": "results",
    "prompt": (
        "Explain a practical software engineering concept clearly. "
        "Include a definition, how it works, a practical example, "
        "and common mistakes or limitations. Be technically accurate."
    )
}


def load_config():
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULTS, indent=2), encoding="utf-8")
        print("Created default config.json.")
    try:
        supplied = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read config.json: {exc}") from exc
    if not isinstance(supplied, dict):
        raise ValueError("config.json must contain a JSON object.")
    cfg = {**DEFAULTS, **supplied}
    cfg["base_url"] = str(cfg["base_url"]).rstrip("/")
    if not cfg["base_url"]:
        raise ValueError("base_url cannot be empty.")
    if (
        not isinstance(cfg["repeats"], int)
        or isinstance(cfg["repeats"], bool)
        or not 1 <= cfg["repeats"] <= 100
    ):
        raise ValueError("repeats must be an integer from 1 to 100.")
    limits = cfg["max_token_tests"]
    if not isinstance(limits, list) or not limits or any(
        not isinstance(x, int) or x <= 0 for x in limits
    ):
        raise ValueError("max_token_tests must be a non-empty list of positive integers.")
    for key in ("request_timeout_seconds", "connect_timeout_seconds", "warmup_max_tokens"):
        if not isinstance(cfg[key], int) or cfg[key] <= 0:
            raise ValueError(f"{key} must be a positive integer.")
    if not isinstance(cfg["temperature"], (int, float)):
        raise ValueError("temperature must be numeric.")
    if not isinstance(cfg["prompt"], str) or not cfg["prompt"].strip():
        raise ValueError("prompt cannot be empty.")
    return cfg


def discover_models(cfg):
    response = requests.get(
        f"{cfg['base_url']}/models",
        timeout=cfg["connect_timeout_seconds"]
    )
    response.raise_for_status()
    models = response.json().get("data", [])
    ids = [item["id"] for item in models if item.get("id")]
    if not ids:
        raise RuntimeError("No models were returned by LM Studio.")
    return ids


def select_model(ids, base_url):
    print("\n" + "-" * 42)
    print("             LOCAL LLM BENCHMARK TOOL")
    print("-" * 42)
    print(f"Connected to: {base_url}\n")
    for i, model_id in enumerate(ids, 1):
        print(f" [{i}] {model_id}")
    print("\n [0] Exit")
    while True:
        raw = input("\nSelect a model: ").strip()
        if raw == "0":
            return None
        try:
            choice = int(raw)
        except ValueError:
            print("Enter a number from the list.")
            continue
        if 1 <= choice <= len(ids):
            return ids[choice - 1]
        print(f"Choose 1-{len(ids)}, or 0 to exit.")



def select_tests(configured_limits):
    """Let the user choose one, several, or all configured token-limit tests."""
    limits = list(configured_limits)

    print("\n" + "-" * 42)
    print("          SELECT BENCHMARK TESTS")
    print("-" * 42)
    for index, limit in enumerate(limits, start=1):
        print(f" [{index}] {limit} Tokens")
    print(f" [{len(limits) + 1}] Run All Tests")
    print(f" [{len(limits) + 2}] Custom Selection")
    print(" [0] Exit")

    all_option = len(limits) + 1
    custom_option = len(limits) + 2

    while True:
        raw = input("\nSelect test option: ").strip()

        if raw == "0":
            return []

        try:
            choice = int(raw)
        except ValueError:
            print("Enter a valid menu number.")
            continue

        if 1 <= choice <= len(limits):
            return [limits[choice - 1]]
        if choice == all_option:
            return limits
        if choice == custom_option:
            print(
                "Enter the test numbers separated by commas "
                "(example: 1,3)."
            )
            while True:
                selection = input("Custom tests: ").strip()
                try:
                    indexes = [int(item.strip()) for item in selection.split(",")]
                    if not indexes or any(
                        index < 1 or index > len(limits) for index in indexes
                    ):
                        raise ValueError
                    if len(set(indexes)) != len(indexes):
                        print("Duplicate selections are not needed. Try again.")
                        continue
                    return [limits[index - 1] for index in sorted(indexes)]
                except ValueError:
                    print(f"Choose comma-separated numbers from 1 to {len(limits)}.")
        else:
            print(f"Choose 0-{custom_option}.")


def summarize_combined(results):
    """Aggregate all completed runs across the selected test groups."""
    all_runs = [run for runs in results.values() for run in runs]
    if not all_runs:
        return None

    total_tokens = sum(run["completion_tokens"] for run in all_runs)
    total_generation_time = sum(
        run["elapsed_after_first_output_seconds"] for run in all_runs
    )
    speeds = [
        run["tokens_per_second"] for run in all_runs
        if run["tokens_per_second"] is not None
    ]
    ttfts = [run["ttft_seconds"] for run in all_runs]

    return {
        "completed_runs": len(all_runs),
        "total_completion_tokens": total_tokens,
        "overall_generation_tokens_per_second": round(
            total_tokens / total_generation_time, 4
        ) if total_generation_time > 0 else None,
        "average_run_tokens_per_second": round(
            statistics.mean(speeds), 4
        ) if speeds else None,
        "median_run_tokens_per_second": round(
            statistics.median(speeds), 4
        ) if speeds else None,
        "average_ttft_seconds": round(statistics.mean(ttfts), 4),
        "median_ttft_seconds": round(statistics.median(ttfts), 4)
    }



def select_repeats(default_value=3):
    """Let the user choose the number of repetitions per test."""
    presets = [1, 2, 3, 5, 10]
    max_repeats = 100

    print("\n" + "-" * 52)
    print("          SELECT REPEATS PER TEST")
    print("-" * 52)
    for index, value in enumerate(presets, start=1):
        note = "  [RECOMMENDED]" if value == 3 else ""
        print(f" [{index}] {value} repeat(s){note}")
    print(f" [{len(presets) + 1}] Custom value (1 to {max_repeats})")
    print(" [0] Exit")

    while True:
        raw = input(f"\nSelect repeats (default {default_value}): ").strip()
        if raw == "":
            return int(default_value)
        if raw == "0":
            return None
        try:
            choice = int(raw)
        except ValueError:
            print("Enter a menu number, or choose Custom.")
            continue

        if 1 <= choice <= len(presets):
            return presets[choice - 1]

        if choice == len(presets) + 1:
            while True:
                custom_raw = input(
                    f"Enter custom repeats (1 to {max_repeats}): "
                ).strip()
                try:
                    value = int(custom_raw)
                except ValueError:
                    print("Please enter a whole number.")
                    continue
                if not 1 <= value <= max_repeats:
                    print(f"Choose a whole number from 1 to {max_repeats}.")
                    continue
                if value > 20:
                    confirm = input(
                        "Warning: a high repeat count can make the benchmark "
                        "take a long time. Continue? [y/N]: "
                    ).strip().lower()
                    if confirm not in {"y", "yes"}:
                        continue
                return value

        print(f"Choose 0-{len(presets) + 1}.")

def select_temperature(default_value=0.0):
    """Offer common temperature presets and a validated custom value."""
    presets = [
        (0.0, "Most consistent; recommended for baseline performance tests"),
        (0.2, "Low randomness; more predictable responses"),
        (0.5, "Balanced, with some variation"),
        (0.7, "Moderate variation; common general-purpose setting"),
        (1.0, "Higher variation; more diverse outputs"),
        (1.5, "High randomness; outputs may become less consistent")
    ]

    print("\n" + "-" * 52)
    print("             SELECT TEMPERATURE")
    print("-" * 52)
    for index, (value, description) in enumerate(presets, start=1):
        recommended = "  [RECOMMENDED]" if value == 0.0 else ""
        print(f" [{index}] {value:.1f} - {description}{recommended}")
    print(f" [{len(presets) + 1}] Custom value (0.0 to 2.0)")
    print(" [0] Exit")

    while True:
        raw = input(f"\nSelect temperature (default {default_value:.1f}): ").strip()
        if raw == "":
            return float(default_value)
        if raw == "0":
            return None

        try:
            choice = int(raw)
        except ValueError:
            print("Enter a menu number, or choose Custom.")
            continue

        if 1 <= choice <= len(presets):
            value = presets[choice - 1][0]
            if value >= 1.5:
                confirm = input(
                    "Warning: high temperature can make outputs less consistent. "
                    "Continue? [y/N]: "
                ).strip().lower()
                if confirm not in {"y", "yes"}:
                    continue
            return value

        if choice == len(presets) + 1:
            while True:
                custom_raw = input("Enter custom temperature (0.0 to 2.0): ").strip()
                try:
                    value = float(custom_raw)
                except ValueError:
                    print("Please enter a valid number, for example 0.8.")
                    continue

                if not 0.0 <= value <= 2.0:
                    print(
                        "Value out of supported range. Choose a value from "
                        "0.0 to 2.0. Negative values and values above 2.0 are rejected."
                    )
                    continue

                if value > 1.0:
                    confirm = input(
                        "Warning: values above 1.0 increase randomness and may "
                        "reduce consistency. Use this value? [y/N]: "
                    ).strip().lower()
                    if confirm not in {"y", "yes"}:
                        continue
                return value

        print(f"Choose 0-{len(presets) + 1}.")

def run_stream(model_id, token_limit, cfg):
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": cfg["prompt"]}],
        "temperature": cfg["temperature"],
        "max_tokens": token_limit,
        "stream": True,
        "stream_options": {"include_usage": True}
    }
    start = time.perf_counter()
    first_output = None
    completion_tokens = None
    content_chars = reasoning_chars = 0
    timeout = (cfg["connect_timeout_seconds"], cfg["request_timeout_seconds"])

    with requests.post(
        f"{cfg['base_url']}/chat/completions",
        json=payload, stream=True, timeout=timeout
    ) as response:
        if not response.ok:
            raise RuntimeError(
                f"LM Studio HTTP {response.status_code}: {response.text[:1500]}"
            )
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            if isinstance(line, bytes):
                line = line.decode("utf-8", errors="replace")
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            choices = chunk.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                content = delta.get("content") or ""
                reasoning = delta.get("reasoning") or ""
                content_chars += len(content)
                reasoning_chars += len(reasoning)
                if first_output is None and (content or reasoning):
                    first_output = time.perf_counter()
            usage = chunk.get("usage")
            if usage and usage.get("completion_tokens") is not None:
                completion_tokens = usage["completion_tokens"]

    end = time.perf_counter()
    if first_output is None:
        raise RuntimeError("No non-empty content/reasoning output received.")
    if completion_tokens is None:
        raise RuntimeError(
            "API did not return completion_tokens. Check LM Studio support for "
            "stream_options.include_usage; speed will not be estimated."
        )
    if completion_tokens <= 0:
        raise RuntimeError(f"Invalid completion_tokens value: {completion_tokens}")

    ttft = first_output - start
    elapsed_after_first = end - first_output
    return {
        "completion_tokens": completion_tokens,
        "ttft_seconds": round(ttft, 6),
        "elapsed_after_first_output_seconds": round(elapsed_after_first, 6),
        "total_elapsed_seconds": round(end - start, 6),
        "tokens_per_second": round(completion_tokens / elapsed_after_first, 4)
            if elapsed_after_first > 0 else None,
        "content_characters": content_chars,
        "reasoning_characters": reasoning_chars
    }


def summarize(results):
    rows = []
    for limit, runs in results.items():
        if not runs:
            continue
        speeds = [r["tokens_per_second"] for r in runs if r["tokens_per_second"] is not None]
        ttfts = [r["ttft_seconds"] for r in runs]
        totals = [r["total_elapsed_seconds"] for r in runs]
        tokens = [r["completion_tokens"] for r in runs]
        rows.append({
            "max_tokens_limit": limit,
            "completed_runs": len(runs),
            "average_completion_tokens": round(statistics.mean(tokens), 2),
            "average_tokens_per_second": round(statistics.mean(speeds), 4) if speeds else None,
            "median_tokens_per_second": round(statistics.median(speeds), 4) if speeds else None,
            "average_ttft_seconds": round(statistics.mean(ttfts), 4),
            "median_ttft_seconds": round(statistics.median(ttfts), 4),
            "average_total_elapsed_seconds": round(statistics.mean(totals), 4)
        })
    return rows


def save_results(model_id, test_id, results, cfg, status, selected_tests):
    folder = ROOT / cfg["results_dir"]
    folder.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c if c.isalnum() or c in "-_." else "_" for c in model_id)
    stem = folder / f"speed_{safe_name}_{test_id[:8]}"
    raw_rows = []
    for limit, runs in results.items():
        for run_no, result in enumerate(runs, 1):
            raw_rows.append({
                "test_id": test_id,
                "model_id": model_id,
                "max_tokens_limit": limit,
                "run": run_no,
                **result
            })

    csv_path = None
    if raw_rows:
        csv_path = stem.with_suffix(".csv")
        with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=list(raw_rows[0]))
            writer.writeheader()
            writer.writerows(raw_rows)

    json_path = stem.with_suffix(".json")
    report = {
        "test_id": test_id,
        "status": status,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "server_base_url": cfg["base_url"],
        "model_id": model_id,
        "test_configuration": {
            "temperature": cfg["temperature"],
            "repeats_per_test": cfg["repeats"],
            "max_token_limits": selected_tests,
            "warmup_max_tokens": cfg["warmup_max_tokens"],
            "prompt": cfg["prompt"]
        },
        "raw_runs": raw_rows,
        "selected_tests": selected_tests,
        "summary": summarize(results),
        "combined_summary": (
            summarize_combined(results)
            if sum(bool(runs) for runs in results.values()) > 1
            else None
        ),
        "measurement_notes": [
            "max_tokens is an upper bound, not a guaranteed output length.",
            "TTFT is request-start to the first non-empty content/reasoning delta.",
            "Tokens/sec uses API-reported completion_tokens divided by elapsed time from first output to stream end.",
            "The generation interval includes stream/network overhead; it is not a pure GPU kernel timing.",
            "Runtime settings not exposed by the API are not guessed."
        ]
    }
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return csv_path, json_path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Benchmark a model through LM Studio's OpenAI-compatible API."
    )
    parser.add_argument("--model-id", help="Exact LM Studio OpenAI-compatible model ID.")
    parser.add_argument("--tests", help="Comma-separated max-token limits, e.g. 100,500,2000.")
    parser.add_argument("--temperature", type=float, help="Sampling temperature (0.0-2.0).")
    parser.add_argument("--repeats", type=int, help="Repetitions per test (1-100).")
    parser.add_argument("--session-id", help="Shared ID for correlating speed and hardware reports.")
    args = parser.parse_args(argv)
    automated = args.model_id is not None

    try:
        cfg = load_config()
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        return

    print("Connecting to LM Studio...")
    try:
        model_ids = discover_models(cfg)
    except requests.RequestException as exc:
        print(f"Could not connect to {cfg['base_url']}: {exc}")
        print("Start LM Studio Local Server and verify config.json.")
        return
    except (ValueError, RuntimeError) as exc:
        print(f"Model discovery failed: {exc}")
        return

    if automated:
        model_id = args.model_id
        if model_id not in model_ids:
            print(f"Requested model ID is not available from LM Studio: {model_id}")
            print("Available model IDs:")
            for available_id in model_ids:
                print(f" - {available_id}")
            return
        try:
            selected_tests = [int(item.strip()) for item in args.tests.split(",")]
            if (not selected_tests or any(value <= 0 for value in selected_tests)
                    or len(set(selected_tests)) != len(selected_tests)):
                raise ValueError
            if args.temperature is None or not 0.0 <= args.temperature <= 2.0:
                raise ValueError
            if args.repeats is None or not 1 <= args.repeats <= 100:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            print("Invalid automated settings. Check --tests, --temperature, and --repeats.")
            return
        cfg["temperature"] = args.temperature
        cfg["repeats"] = args.repeats
        test_id = args.session_id or str(uuid.uuid4())
    else:
        model_id = select_model(model_ids, cfg["base_url"])
        if model_id is None:
            print("Benchmark cancelled.")
            return

        selected_tests = select_tests(cfg["max_token_tests"])
        if not selected_tests:
            print("No tests selected. Benchmark cancelled.")
            return

        selected_temperature = select_temperature(cfg["temperature"])
        if selected_temperature is None:
            print("Benchmark cancelled.")
            return
        cfg["temperature"] = selected_temperature

        selected_repeats = select_repeats(cfg["repeats"])
        if selected_repeats is None:
            print("Benchmark cancelled.")
            return
        cfg["repeats"] = selected_repeats
        test_id = str(uuid.uuid4())

    results = {limit: [] for limit in selected_tests}

    print(f"\\nSelected model: {model_id}")
    print(f"Selected tests: {selected_tests}")
    print(f"Repeats per test: {cfg['repeats']}")
    print(f"Temperature: {cfg['temperature']}")

    if not automated:
        if input("\\nStart benchmark? [Y/N]: ").strip().lower() not in {"y", "yes"}:
            print("Benchmark cancelled.")
            return

    status = "running"
    try:
        print("\nWarming up model (excluded from recorded results)...")
        run_stream(model_id, cfg["warmup_max_tokens"], cfg)

        for limit in selected_tests:
            print(f"\n--- TEST: {limit} MAX TOKENS ---")
            for run_no in range(1, cfg["repeats"] + 1):
                print(f"Run {run_no}/{cfg['repeats']}... ", end="", flush=True)
                result = run_stream(model_id, limit, cfg)
                results[limit].append(result)

                # Persist a checkpoint after every completed run.
                save_results(
                    model_id, test_id, results, cfg, status, selected_tests
                )
                print(
                    f"{result['tokens_per_second']:.2f} tok/s | "
                    f"TTFT: {result['ttft_seconds']:.2f}s | "
                    f"Actual tokens: {result['completion_tokens']}"
                )

        status = "completed"

    except KeyboardInterrupt:
        status = "interrupted"
        print("\nBenchmark interrupted by user.")
    except (requests.RequestException, RuntimeError, ValueError) as exc:
        status = "failed"
        print(f"\nBenchmark stopped: {exc}")
    finally:
        if any(results.values()):
            csv_path, json_path = save_results(
                model_id, test_id, results, cfg, status, selected_tests
            )
            print("\nSaved results:")
            if csv_path:
                print(f"CSV:  {csv_path}")
            print(f"JSON: {json_path}")

    if any(results.values()):
        print("\n" + "-" * 42 + "\nINDIVIDUAL TEST RESULTS\n" + "-" * 42)
        for row in summarize(results):
            print(f"\n{row['max_tokens_limit']} MAX TOKENS")
            print(f"Completed runs: {row['completed_runs']}")
            print(f"Average speed: {row['average_tokens_per_second']:.2f} tok/s")
            print(f"Median speed:  {row['median_tokens_per_second']:.2f} tok/s")
            print(f"Average TTFT:  {row['average_ttft_seconds']:.2f} sec")
            print(f"Average actual tokens: {row['average_completion_tokens']:.1f}")

        completed_test_groups = sum(bool(runs) for runs in results.values())
        if completed_test_groups > 1:
            combined = summarize_combined(results)
            print("\n" + "-" * 42 + "\nCOMBINED SUMMARY\n" + "-" * 42)
            print(f"Completed runs: {combined['completed_runs']}")
            print(f"Total completion tokens: {combined['total_completion_tokens']}")
            print(
                "Overall generation speed: "
                f"{combined['overall_generation_tokens_per_second']:.2f} tok/s"
            )
            print(
                "Average run speed: "
                f"{combined['average_run_tokens_per_second']:.2f} tok/s"
            )
            print(
                "Median run speed: "
                f"{combined['median_run_tokens_per_second']:.2f} tok/s"
            )
            print(f"Average TTFT: {combined['average_ttft_seconds']:.2f} sec")
            print(f"Median TTFT:  {combined['median_ttft_seconds']:.2f} sec")

    if status == "completed":
        print("\nBenchmark completed.")
    elif status in {"interrupted", "failed"}:
        print(f"\nBenchmark ended with status: {status}. Partial results were retained.")


if __name__ == "__main__":
    main()
