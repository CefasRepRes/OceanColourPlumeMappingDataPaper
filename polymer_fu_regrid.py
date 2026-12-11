#!/usr/bin/env python
from polymer.level2_nc import Level2_NETCDF
from polymer.level1_olci import Level1_OLCI
from polymer.level1_meris import Level1_MERIS
from polymer.main import run_atm_corr
from polymer.gsw import GSW

import xarray as xr
from glob import glob
from pathlib import Path
import argparse
import datetime
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import numpy as np
import os
import fume
import regrid_utils # module in jasmin_chain
import resource

wgs_crs = 'EPSG:4326'
masklst = ['LAND', 
           'CLOUD_BASE', 
           'L1_INVALID', 
           'NEGATIVE_BB', 
           'OUT_OF_BOUNDS', 
           'EXCEPTION', 
           'THICK_AEROSOL']


def _run_polymer(infile, outdir=None, mp=1, sensor=None):
    # Convert to string in case it is a Path object
    infname = str(infile.name)
    outfname = infname.replace('SEN3', 'polymer.nc')
    if outdir:
        outfname = Path(outdir) / outfname
    if sensor == 'olci':
        level1 = Level1_OLCI(
                str(infile),
                landmask=GSW()
            )
    elif sensor == 'meris':
        level1 = Level1_MERIS(
                str(infile),
                landmask=GSW()
            )
    else:
        raise ValueError(f"Unrecognized sensor: {sensor}")
    run_atm_corr(
            level1,
                # DBG avoid problem when 180E is erroneuously requested
                #landmask=None),
            Level2_NETCDF(
                filename=str(outfname),
                overwrite=True
            ),
            normalize=0,
            multiprocessing=mp, # use multiple cores of your processor in parallel
    )


def _create_qa_mask(maskarr, masklst):
    # Create a binary mask array by extracting the specified bit from each element in the mask_array
    # Bit positions are 0-indexed from the right: 
    # - Bit 1 is the second bit (counting from the right)
    # Input:
    # maskarr - array with bitmask values
    # masklst - list of mask names to apply

    # Import the bit meanings into a dictionary

    import math 
    # parse documentation on bit meanings into a dictionary
    doclst = maskarr.attrs['description'].split(', ')
    bitlst = []
    labellst = []
    for pair in doclst:
        label, bit = pair.split(':')
        bitlst.append(int(math.log(int(bit),2)))
        labellst.append(label)
    bitdict = dict(zip(labellst, bitlst))

    # Ensure maskarr is a numpy array
    try:
        maskarr = maskarr.values
    except AttributeError:
        pass

    compoundmask = np.zeros(maskarr.shape, dtype=bool)
    for maskname in masklst:

        # Get bit position for specified mask name
        bitpos = bitdict[maskname]

        # Create masks for specified bit
        # << is the left bit shifting operator
        binaryfilter = 1 << bitpos
        # compound mask is union of masked pixels
        compoundmask = (((maskarr & binaryfilter) > 0) | compoundmask)

    return compoundmask


def _mask_oorange(fui_arr):
    """
    mask out of range ForelUle values
    """

    fui_arr = np.where( (fui_arr > 0) & (fui_arr < 22), fui_arr, np.nan)
    return fui_arr


def numnaninf(arr):
    """
    returns the number of NaN and Inf values in 1d array
    """
    return np.sum(~np.isfinite(arr.ravel()))


def _run_fu(infile, sensor=None):
    '''
    _run_fu Run ForeUle classification
    Input:
        infile - Path to netcdf input file with reflectances
                 (output of Polymer)
    Returns:
        lon_2d - Longitude for each image pixel
        lat_2d - Latitude for each image pixel
        fu_arr - Array with Forel Ule Index values
    '''

    if sensor is None:
        raise ValueError("Sensor must be specified")

    print('infile', infile)
    polymerds = xr.open_dataset(infile, engine='netcdf4')

    # Extract wavelengths from band names
    wavelength = []
    bandid = []
    reflectance_name = 'Rw'
    for var in polymerds.data_vars:
        if reflectance_name in var:
            freq = int(var.replace(reflectance_name,''))
            if 380 < freq < 720:
                bandid.append(var)
                wavelength.append( freq )

    # Create a 3-D array along wavelength dimension
    Rw = xr.concat( [polymerds[id] for id in bandid] ,dim='wavelength')
    Rw.name = 'Rw'
    Rw = Rw.assign_coords(wavelength=wavelength)

    # Calculate ForelUle
    (fui_arr,_) = fume.calc_ForelUle_image(Rw.coords['wavelength'].values, 
                                           Rw,
                                           sensorcorr=sensor,
                                           fucalibration='data/hue_angle_limits_NWW2013.csv')

    fui_arr = _mask_oorange(fui_arr)
    compoundmask = _create_qa_mask(polymerds['bitmask'].astype(int), masklst)
    fui_arr = np.where(compoundmask, np.nan, fui_arr)

    lon_2d = polymerds['longitude'].values
    lat_2d = polymerds['latitude'].values

    return lon_2d, lat_2d, fui_arr


def _regrid(lon_2d, lat_2d, image_arr, res, bounds=None):
    '''
    _regrid
    Input:
        lon_2d - Logitude for each image pixel
        lat_2d - Latitude for each image pixel
        image_arr - Image to be regrided
        res - one or two scalars with resolution in degrees
            (res)
            (reslon,reslat)
    Returns:
        newlon1d
        newlat1d
        regrided_wgs
    '''


    newlon1d, newlat1d, regrided_wgs = regrid_utils.regrid_wgs(
            lon_2d, 
            lat_2d, 
            image_arr, 
            res=res,
            bounds=bounds,
        )

    return newlon1d, newlat1d, regrided_wgs


