# Replication data and code: Measuring Internet Controls in Central Asia, 2020–2026

This deposit accompanies the article "Measuring Internet Controls in Central Asia: Network Interference, Legal Frameworks and Digital Sovereignty in Five Post-Soviet States, 2020–2026" (Farxod Shaymanov, Termez State University).

It covers Kazakhstan (KZ), Kyrgyzstan (KG), Tajikistan (TJ), Turkmenistan (TM) and Uzbekistan (UZ), January 2020 – October 2026. All measurement data come from the public OONI aggregation API (https://api.ooni.io). Collection was passive: no probes were run and no personal data were collected.

## Files

| Archive | Contents |
|---|---|
| `code_and_results.zip` | Python scripts (`04_Scripts/`); analysis outputs, tables and figures (`05_Tahlil/`); legal-texts manifest (`legal/MANIFEST.md`); `requirements.txt`; literature search strings (`literature_search_strings.md`) |
| `processed_data_part1.zip` | `ooni_domain_month.csv`, `ooni_asn_month.csv`, `ooni_domain_asn_blocked.csv`, collection state files with SHA-256 hashes of every raw response |
| `processed_data_part2.zip` | `ooni_ref_domain_month.csv` (reference countries DE, NL, US, CA) |
| `processed_data_part3.zip` | `ooni_ref_services_NL.json`, `ooni_ref_services_US.json`: service tests in the Netherlands and the United States (robustness of the artefact rule, Table S4.2) |
| `classification_output.zip` | `blocking_domain_month.csv`: tier of every country–domain–month observation |
| `network_level_analysis.zip` | Network-level measures and event windows (added in v5): scripts in `04_Scripts/network_level/` (`provider_variation.py`, `azattyk_window.py`, `event_networks.py`, with `README_network_level.md`) and their outputs in `05_Tahlil/network_level/` |
| `raw_ooni_*.zip` | Raw OONI API responses, one archive per country or group. Their hashes match `ooni_state.json` and `domain_asn_state.json` |
| `raw_ooni_rawchecks_*.zip` (tm2022; control_check, three parts; noise_evidence) | Individual raw measurements and measurement-list responses read for the checks in Tables S2.1, S2.7, S2.8 and S2.9 (`tm2022/`, `control_check/`, `noise_check/`, `evidence_ids/`); hashes in the corresponding CSV files |

## Pipeline

Quick replication from the deposit files (no network needed): unzip the archives into one folder, install `requirements.txt`, then run `python 04_Scripts/reproduce.py`. It first runs `verify_hashes.py`, which checks every raw file against the recorded SHA-256 hash, and then regenerates all tables and figures.

The full pipeline, with Python 3.11 or later, pandas, numpy and matplotlib:

1. **`collect_ooni.py`**: monthly aggregates by country × domain and country × network. The script resumes interrupted runs.
2. **`collect_testlists.py`**: Citizen Lab test lists. The article uses commit `607fcb7523c3ed7bac9b24594f2b3291db6d005a`. The derived category file is not redistributed here because of the test-list licence; set the commit in the script to reproduce it.
3. **`classify_blocks.py`**: tiers (confirmed, probable, unverifiable, noise, sparse); observations with fewer than k valid measurements are sparse in every tier. Main parameters: θ = 0.5, k = 10, M = 2, r = 0.10. `--grid` runs the 81-configuration sensitivity analysis; `--spec-compare` compares the main rule with block pages exempt from k (Table S1.3); `sensitivity_monthly.py` repeats the grid for monthly shares; `robustness.py` gives bootstrap intervals and further checks (Table S1.4).
4. **Validation**:
   - `05_Tahlil/ikkinchi_kodlovchi/`: independent second coder (blank sheet `coder2_sheet.csv`, completed sheet `coder2_sheet-javob.csv`, instructions in Uzbek, `compute_agreement.py`, results in `agreement_coder2.md`);
   - `review_measurements.py`: evidence sample;
   - `cp_compare.py`: Censored Planet comparison;
   - `collect_domain_asn.py` and `network_rule.py`: domain × network rule;
   - `network_uniformity.py`, `results_services.py`: network and service indicators; `services_robust.py`: robustness of service results (Table S4.2);
   - `tm2022_raw.py`, `control_check.py` (`--early` for months before February 2022): failed control measurements (Tables S2.7, S2.8);
   - `noise_check.py`: screen of observations the rule did not accept (Table S2.9); `evidence_ids.py`: measurement identifiers for the evidence sample.
   These scripts read individual measurements from the OONI API; their outputs and the raw responses are in the deposit.
5. **Tables and figures**: `results_tables.py`.
6. **Network-level measures and event windows** (v5): `04_Scripts/network_level/`; see `README_network_level.md` in that folder.

Some comments in the scripts are written in Uzbek.

## Legal texts
`legal/MANIFEST.md` lists the source URL, retrieval date and SHA-256 hash of every legal text consulted. These include official databases (lex.uz, cbd.minjust.gov.kg), the websites of Tajikistan's parliament (mmk.tj, parlament.tj), a mirror of Kazakhstan's consolidated texts, and WIPO Lex. The texts themselves are not redistributed.

## Licence and attribution
- **OONI data and files derived from them**: the raw OONI API responses (`raw_ooni_*.zip`), `processed_data_part1.zip`, `processed_data_part2.zip`, `classification_output.zip`, and the tables and figures in `05_Tahlil/`. OONI data are © Open Observatory of Network Interference (OONI) and licensed under CC BY-NC-SA 4.0 (https://github.com/ooni/license/blob/master/data/LICENSE.md). The processed and derived files are adaptations of OONI data and are shared under the same licence, CC BY-NC-SA 4.0.
- **Code and documentation written by the author**: the scripts in `04_Scripts/`, this README, `legal/MANIFEST.md` and the second-coder protocol. Licensed under CC BY 4.0.
- **Censored Planet**: results were queried through its public interface and remain subject to its terms of use.
- **Citizen Lab test lists**: not redistributed (see step 2 of the pipeline).

Earlier versions (v1–v3) stated that OONI data are released under CC BY 4.0. That statement was incorrect and is corrected here.

## Version history
- **v5 (2026-12-03).** Added `network_level_analysis.zip`: scripts and outputs for the share of blocked domain–months blocked on one network only (with a domain-level cluster bootstrap interval and counts of websites, months and networks), breakdowns by content group and year, and network-level event windows (Radio Azattyk and TikTok in Kyrgyzstan; platforms in Uzbekistan). They apply the rule of `network_rule.py` unchanged and read only files already in the deposit (the content-group breakdown also needs the Citizen Lab category file; see step 2). Author list changed to F. Shaymanov only. Existing data, classification and results are unchanged.
- **v4 (2026-11-10).** Revision after an independent pre-submission review. Licence statement corrected (OONI data: CC BY-NC-SA 4.0). Classification rule corrected so that observations with fewer than k valid measurements are sparse in every tier, including confirmed; Uzbekistan's median monthly share changes from 3.3% to 2.4% (Table S1.3). Turkmen web measurements of October 2021 – July 2022 excluded because OONI's control measurement failed (Table S2.7); control failures checked in the other countries (Table S2.8). New: bootstrap intervals and robustness checks (S1.4), screen of rejected observations (S2.9), service robustness with NL and US reference data (S4.2), measurement identifiers for the evidence sample, `verify_hashes.py`, `reproduce.py`, `requirements.txt`, literature search strings. New archives: `processed_data_part3.zip`, `raw_ooni_rawchecks_*.zip`; `code_and_results.zip` and `classification_output.zip` replaced. The other raw archives are unchanged.
- **v3 (2026-11-09).** Completed second-coder sheet and agreement results added (coders agree on 27/27 cases; each agrees with the rule on 23/27, κ = 0.68). Data, classification and results are unchanged.
- **v2 (2026-11-09).** Legal-texts manifest extended: full texts of Tajikistan's Law No. 1808 "On Countering Terrorism" (2021) and Law No. 56 "On Electric Communications" (as amended to 2017), from the parliament's websites; author-downloaded copies of Kazakh, Uzbek and Kyrgyz texts, checked against the texts already listed. Added the second-coder protocol. Manuscript build script updated. Data, classification and results are unchanged.
- **v1 (2026-11-09).** Initial deposit.
