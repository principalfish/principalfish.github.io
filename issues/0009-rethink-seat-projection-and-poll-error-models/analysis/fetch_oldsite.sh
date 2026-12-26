#!/usr/bin/env bash
# Rebuild oldsite/: the site's own poll files, model code and final predictions for
# 2015, 2017, 2019 and 2024, read from this repository's history. Run from the folder
# that holds the analysis scripts, inside a checkout of the repository.
set -euo pipefail
mkdir -p oldsite
get() { git show "$1" > "oldsite/$2"; }
get 15d893d7:election2015/data/polls.csv polls_2015.csv
get 15d893d7:election2015/live/predictions.json prediction_2015.json
get 15d893d7:election2015/data/projection.json projection_2015.json
for pair in 3ab0385f:2017 60745bfe:2019 26c5975b:2024; do
  commit=${pair%%:*}
  year=${pair##*:}
  model=electionmaps/houseofcommons/predictionModel
  get "$commit:$model/polls.csv" "polls_$year.csv"
  get "$commit:$model/polling_regions.py" "polling_regions_$year.py.txt"
  get "$commit:$model/polling_essentials.py" "polling_essentials_$year.py.txt"
  get "$commit:$model/analysis.py" "analysis_$year.py.txt"
  get "$commit:electionmaps/houseofcommons/prediction.json" "prediction_$year.json"
done
