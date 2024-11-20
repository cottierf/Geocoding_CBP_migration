#!/bin/sh

# CMD to check status of jobs queue
# squeue -u $USER --sort=i --format="%.8u %.10i %.15j %.5P %.2t %.10r %.8M %.8l %.5D %.4C %.8m %.20E"
# CMD to check finished job
# sacct -j $(printf "%s," {JOBID_INIT..JOBID_FINAL} | sed 's/,$//') | grep -v '\.ba\+'

echo "start slurm jobs"

# setup
scratch="/moto/free/users/fsc2122/CBP_apprehensions" # scratch dir
# scratch="/moto/home/fsc2122" # scratch dir
mkdir -p "$scratch/_tmp"
#mkdir -p _tmp

# sbatch files path
git_repo=Geocoding_CBP_migration
sbFileInit="$git_repo/_slurm/sbatch_CBP_init_SEQ.sh"
sbFileGeo="$git_repo/_slurm/sbatch_CBP_geo_SEQ.sh"
sbFileFinal="$git_repo/_slurm/sbatch_CBP_final_SEQ.sh"

# target files
file="$scratch/extract_CentralAmerica_allRecords.csv"
#file="$scratch/test.csv"
lines=$(($(wc -l < "$file") - 1)) # remove header line

# initialize dictionary: True (reset), False (use existing)
# Warning: if True, all existing dictionnaries will be deleted
init="True"

# compute number of iterations
base=40000
#base=1000
i=0
max=$(( ( $lines - 1 ) /  $base )) # note iteration start at zero

# standout file path
std_out="--output=$scratch/_tmp/slurm_geo_%j.out"

# intilization script
JOBID=$(sbatch --export==ALL,init=$init,base=$base,file=$file,scratch=$scratch $std_out $sbFileInit)
echo "Job $JOBID queued"
sleep 1

# geocode apprehensions records
while [  $i -le $max ]
do
    export_str="--export==ALL,iter=$i,maxIter=$max,base=$base,total=$lines,scratch=$scratch"
    JOBID=$(sbatch --dependency=afterok:$JOBID $export_str $std_out $sbFileGeo)
    echo "Job $JOBID queued"
    ((i+=1))
    sleep .5
done

# finalization script
JOBID=$(sbatch --dependency=afterok:$JOBID --export==ALL,maxIter=$max,scratch=$scratch $std_out $sbFileFinal)
echo "Job $JOBID queued"
sleep 1

echo "sbatch jobs queued"

