"""Fine-tunes the direct lane's planner on Tinker. Without --go it spends nothing: it prints what it would cost.

    python training/train.py                          the price
    TINKER_API_KEY=... python training/train.py --go --max-usd 80

Needs `pip install tinker jinja2`. Prices are from Tinker's price page as a web search
showed it on 22 December 2026: look at the page before you start.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = "Qwen/Qwen3.8-27B"
USD_PER_M = 4.103  # training, 64K context
CHARS_PER_TOKEN = 3.23  # counted once with the real tokenizer


def load(name: str) -> list[dict]:
    with gzip.open(os.path.join(HERE, "data", name + ".jsonl.gz"), "rt") as f:
        return [json.loads(line) for line in f]


def cost(rows: list[dict], epochs: int) -> tuple[float, float]:
    """(million tokens, dollars): every token of an example is billed, not only the reply."""
    m = epochs * sum(len(x["content"]) for r in rows for x in r["messages"]) / CHARS_PER_TOKEN / 1e6
    return m, m * USD_PER_M


def example(tok, messages: list[dict]) -> tuple[list[int], list[int]]:
    """(tokens, 1 where it is to learn): only the last reply counts."""
    ask = tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    before = tok.encode(ask, add_special_tokens=False)
    reply = tok.encode(messages[-1]["content"] + tok.eos_token, add_special_tokens=False)
    return before + reply, [0] * len(before) + [1] * len(reply)


def datum(types, tok, messages):
    tokens, learn = example(tok, messages)
    return types.Datum(
        model_input=types.ModelInput.from_ints(tokens[:-1]),
        loss_fn_inputs=dict(target_tokens=tokens[1:], weights=[float(x) for x in learn[1:]]),
    )


def loss(result, data) -> float:
    total = count = 0.0
    for out, d in zip(result.loss_fn_outputs, data):
        w = d.loss_fn_inputs["weights"].data
        total -= sum(a * b for a, b in zip(out["logprobs"].data, w))
        count += sum(w)
    return total / max(1, count)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--rate", type=float, default=1e-4)
    ap.add_argument("--name", default="paraglide-planner")
    ap.add_argument("--tokenizer", default="", help="a folder with the model's vocab.json, merges.txt and configs")
    ap.add_argument("--go", action="store_true", help="really train, for money")
    ap.add_argument("--max-usd", type=float, default=0)
    a = ap.parse_args()
    train, dev = load("train"), load("dev")
    million, usd = cost(train, a.epochs)
    print(f"{len(train)} examples, {a.epochs} epochs: {million:.1f}M tokens, about ${usd:.0f}")
    if not a.go:
        return
    if usd > a.max_usd:
        raise SystemExit(f"that is over --max-usd {a.max_usd:g}")

    import tinker
    from tinker import types

    client = tinker.ServiceClient().create_lora_training_client(base_model=MODEL, rank=a.rank, seed=1)
    client = client.result() if hasattr(client, "result") else client
    if a.tokenizer:
        from transformers import AutoTokenizer

        tok = AutoTokenizer.from_pretrained(a.tokenizer)
    else:
        tok = client.get_tokenizer()
    held = [datum(types, tok, r["messages"]) for r in dev]
    exact = a.epochs * sum(len(example(tok, r["messages"])[0]) for r in train) / 1e6 * USD_PER_M
    print(f"counted with the real tokenizer: ${exact:.0f}")
    if exact > a.max_usd:
        raise SystemExit("over --max-usd: nothing was trained")

    def check(when):
        parts = [held[i : i + a.batch] for i in range(0, len(held), a.batch)]
        losses = [loss(client.forward(p, "cross_entropy").result(), p) for p in parts]
        print(f"{when}: loss on examples it does not train on {sum(losses) / len(losses):.4f}", flush=True)

    check("before")
    steps = a.epochs * -(-len(train) // a.batch)
    n, rng = 0, random.Random(1)
    for epoch in range(a.epochs):
        rng.shuffle(train)
        for i in range(0, len(train), a.batch):
            data = [datum(types, tok, r["messages"]) for r in train[i : i + a.batch]]
            done = client.forward_backward(data, "cross_entropy")
            client.optim_step(types.AdamParams(learning_rate=a.rate * (1 - n / steps))).result()
            n += 1
            if n % 10 == 0:
                print(f"step {n}/{steps}: loss {loss(done.result(), data):.4f}", flush=True)
        check(f"after epoch {epoch + 1}")
        client.save_state(f"{a.name}-{epoch + 1}").result()
    print("to serve:", client.save_weights_for_sampler(a.name).result().path)


if __name__ == "__main__":
    main()
