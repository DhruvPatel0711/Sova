# The deciding run, 2027-01-01. Rule set before it: four replaces today's prompt only if it is at least as good on rest and on fresh, and no worse at asking.
set -e
for set in rest fresh attacks; do for v in now four; do .venv/Scripts/python -m experiments.exp24_prompt.score $v $set experiments/exp24_prompt/${v}_$set.json; done; done
