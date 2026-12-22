"""The direct lane: what the user wants done with their own things, without looking at the screen.

Most requests are about mail, days, tasks, notes, files, messages and music, or
need no app at all. For those a screenshot only distracts, and AppScript written
by a model goes wrong. Here the brain reads what the request is about first
(known.py), the planner answers in short typed orders over numbered things
(prompt.py), and fixed code turns each order into statements the apps take, and
knows how to undo it (orders.py). lane.py runs the rounds. What does need the
screen goes on to the planner that sees it (brain/loop.py).
"""

