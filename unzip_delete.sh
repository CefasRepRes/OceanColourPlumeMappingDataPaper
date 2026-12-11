#!/bin/bash

#SBATCH --account=riverplumes
#SBATCH --partition=standard
#SBATCH --qos=standard
#SBATCH --job-name=unzip
#SBATCH -o unzip_delete%j.out
#SBATCH -e unzip_delete%j.err
#SBATCH --time=23:59:00
##SBATCH --nodes=1
##SBATCH --ntasks=1
##SBATCH --cpus-per-task=1

# Usage:
#   unzip_delete.sh INDIR OUTDIR


module load jaspy/3.12/v20250704
eval "$(conda shell.bash hook)"
conda activate polymer

indir=$1    # input directory
outdir=$2   # output directory

# for specific satellite use -s Sentinel-3A
python unzip_delete.py --outdir ${outdir} ${indir}
