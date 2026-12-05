# Half a Million Second Thoughts: Forecast Revisions in the Good Judgment Project

Aman Kabra, Oklahoma State University · Version 1.1.0 · https://doi.org/10.5281/zenodo.22640766

From 2011 to 2015 the Good Judgment Project took part in a large geopolitical forecasting tournament. Thousands of volunteers estimated the probability of future events, such as elections, conflicts and economic decisions, and revised their estimates as the news changed. In 2016 the project released more than a million of these forecasts as GJP Data, version 1.0 (Harvard Dataverse, https://doi.org/10.7910/DVN/BPCDH5), and forecasts from the tournament have informed research on forecast aggregation, belief updating, expertise and team performance.

The archive, however, does not provide much of the information that such research needs. It does not even identify forecasts reliably: in the fourth year, 77,869 forecast identifiers refer to more than one forecaster or question. The tags that describe what forecasters did follow their definitions only in the third year, and the archive gives the day but not the time at which questions closed. Each study has therefore had to reconstruct the forecasts on its own, usually for a subset of years or of binary questions, and each has made its own choices about which forecasts count and when. Results that rest on these choices are hard to compare and hard to reproduce.

This dataset covers all survey forecasts in the archive. It identifies 1,284,296 unique forecasts on 614 of the 617 listed questions, gives the probabilities of all answer options, traces each forecast to the rows of the original files, and places every forecast in the forecaster's full history of first forecasts, revisions (519,996 in all), confirmations, withdrawals and returns. On this foundation, it provides accuracy scores under several rules for when forecasting ended, including daily scores on the tournament's own scale; each forecaster's past accuracy at the time of every forecast, based only on questions whose outcomes were already known; links that connect forecasters across years; the forecasts that the members of each team held each time one of them made a forecast; and the forecasts that all forecasters, and groups of forecasters, held on every question and day. Researchers can therefore study how individuals and teams revise their judgments, how accuracy develops with experience, and how teams combine their members' views, without first reconstructing this information themselves. Every rule is stated, and the code that produces the tables from the original files is included. The original files remain available at Harvard Dataverse and are not copied here.

## What the files contain

All tables are Parquet files. A file whose name ends in _y1, _y2, _y3 or _y4 covers one year of the tournament.

The first group describes the questions and the forecasts. `questions.parquet` has one row for each question, with its wording, answer options, outcome and dates. `conditions.parquet` has one row for each year and experimental condition, with the description given in the original archive and the number of forecasters and forecasts in each. The `events` files have one row for each forecast, with its probabilities, the action that it represents (for example, a first forecast, a revision, a confirmation, a withdrawal or a return), and the forecast that the forecaster held afterwards. Repeated entries of a forecast are marked in `duplicate_of`, so that users can exclude them. Questions that are still open at the end of a tournament year continue in the next year's file, where histories begin again; `continued_histories.parquet` identifies the forecasters who forecast such a question in both files. The `forecast_spans` files give, for each forecast, the period during which it stood, the time since the forecaster's previous forecast, the forecast that followed it, and its accuracy.

The second group measures accuracy. The `person_question_scores` files give, for each forecaster and question, the accuracy of the first forecast, of the last forecast before the question closed, of all forecasts on average, and of the forecasts held on each day, with and without the tournament's rule for ordered questions. The `conditional_question_scores` files, which start in year 2, give the same scores for the 79 resolved questions that counted only if a stated condition came true. The `prior_performance` and `performance_availability` files give each forecaster's accuracy on earlier questions, counting only outcomes that were already known at the time of each forecast. The `identifier_mapping` and `person_year_identity` files link forecasters across years where the original data allow it and give the row of the archive's participant file that holds each forecaster's survey and test answers, and the two `linked` files give the same measures of past accuracy across years.

The third group describes teams and crowds. The `team_states` files show, for each team and question, the current forecast of every member each time a member made a forecast, along with the team mean. The `anchor_features`, `peer_windows`, `panel_windows` and `dynamic_quality` files follow the forecasts of a team for one day, three days and one week after a member makes a forecast. The `crowd_days` files give, for each question, day and group of forecasters, the number of forecasts that stood at the end of the day, their mean, median, quartiles and diversity, and the accuracy of the mean.

Four further files support the tables. `data_dictionary.csv` explains every column in plain language, and `data_dictionary.schema.json` gives the same information in a form that software can read. `code.zip` holds the code that builds every table from the original archive, and `validation.zip` holds the results of the checks run on the tables. `SHA256SUMS.txt` lets you confirm that each file arrived intact.

## How the tables were built

Five choices affect the results enough to be stated here. All times are those of the original files, because the archive does not state its time zone. A forecast counts toward a question if it was made no earlier than one day before the question's listed start and before the main cutoff, which is the moment at which the question was suspended or the beginning of its closing day, whichever came first. The day before the start is included because forecasting on many first-year questions began before the listed start. Because the archive does not show exactly when forecasting ended, final scores are also given under two later cutoffs: the moment at which the question was suspended, but no later than the end of the closing day, and 24 hours after the main cutoff. A forecast stands until the forecaster replaces or withdraws it, until the question's cutoff, or until the end of its yearly file. Finally, an outcome is treated as known one day after the question closed, because the archive does not say when outcomes became public.

Accuracy is measured with the Brier score, the squared distance between a forecast and the outcome. Most score columns use half of the tournament's score, which runs from 0 for a perfect forecast to 1 for the worst possible one. The daily scores use the tournament's own scale, from 0 to 2, and one of them, `daily_brier_ordered`, also applies the tournament's rule for ordered questions, which gives partial credit for options next to the one that occurred. None of these scores reproduces the official rankings of the tournament, in which forecasters also received scores for questions that they did not answer.

In the fourth year, some forecasters received new identifiers. The archive's participant file lists 817 forecasters under the same identifier in both periods, and 40 more kept their earlier identifiers; 745 of these 857 forecasters made forecasts in earlier years. The other 6,385 forecasters of the fourth year remain unlinked, and some of them may have taken part in earlier years.

The tables agree, forecast for forecast, with the data that two other research teams derived from the archive with their own code: the binary forecasts released by Ferreiro, Deroy and Bahrami (2023) and the second-year forecasts released by Hauenstein and colleagues (2025). A second program, written only from a plain description of the rules, reproduced the forecasts, scores and team tables and agreed on every value that it compared. The tables also reproduce published findings on the accuracy of experimental groups and crowds, on belief updating and on team sizes; `validation.zip` holds these comparisons.

## Using the data

Three cautions apply to almost any analysis. Forecasts are not independent of one another: the same forecasters answer many questions, and the members of a team forecast the same questions. The archive does not show who saw which forecast or comment, so the tables show what forecasters predicted but not why they changed their minds. Finally, when forecasters make no new forecast, their earlier forecast is assumed to stand, as in the tournament's scoring, even though they may not have reconsidered it.

In Python, the tables can be loaded with pandas. The probabilities of each forecast are stored as a list, which can be expanded into one row for each answer option:

```python
import pandas as pd
events = pd.read_parquet("events_y1.parquet")
forecasts = events[events.duplicate_of.isna()]  # exclude repeated entries
by_option = forecasts.explode(["option_labels", "probabilities"])
```

In R, the arrow package reads the same files and tidyr expands the lists:

```r
library(arrow); library(dplyr); library(tidyr)
events <- read_parquet("events_y1.parquet")
forecasts <- filter(events, is.na(duplicate_of))
by_option <- unnest(forecasts, c(option_labels, probabilities))
```

## Reproducing the tables

Anyone can reproduce the tables from the original archive. Unzip `code.zip` and, from its `code` folder, run the three commands below with Python 3.13. The first installs the exact package versions used here, the second downloads the six original files that the code needs and confirms that they are unchanged, and the third reproduces every table, check and figure, which takes about twenty minutes on a recent desktop computer.

```bash
python -m pip install -r requirements-lock.txt
python -m gjp source --raw raw
python -m gjp all --raw raw --out ../rebuild
```

## Changes in version 1.1.0

This version adds the `crowd_days`, `forecast_spans` and `conditional_question_scores` files, the table `continued_histories`, the columns `daily_brier_ordered`, `standardized_daily_score` and `participant_record`, and the complete rules (`PROCESSING_RULES.md` in `code.zip`). It corrects one rule: version 1.0.0 held a forecast past the end of its yearly file on questions that continue in the next file. This changes the scores that average over time (`daily_brier` and `archive_duration_weighted_half_brier` with their day and second counts) and 0.2% of the team windows. It also names the platform conditions in `conditions.parquet` and corrects the number of questions with forecasts in this text. All other tables are identical to those of version 1.0.0.

## Citation and license

The tables, the dictionary and this text are dedicated to the public domain under CC0 1.0, and the code is released under the MIT license. Please cite this dataset (https://doi.org/10.5281/zenodo.22640766) and the original archive: Good Judgment Project (2016), GJP Data, version 1.0, Harvard Dataverse, https://doi.org/10.7910/DVN/BPCDH5. The original data belong to the Good Judgment Project, and this is not an official release of the project.
