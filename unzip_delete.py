#! /usr/bin/env python3
'''
unzip_files - unzips and then deletes zip files 
'''

import zipfile
import sys
import datetime
import argparse
import os, glob
from pathlib import Path

def main():

    parser = argparse.ArgumentParser()
    parser.add_argument('files', help = 'directory or file with file paths (one per line)')
    parser.add_argument('--outdir', help = 'output directory')
    args = parser.parse_args()
    files  = args.files
    outdir = args.outdir

    paths = []
    if os.path.isdir(files):
        zippaths = Path(files).glob('*.zip')
    else:
        with open(infname, 'r') as infile:
            zippaths = infile.read()
            zippaths = zippaths.split('\n')
 
    for zippath in zippaths:
        if zippath:
            parent, fname = (zippath.parent, zippath.name)
            betterfname = fname.replace('NR','NT')
            betterzip = Path(parent).joinpath(betterfname)
            betterdir = Path(parent).joinpath(betterfname.replace('.zip',''))
            # Check if there is a better file or already decompressed dir
            if (('NR' in zippath.name) and 
                (betterzip.is_file() or betterdir.is_dir())):
                print('  Skipping ', zippath, ' as there is a better NT version.')
            else:
                print('  Extracting ',zippath)
                try:
                    with zipfile.ZipFile( zippath, 'r') as zip_ref:
                        if outdir:
                            zip_ref.extractall(outdir)
                        else:
                            zip_ref.extractall()
                    print('Deleting',zippath)
                    os.remove(zippath)
                
                # If file is corrupted, move on to next image
                except zipfile.BadZipFile:
                    print('BadZipFile, skipping file',zippath)

if __name__ == "__main__":
    main()
              

