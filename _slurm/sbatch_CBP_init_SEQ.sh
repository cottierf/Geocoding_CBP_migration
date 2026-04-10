#!/bin/sh
#
# geocoding CBP script: initialization
##
#SBATCH --account=free                    # The account name for the job.
#SBATCH --job-name=CBP_ini                # The job name.
#SBATCH -c 1                              # The number of cpu cores to use.
#SBATCH --time=12:00:00                   # The time the job will take to run (here, 12 hours)
#SBATCH --mem-per-cpu=8gb                 # The memory the job will use per cpu core.
#SBATCH --mail-user=fsc2122@columbia.edu  # mail
#SBATCH --mail-type=ALL
#SBATCH --parsable                        # crucial for dependency


# variables definition
#  "$init" predefined in the parent shell script
#  "$base" predefined in the parent shell script
#  "$file" predefined in the parent shell script
#  "$scratch" predefined in the parent shell script
start_time=$(date +%s)

# initialization
echo -e "\nStarting initialization script"
date

# set path
source /moto/opt/anaconda3-2022.05/etc/profile.d/conda.sh
conda activate /moto/free/users/fsc2122/cbp_geocode
cd Geocoding_CBP_migration
mkdir -p savedGeoLocations
mkdir -p diagnostics

# run script
python _python/geo_init.py $init $base $file $scratch

# finalization
echo -e "\nscript completed"
date
elapsed_time=$(( $(date +%s) - $start_time ))
TZ=UTC0 printf '\nElapsed time: %(%H:%M:%S)T\n' "$elapsed_time"

# End of script