def main():

    # Command line arguments
    parser = argparse.ArgumentParser()
    parser.add_argument('-i','--infile', help = 'input image file path')
    parser.add_argument('-o','--outdir', help = 'output directory')
    parser.add_argument('--mp',type=int, required=False, help = 'multiprocessing')
    parser.add_argument('-r','--resolution',
                        nargs='+',
                        type=float,
                        required=False,
                        help='resolution in degrees: lon lat)')
    parser.add_argument('-b','--bounds',
                        nargs='+',
                        type=float,
                        required=False,
                        help='bounds as: west south east north)')
    parser.add_argument('--outtype',choices=['nc','tif'] )
    parser.add_argument('--calc',type=str,help='string with steps to calculate: default is pf for polymer+fu')
    parser.add_argument('--fusave',type=str, choices=['f','t'], help='optional saving the Forl-Ule as netcdf file: default is f for false which can be changed to true t')

    args = parser.parse_args()
    infile = Path(args.infile)

    if args.outdir:
        outdir = Path(args.outdir)
    mp = args.mp

    if args.calc:
        calc = args.calc
    else:
        calc='pf'

    if args.resolution:
        if len(args.resolution) ==1:
            res=(args.resolution[0], args.resolution[0])
        elif len(args.resolution) == 2:
            res=(args.resolution[0], args.resolution[1])
        else:
            raise ValueError('Incorrect number of argument to --resolution')
    else:
        if 'f' in calc:
            raise ValueError('Option --calc f requires argument --resolution')
        else:
            res=None

    if args.bounds:
        if len(args.bounds)==4:
            bounds=tuple(args.bounds)
        else:
            raise ValueError('Incorrect number of arguments to --bounds: west south east north')
    if args.calc:
        calc = args.calc
    else:
        calc='pf'
    outtype=args.outtype
    if args.fusave:
      fusave = args.fusave
    else:
      fusave = 'f' #f for false


    # extract file name from path
    fname = infile.name
    indir = infile.parent

    if '_MER_' in fname:
        sensor = 'meris'
    elif 'S3' in fname:
        sensor = 'olci'
    else:
        raise ValueError(f"Unrecognized sensor in filename: {fname}")
    
    # Polymer atmospheric correction 
    if 'p' in calc:
        startt = datetime.datetime.now()
        _run_polymer(infile, outdir=outdir, mp=mp, sensor=sensor)
        print('** Polymer took', datetime.datetime.now() - startt)
        usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print('Used ', usedkb/1e6,'GB in memory')
 
    if 'f' in calc:
        if outtype == 'nc':
            if sensor=='olci':
                # OLCI images have date as 4th element of directory name
                dtstr = [s for s in fname.split('_') if s][4]
            elif sensor=='meris':
                # MERIS images have date as 5th element of directory name
                dtstr = [s for s in fname.split('_') if s][5]
            dt = datetime.datetime.strptime(dtstr,'%Y%m%dT%H%M%S')
            # If input file to script has ".polymer.nc", strip to form correct output fname
            if 'p' in calc:
                polymerpath =  outdir / fname.replace('.SEN3', '.polymer.nc')
            else:
                polymerpath = infile
            outpath = outdir / (polymerpath.name.replace('polymer.nc','L2.nc'))
            print('polymerpath :', polymerpath)
            print('outpath     :', outpath)
        else:
            fname = fname.replace('.polymer', '')
            outpath = outdir / Path(fname).with_suffix('.L2.tif')

        if os.path.isfile(outpath):
            print('...file already exists, not running FU and regrid')
        else: 
            # ForelUle
            startt = datetime.datetime.now()
            lon_2d, lat_2d, fui_arr = _run_fu(polymerpath, sensor=sensor)
            print('** ForelUle took', datetime.datetime.now() - startt)
            usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print('Used ', usedkb/1e6,'GB in memory')
            
            #####export FU #######################
            startt = datetime.datetime.now()
            fname = fname.replace('.polymer', '')
            outpathfu = outdir / Path(fname).with_suffix('.FU.L2.nc')
            if fusave == 't':

                # Extract the unique lat and lon values
                lat1d = lat_2d[:, 0]  # first column, all rows
                lon1d = lon_2d[0, :]  # first row, all columns
                regrid_utils.array_to_netcdf(lon1d, lat1d, fui_arr, wgs_crs,
                                            fname=outpathfu,
                                            name='ForelUle', 
                                            time=dt)

                print('** Saving FU file took', datetime.datetime.now() - startt)
                usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                print('Used ', usedkb/1e6,'GB in memory')
          
            ################################################################


            # Regridding to WGS84
            startt = datetime.datetime.now()
            newlon1d, newlat1d, fui_regrided = _regrid(lon_2d, lat_2d, fui_arr, res, bounds=bounds)
            print('** Regrid took', datetime.datetime.now() - startt)
            usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print('Used ', usedkb/1e6,'GB in memory')

            # Save georeferenced file
            startt = datetime.datetime.now()
            if outtype == 'nc':
                regrid_utils.array_to_netcdf(newlon1d, newlat1d ,fui_regrided, wgs_crs,
                                             fname=outpath,
                                             name='ForelUle', 
                                             time=dt)
            else:
               regrid_utils.array_to_geotiff(newlon1d, newlat1d ,fui_regrided, wgs_crs,fname=outpath)
            print('** Save to file took', datetime.datetime.now() - startt)
            usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print('Used ', usedkb/1e6,'GB in memory')


if __name__ == '__main__':
    main()
