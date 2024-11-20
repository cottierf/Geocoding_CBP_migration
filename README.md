# Geocoding_CBP_migration

DoD Minerva Project on Comparing Drivers of Migration In Central and West Africa. Geocoding place of origin of migrants

## Contributors

- Fabien Cottier, Climate School, Columbia (lead)
- Eva Das, Barnard (assistant)

## Objectives

- Develop algorithm to geocode place of origin of migrants using openStreetMap Nominatim API (initially) and googlemap (later)
- Link place of origin to admin2 (municipality) dataset
- If geocoding not successful link to admin 1, if possible

## Methodology

- Use openStreetMap Nominatim API to geocode place of origin of migrants with structured query
- Basic structured query: {"county":"county_name","state":"state_name","country":"country_name"}
- if geocoding not successful, try the following:
    - Replace county with city
    - check for phonetic confusion in spelling: Z <-> S, C <-> S, J <-> G, Y <-> LL, V <-> B
    - If still not successful, try street address (only consider unique return or if all in the same county)
- If not, geocode admin1 (state) level

## issues to deal with ()

- city / municipality: fail because de (instead of del) e.g.: 
{"city":"SAN JUAN DE RIO","state":"QUERETARO","country":"MEXICO"}; 
duplicate name of the state (without parenthesis): {"city":"TELA ATLANTIDA","state":"ATLANTIDA","country":"HONDURAS"}; double "ss" (instead of s) {"city":"PROGRESSO","state":"YORO","country":"HONDURAS"}

## Data cleaning

- remove parenthesis containing country name in state_birth (solved)
- state name contain the prefix "EL "; except if El Paraiso (Honduras) and El Progreso (Guatemala) (solved)
- dealt with space and empty string for city / state birth replaced them with missing (solved)

## Processing

The code is called with the file *slurm_SeqJob_CBP_geo.sh*, which launch a series of sequential SLURM JOB to geocode the script. Given existing Openstreetmap API limitation (1 request / second) and 12 hours wall time on Columbia HPC Terromoto, the apprehensions data is chunked in segments of 50,000 observation.

The program starts by calling the script *sbatch_SeqJob_CBP_init.sh*, which chunks the data, it then iteratively called a series of 102 *sbatch_SeqJob_CBP_geo_SEQ.sh*, which geocode the data. The output is then concatenated in a single file with the final script *sbatch_SeqJob_CBP_final_SEQ.sh*. Each of these three files call in turn a series of python scripts.

During processing, the script will create a series of files in the folder stored in the scratch/_tmp directory. This folder contains the chunk data, the chunk geocoded and the slurm output file for each job (the latter can be used for debugging).

In addition, the following files are created in the scratch directory: *log.txt* (provide feedback on each geocoded records), *geocodingResults*.txt (summary information) and *geo_CBP_apprehensions.csv* (final geocoded dataset). Finally, the file *progress_geocoding.txt* makes it possible to keep track of the overall geocoding progress while the program is running. The file is updated every 0.1% percent.

## file tree

The repository is organized as follows:

Geocoding_CBP_migration/ \
├── data/ \
├── _slurm/
│   └── sbatch_SeqJob_CBP_init.sh \
│   └── sbatch_SeqJob_CBP_geo_SEQ.sh \
│   └── sbatch_SeqJob_CBP_final_SEQ.sh \
├── _python/ \
│   └── geo_final.py \
│   └── geo_init.py \
│   └── geo_processing.py \


## Monitoring slurm job

The following command allows to monitor the progress of the slurm job:

- Current and pending jobs:

```bash
squeue -u $USER --sort=i --format="%.8u %.10i %.15j %.5P %.2t %.10r %.8M %.8l %.5D %.4C %.8m %.20E"
```

- Terminated jobs: (replace jobid_init and jobid_final by the first and last jobid)

```bash
sacct -j $(printf "%s," {JOBID_INIT..JOBID_FINAL} | sed 's/,$//') | grep -v '\.ba\+'
```

Miscellaneous commands:

- Access scratch directory

```bash
cd /moto/free/users/fsc2122/CBP_apprehensions
```

- clean scratch folder:

```bash
rm -rf _tmp pro* log* geo*
````

## Data sources

- CBP apprehensions at US Southwestern border (initially using 200 observations sample; later expanded to 2000 observation test sample dataset).
