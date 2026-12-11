#!/bin/bash


#SBATCH --account=riverplumes
#SBATCH --partition=standard
#SBATCH --qos=high
#SBATCH -o polfuregrid%j.out
#SBATCH -e polfuregrid%j.err
#SBATCH --time=47:59:00

script="./polymer_fu_regrid.sh"

origin=$1   # can be directory or text file with paths
            #      paths_missing.txt
destination=$2
            # directory where output files should be written to

if [[ -d $origin ]]; then
    for image in ${origin}*.SEN3
    do
        echo "Submitting ${image}"
        sbatch ${script} ${image} ${destination}
        fname=${image##*/}
        remove file extension
        imgstr=${fname%.*}
        if [[ -f ${outimg} ]]; then
           echo "skip image, polymer file exists ${outimg}"
        else
           echo "Submitting ${image}"
           sbatch ${script} ${image} ${destination}
        fi
    done
elif [[ -f $origin ]]; then
    echo "$origin is a file"
    while IFS="" read -r image || [ -n "$image" ]
    do
        printf 'Submitting %s\n' "$image"
        sbatch ${script} ${image} ${destination}
    done < $origin
else
    echo "argument $origin must be a directory or a text file with paths"
    exit 1
fi



