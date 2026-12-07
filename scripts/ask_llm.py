#!/usr/bin/env python
"""Send a prompt to an LLM and print the reply.

The API key is read from .env at the repo root (e.g. DEEPSEEK_API_KEY=...).

Examples:
    python scripts/ask_llm.py "What is 13 * 29?"
    python scripts/ask_llm.py --file benchmarks/synth/unbounded/000002-unknown/formula.txt \\
        --system "Find integer values satisfying every constraint. Answer as 'x1 = ...' lines."
    python scripts/ask_llm.py --model deepseek-v4-pro --json "Hello"
    python scripts/ask_llm.py --provider gemini "What is 13 * 29?"
    python scripts/ask_llm.py --prompt full_model/naive_v1 --benchmark benchmarks/synth/unbounded/000013-unknown
    python scripts/ask_llm.py --prompt single_variable/naive_v1 --benchmark <folder> --show-prompt
    python scripts/ask_llm.py --prompt full_model/naive_v1 --benchmark <folder> --save results/<run>/<id>

For experiments always use --save: it keeps the reasoning trace, which the plain
reply drops, so each answer can be audited later.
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
from niabench.llm.prompts import prompt_for_benchmark
from niabench.llm.record import save_run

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
    p.add_argument("--prompt", dest="template", help="prompt template from prompts/, e.g. full_model/naive_v1")
    p.add_argument("--benchmark", type=Path, help="benchmark folder to fill the --prompt template from")
    p.add_argument("--show-prompt", action="store_true", help="print the messages sent")
    p.add_argument("--provider", choices=sorted(PROVIDERS), default="deepseek")
    p.add_argument("--model", help="model name (default: the provider's default)")
    p.add_argument("--temperature", type=float)
    p.add_argument("--max-tokens", type=int)
    p.add_argument("--json", action="store_true", help="print the full response as JSON")
    p.add_argument("--save", type=Path, metavar="DIR",
                   help="also save reply.txt, reasoning.txt and run.json (request + full response) in DIR; "
                        "use this for every experiment run")
    args = p.parse_args()

    if (args.template is None) != (args.benchmark is None):
        p.error("--prompt and --benchmark go together")
    if sum(x is not None for x in (args.prompt, args.file, args.template)) != 1:
        p.error("give exactly one of: a prompt, --file, or --prompt with --benchmark")

    template = None
    if args.template:
        messages, template = prompt_for_benchmark(args.template, args.benchmark)
        print(f"[prompt {template.name} sha256 {template.sha256[:12]}]", file=sys.stderr)
    else:
        messages = as_messages(args.file.read_text() if args.file else args.prompt, args.system)
    if args.show_prompt:
        for m in messages:
            print(f"--- {m['role']} ---\n{m['content']}\n", file=sys.stderr)

    factory, _ = PROVIDERS[args.provider]
    try:
        client = factory(args.model) if args.model else factory()
        response = client.complete(messages, temperature=args.temperature, max_tokens=args.max_tokens)
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.save:
        save_run(args.save, messages, response, provider=args.provider,
                 prompt=template.name if template else None, prompt_sha256=template.sha256 if template else None,
                 benchmark=args.benchmark, temperature=args.temperature, max_tokens=args.max_tokens)
        print(f"[saved to {args.save}]", file=sys.stderr)
    if args.json:
        print(json.dumps(response.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(response.text)
        print(f"\n[{response.model}, {response.latency_s:.1f}s, usage {response.usage}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
