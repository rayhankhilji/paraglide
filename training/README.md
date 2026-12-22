# Training the planner

Paraglide's fast lane asks one small open model, Qwen3.8 27B, what to do. This folder prepares a fine-tune of it.
Nothing has been trained yet.

## The data

`data/train.jsonl.gz` has 2,401 examples from 69 kinds of request, `data/dev.jsonl.gz` another 102. Each is one reply:
what the planner was told about a made-up Mac, and the lines it wrote. They come from 14,641 runs of the arena.
`build.py` keeps a reply only if

- the run was graded right from the state of the Mac,
- every reply in the run is Qwen's own. No text of another company's model is learned from,
- it still parses under today's orders and panels,
- it is of no family that is kept back. One in five is, chosen by a hash of its name, and so is all reworded phrasing.

All names, mails and events are invented.

What it lacks: most of it is what the model gets right already, and the hard suites (`arena/uses.py`) are hardly in it.
By itself it can teach the model to keep to the format and to drop some rules from the prompt. For better judgement it
needs new, harder requests, tried several times each, of which the right answers are kept.

The families that are kept back were looked at while the prompt was written. For a fair verdict there has to be a set
that nobody looks at. It is not written yet.

## The run

    python training/train.py                        # prints the price, spends nothing
    python training/train.py --go --max-usd 80      # trains, with TINKER_API_KEY set

It has been checked against Tinker's own package with a stand-in tokenizer, never against the service.

## What it costs

Tinker, $4.103 per million tokens trained, $0.50 read, $3.50 written (22 December 2026, by web search).

| Step | How much | About |
|---|---|---|
| 1. Pilot on the data here | 15.2M tokens, 2 epochs | $63 |
| 2. Harder requests, tried and graded | 8,000 arena runs at $0.0085 | $68 |
| 3. Fine-tune on 8,000 examples | 51M tokens, 2 epochs | $208 |
| 4. Reinforcement learning, the arena's grade as the reward | 4,000 runs, 10,000 replies | $150 |
| 5. Comparing it with the model of today | 4,000 arena runs | $34 |

Steps 2 to 4 are estimates. After each step the new model has to beat the old one, or it ends there.

## Where it would run

Time for one whole reply, the same 12 requests to each host of the untuned model, one at a time:

| Host | Median | Slowest |
|---|---|---|
| Cerebras (today) | 0.26 s | 0.77 s |
| Wafer | 0.41 s | 0.97 s |
| Crusoe | 0.50 s | 0.93 s |
| PrimeIntellect | 0.67 s | 1.43 s |
| CoreWeave | 0.72 s | 1.72 s |
| DeepInfra | 0.79 s | 2.23 s |
| Parasail | 0.86 s | 1.87 s |
| Modal | 0.88 s | 1.29 s |

- Tinker serves tuned models by the token. How fast is not known.
- Cerebras takes tuned weights of this model on reserved machines. The price is on request.
- A GPU of one's own is $5.49 (Together) to $8 (Fireworks) an hour, about $4,000 to $5,800 a month if it never sleeps.
