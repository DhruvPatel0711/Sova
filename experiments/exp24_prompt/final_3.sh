# The whole-way run for six, offline, 2027-01-01. Rule set before it: six wins only if it has at least as many right as today's prompt
# in each of the three groups (new + new2, sort, open), more in at least one, no more wrong changes to files,
# and no worse at asking ("delete those", "rename it", "rename that", "move it").
set -e
(cd experiments/exp24_prompt && sha256sum -c fresh_3.sha256)
for set in new new2 sort open; do for v in now six; do
  echo "== $v $set"; .venv/Scripts/python -m experiments.exp24_prompt.whole $v $set experiments/exp24_prompt/${v}_whole_$set.json
done; done
