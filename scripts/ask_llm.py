#!/usr/bin/env python
"""Send a prompt to an LLM and print the reply.

The API key is read from .env at the repo root (e.g. DEEPSEEK_API_KEY=...).

Examples:
    python scripts/ask_llm.py "What is 13 * 29?"
    python scripts/ask_llm.py --file benchmarks/synth/unbounded/000002-unknown/formula.txt \\
        --system "Find integer values satisfying every constraint. Answer as 'x1 = ...' lines."
    python scripts/ask_llm.py --model deepseek-v4-pro --json "Hello"
    python scripts/ask_llm.py --provider gemini "What is 13 * 29?"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from niabench.llm import LLMError
from niabench.llm.base import as_messages
from niabench.llm.deepseek import MODELS as DEEPSEEK_MODELS, deepseek_client
from niabench.llm.gemini import MODELS as GEMINI_MODELS, gemini_client

# provider name -> (client factory, known models). Add new providers here.
PROVIDERS = {
    "deepseek": (deepseek_client, DEEPSEEK_MODELS),
    "gemini": (gemini_client, GEMINI_MODELS),
}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("prompt", nargs="?", help="prompt text (or use --file)")
    p.add_argument("--file", type=Path, help="read the prompt from a file")
    p.add_argument("--system", help="system message")
    p.add_argument("--provider", choices=sorted(PROVIDERS), default="deepseek")
    p.add_argument("--model", help="model name (default: the provider's default)")
    p.add_argument("--temperature", type=float)
    p.add_argument("--max-tokens", type=int)
    p.add_argument("--json", action="store_true", help="print the full response as JSON")
    args = p.parse_args()

    if (args.prompt is None) == (args.file is None):
        p.error("give exactly one of a prompt or --file")
    prompt = args.file.read_text() if args.file else args.prompt

    factory, _ = PROVIDERS[args.provider]
    try:
        client = factory(args.model) if args.model else factory()
        response = client.complete(as_messages(prompt, args.system),
                                   temperature=args.temperature, max_tokens=args.max_tokens)
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(response.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(response.text)
        print(f"\n[{response.model}, {response.latency_s:.1f}s, usage {response.usage}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
