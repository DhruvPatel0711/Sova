# The deciding run for six, 2027-01-01. Rule set before it: six replaces today's prompt only if it is at least as good on the 264 used requests and on fresh_2, better on one of them, and no worse at asking on either.
set -e
s() { .venv/Scripts/python -m experiments.exp24_prompt.score $1 $2 experiments/exp24_prompt/$1_$2.json; }
s now tune; s six tune; s six rest; s now fresh_2; s six fresh_2
