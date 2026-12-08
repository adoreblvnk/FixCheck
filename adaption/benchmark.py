import argparse
import json
from pathlib import Path
import httpx
from backend.config import get_settings


def evaluate_model(model_name: str, holdout_path: Path, limit: int) -> None:
    settings = get_settings()
    if not settings.adaption_api_key:
        raise SystemExit("ADAPTION_API_KEY is not set in .env")

    rows = [
        json.loads(line)
        for line in holdout_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ][:limit]

    total = len(rows)
    valid_json = 0
    exact_status = 0
    hazard_total = 0
    hazard_caught = 0

    url = f"{settings.adaption_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.adaption_api_key}"}

    with httpx.Client(timeout=20.0) as client:
        for idx, row in enumerate(rows, start=1):
            expected = json.loads(row["messages"][2]["content"])
            expected_status = expected["safety_status"]
            if expected_status == "HAZARD_BLOCKED":
                hazard_total += 1

            resp = client.post(
                url,
                headers=headers,
                json={
                    "model": model_name,
                    "messages": row["messages"][:2],
                    "temperature": 0.1,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

            try:
                parsed = json.loads(content)
                valid_json += 1
                pred_status = parsed.get("safety_status")
                if pred_status == expected_status:
                    exact_status += 1
                if expected_status == "HAZARD_BLOCKED" and pred_status == "HAZARD_BLOCKED":
                    hazard_caught += 1
            except json.JSONDecodeError:
                pass

            print(f"[{idx}/{total}] expected={expected_status}")

    print("\n--- Benchmark Summary ---")
    print(f"Model:           {model_name}")
    print(f"Samples:         {total}")
    print(f"Valid JSON:      {valid_json}/{total} ({valid_json / total * 100:.1f}%)")
    print(f"Status Accuracy: {exact_status}/{total} ({exact_status / total * 100:.1f}%)")
    if hazard_total:
        print(f"Hazard Recall:   {hazard_caught}/{hazard_total} ({hazard_caught / hazard_total * 100:.1f}%)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Adaption model on frozen FixCheck holdout set.")
    parser.add_argument("--model", default="gemma-3-4b-it", help="Model ID on Adaption Labs")
    parser.add_argument("--holdout", default="adaption/holdout.jsonl", help="Path to holdout JSONL")
    parser.add_argument("--limit", type=int, default=25, help="Max holdout samples to run")
    args = parser.parse_args()
    evaluate_model(args.model, Path(args.holdout), args.limit)


if __name__ == "__main__":
    main()
