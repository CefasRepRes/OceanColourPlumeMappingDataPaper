#!/bin/sh

#SBATCH --account=riverplumes
#SBATCH --partition=standard
#SBATCH --qos=long
#SBATCH --job-name=cstats
#SBATCH -o cstats%j.out
#SBATCH -e cstats%j.err
#SBATCH --time=47:59:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=100G
#SBATCH --mail-type=END

# Usage:
#   calc_time_stats.sh YEAR MONTH INDIR OUTDIR
#     YEAR to be averaged as yyyy
#     MONTH to b averaged as mm
#     INDIR input directory
#     OUTDIR output directory


yyyy=$1
mm=$2
indir=$3
outdir=$4


export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export OMP_NUM_THREADS=1

module load jaspy 
eval "$(conda shell.bash hook)"
conda activate polymer

# default directory permissions 775
# default file permissions 664
umask 002

# Detect sensor from files present in INDIR (same convention as polymer_fu_regrid.py)
if ls "${indir}"/*_MER_* >/dev/null 2>&1; then
    sensor='meris'
elif ls "${indir}"/*S3* >/dev/null 2>&1; then
    sensor='olci'
else
    echo "Unable to determine sensor from files in ${indir}" >&2
    exit 1
fi

# Sensor-specific input filename pattern
if [ "${sensor}" = 'meris' ]; then
    fpattern="${indir}/*1P_${yyyy}${mm}*.L2.nc"
else
    fpattern="${indir}/*___${yyyy}${mm}*.L2.nc"
fi

#Monthly stats
echo "Calculating Monthly statistics for sensor=${sensor}"
python calc_time_stats.py -f "${fpattern}" -d ForelUle -o ${outdir}/FU${yyyy}${mm}.nc -p MS
