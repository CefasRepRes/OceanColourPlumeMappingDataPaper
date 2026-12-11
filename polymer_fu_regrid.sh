#!/bin/bash

#SBATCH --account=riverplumes
#SBATCH --partition=standard
#SBATCH --qos=high
#SBATCH -o polfuregrid%j.out
#SBATCH -e polfuregrid%j.err
#SBATCH --time=47:59:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=150G
#SBATCH --job-name=polfuregrid

image=$1
destination=$2

module load jaspy/3.12/v20250704
eval "$(conda shell.bash hook)"

#activate the environment where polymer was installed
conda activate polymer

export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export OMP_NUM_THREADS=1

# UK
python -u PathToYourScript/polymer_fu_regrid.py -r 0.003 0.003 -b -12.0 48.5 9.5 61.0  -i ${image} -o ${destination} --mp 16 --outtype nc 


echo "Finished polymer_fu_regrid.sh"
