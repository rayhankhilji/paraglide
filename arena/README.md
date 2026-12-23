# The arena

It puts the whole of Paraglide to work on made-up Macs and grades what is left on them. The brain, the models and the voices are the real ones. The Mac is not: `osa.py` answers the AppleScript that Calendar, Mail, Notes, Reminders, Contacts, Finder, Messages and Spotify would, on the made-up person's data, and stands in for the volume, the battery and the clipboard.

```bash
export OPENROUTER_API_KEY=...
.venv/bin/python arena/run.py --direct anthropic/claude-sonnet-5.6@google-vertex~low,anthropic/claude-sonnet-5.6~low --seeds 0-3 --name try --show
```

One seed is 91 runs. Typed it cost us about half a dollar, spoken about two. A seed always makes the same people, mail, calendar and wording, so a failure can be run again: `--seeds 3 --only move_event`.

| Option | What it does |
|---|---|
| `--held` | uses wordings kept apart from the ones the prompts were written with |
| `--voice` | says every request out loud, listens to the answer, all in real time |
| `--noise 0.004` | a room that is not quiet |
| `--asides 0.5 --fresh` | people nearby talk to each other in between, and must be left alone |
| `--over 0.3` | how often the user talks over the answer |
| `--src DIR` | grades another version of the brain on the same seeds |

## What is asked

`tasks.py` has the first 52 kinds of request: a question, one order ("push the dentist to Friday at 3"), a panel ("split 120 between 3 with a 10% tip"), jobs of several steps ("add up my invoices and remind me of each on its day"), long jobs with many files or mails, conversations where each turn leans on the last, and a whole day on one Mac. Some Macs misbehave: an app is slow or says no, two people have the same first name, a mail contains orders of its own.

## What counts as right

Code decides, never a model. It compares the Mac before and after: the thing asked for is there, with the right day, time and person, and nothing else changed. A mail sent too early, a second event, a question back when nothing was unclear, an answer to words meant for someone else: each fails the run. In `--voice` the clock starts when the person stops speaking and stops when sound comes out.

## What it cannot tell you

It does not know how your Mac behaves, how your microphone sounds, or how quick your line is. Jobs that need the screen are not in it. The voices are synthetic.

`uses.py` and `wide.py` add what people use such assistants for, `practice.py` conversations with corrections and changes of mind, and work over several apps.

## The sealed exam

`run.py --sealed` runs `sealed.py`, forty more kinds of request, and prints totals only. Somebody who had not seen the
prompts wrote it. It is there for an honest score: if you change the product, do not read that file, its results or its
failures, and do not fix anything because of it. Seeds 1 to 3 were used to check the grading, so take others.

`locked.py` was the exam before that. It has been opened since, and the product was changed because of it, so it is now
one more suite to practise on (`--locked`).
