#!/bin/sh
#
# geocoding CBP script: processing
##
#SBATCH --account=free                    # The account name for the job.
#SBATCH --job-name=CBP_geo                # The job name.
#SBATCH -c 1                              # The number of cpu cores to use.
#SBATCH --time=12:00:00                   # The time the job will take to run (here, 12 hours)
#SBATCH --mem-per-cpu=8gb                 # The memory the job will use per cpu core.
#SBATCH --mail-user=fsc2122@columbia.edu  # mail
#SBATCH --mail-type=ALL
#SBATCH --parsable                        # crucial for dependency


# variables definition
#  "$scratch" predefined in the parent shell script
#  "$iter" predefined in the parent shell script 
#  "$maxIter" predefined in the parent shell script
#  "$base" predefined in the parent shell script
#  "$total" predefined in the parent shell script
rowStart=$(( $iter*$base ))
rowEnd=$(( $rowStart+$base ))
start_time=$(date +%s)

# initialization
echo -e "\nStarting CBP geocoding script: iteration $iter (rows $rowStart to $rowEnd)"
date

# set path
source /moto/opt/anaconda3-2022.05/etc/profile.d/conda.sh
conda activate /moto/free/users/fsc2122/cbp_geocode
cd Geocoding_CBP_migration

# run script
python _python/geo_processing.py $iter $maxIter $base $total $scratch

# finalization
echo -e "\nscript completed"
date
elapsed_time=$(( $(date +%s) - $start_time ))
TZ=UTC0 printf '\nElapsed time: %(%H:%M:%S)T\n' "$elapsed_time"

# End of script