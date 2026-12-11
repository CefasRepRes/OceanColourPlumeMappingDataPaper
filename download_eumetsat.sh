#!/bin/bash

#SBATCH --account=riverplumes
#SBATCH --partition=standard
#SBATCH --qos=standard
#SBATCH --job-name=eumetsat
#SBATCH -o eumetsat%j.out
#SBATCH -e eumetsat%j.err
#SBATCH --time=23:59:00

# Usage:
#   download_eumetsat.sh STARTDATE ENDDATE POLYGON OUTDIR
#
# Example usage:
#   sbatch download_eumetsat.sh 20230101 20230102 yourAreaOfInterest.geojson outputDirectoryPath

EXIT_SUCESS=0
EXIT_FAILURE=1
let NRETRIES=10

module load jaspy/3.12/v20250704
eval "$(conda shell.bash hook)"
conda activate polymer


start=$1    # start date in yyyymmdd format
end=$2      # end date (ot included in range)
geojson=$3  # geojson
outdir=$4   # output directory (optional)


cd $chain
let retcode=${EXIT_FAILURE}
let retries=0
while [ "${retcode}" -eq ${EXIT_FAILURE} ] && [ "${retries}" -le ${NRETRIES} ]; do
    # for specific satellite use -s Sentinel-3A
    python download_eumetsat.py -d ${start} ${end} -p ${geojson} -o ${outdir}
    # python random_ret.py  # random number generator used to test script
    let retcode=$?
    let retries++
done

if [ "${retcode}" -eq ${EXIT_FAILURE} ]; then
    echo "Could not download all images after ${retries} attempts"
else
    echo "Sucessful download after ${retries} attempts"
fi

