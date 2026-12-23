# Training the planner

On Fast, Paraglide asks one small open model, Qwen3.8 27B, what to do. This folder prepares a fine-tune of it.
Nothing has been trained yet. Balanced asks a larger model instead, which got 358 of the 400 below right in 1.8 s
where the small one got 316 in 1.0 s. A trained small model is worth having only if it closes that gap.

## The data

`data/train.jsonl.gz` has 2,400 examples from 69 kinds of request, `data/dev.jsonl.gz` another 102. Each is one reply:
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

The families that are kept back were looked at while the prompt was written. The verdict comes from `arena/sealed.py`:
40 kinds of request that were written apart from the product. Whoever works on the product or trains the model reads
neither that file nor its results, only the totals that `arena/run.py --sealed` prints. Seeds 1 to 3 were used to test
its graders.

The small model's score to beat is from the exam before that one, `arena/locked.py`, seeds 100 to 104, on 23 December
2026. That exam has been opened since, so it no longer gives a verdict:

| | Asked plainly | Reworded |
|---|---|---|
| Single requests | 44 of 50 | 45 of 50 |
| Work over several apps | 42 of 50 | 37 of 50 |
| Conversations with changes of mind | 34 of 50 | 31 of 50 |
| Panels | 41 of 50 | 42 of 50 |
| All | 161 of 200, 80.5% | 155 of 200, 77.5% |

## The run

    python training/train.py                        # prints the price, spends nothing
    python training/train.py --go --max-usd 80      # trains, with TINKER_API_KEY set

It has been checked with Tinker's own package and the model's own tokenizer, never against the service.

## What it costs

Tinker, $4.103 per million tokens trained, $0.50 read, $3.50 written (22 December 2026, by web search).

| Step | How much | About |
|---|---|---|
| 1. Pilot on the data here | 16.0M tokens, 2 epochs, counted | $66 |
| 2. Harder requests, tried and graded | 8,000 arena runs at $0.0085 | $68 |
| 3. Fine-tune on 8,000 examples | 53M tokens, 2 epochs | $218 |
| 4. Reinforcement learning, the arena's grade as the reward | 4,000 runs, 10,000 replies | $156 |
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
