#!/usr/bin/env python
'''
Utils to regrid geographic arrays and to save to geotiff 
    and CF compliant netcdf files

    regrid_wgs(lons, lats, image, res, bounds=None)

    array_to_geotiff(xcoords, ycoords, array, crs, fname)

    reproject(longitude,latitude,source,src_crs,dst_crs)

'''

import xarray as xr
import sys, os
import numpy as np
import matplotlib.pyplot as plt
import math
import argparse
import rasterio
import rasterio.warp
from scipy.interpolate import griddata
import datetime
import numpy as np

EQRADIUS = 6378137.0
POLRADIUS = 6356752.314245
RADIUS = (POLRADIUS+EQRADIUS)/2
DEGREEM = 2*math.pi*RADIUS/360 # arc of a degree in m


def filter_coords(x2d, y2d, val2d):
    '''
    mask locations where coordinates have jumps
    '''
    mask_oorange = np.logical_or.reduce((
            x2d<-180,
            x2d > 360,
            y2d <-90,
            y2d > 90
            ))

    print('regrid_utils.filter_coords():')
    print('\tnum. of out of range values', np.sum(mask_oorange))

    mask_xjumps = _detect_jumps(x2d)
    mask_yjumps = _detect_jumps(y2d)
    print('\tnum. of jumps in x', np.sum(mask_xjumps))
    print('\tnum. of jumps in y', np.sum(mask_yjumps))

    mask = (mask_xjumps | mask_yjumps)
    mask = (mask_oorange | mask)
    print('\tnum of jumps overall', np.sum(mask))

    x2df = np.where(mask, np.nan, x2d )
    y2df = np.where(mask, np.nan, y2d )
    val2df = np.where(mask, np.nan, val2d )

    return x2df, y2df, val2df


def _detect_jumps(array):
    '''
    Detemine typical rate of change in x and y
    (dx, dy) and find locations where
    array changes over 3*abs(dx) or 3(abs(dy)
    '''

    dx = np.diff(array, axis=1)
    dx.resize(array.shape)
    deltax = np.median(dx)
    maskx = np.abs(dx) > 3*abs(deltax)

    dy = np.diff(array, axis=0)
    dy.resize(array.shape)
    deltay = np.median(dy)
    masky = np.abs(dy) > 3*abs(deltay)

    mask = np.logical_or(maskx, masky)

    return mask

def numnaninf(arr):
    """
    returns the number of NaN and Inf values in 1d array
    """
    return np.sum(~np.isfinite(arr.ravel()))


def regrid_wgs(lons, lats, image, res, bounds=None, debug=False):
    '''
    Regrids an irregular arrays onto a new latlon grid
    Input:
        lons - array with longitude values for each image pixel
        lats - array with latitude values for each image pixel
        image - array of values to be regrided
        res - (reslon, reslat) resolution of new grid in x (lon) and y (lat)
        bounds (optional) - west, south, east, north coordinates of new grid
        debug (optional) - if True print debug info
    Returns:
        regrided - regrided array
    '''

    from scipy.interpolate import griddata

    reslon,reslat = res

    if bounds:
        west, south, east, north = bounds
        # Create grid compatible with an origin in 0,0
        west = (west // reslon)*reslon
        east = (east // reslon)*reslon
        south = (south // reslat)*reslat
        north = (north // reslat)*reslat
    else:
        # Create grid compatible with an origin in 0,0
        west = (lons.min() // reslon)*reslon
        east = (lons.max() // reslon)*reslon
        south = (lats.min() // reslat)*reslat
        north = (lats.max() // reslat)*reslat

    # Create regular grid respecting origin in 0,0
    newlon1d = np.arange(west, east, reslon)
    newlat1d = np.arange(north, south, -1*reslat)
    grid_lon, grid_lat = np.meshgrid(newlon1d, newlat1d)

    print('New grid shape:',len(newlon1d),'lon',len(newlat1d),'lat')

    lonsf, latsf, imagef = filter_coords(lons, lats, image)

    # create mask where 
    #  - coord values are missing (masked in filter_coords) OR
    #  - image values are missing
    maskcoords = np.logical_or(
            np.isnan(lonsf),
            np.isnan(latsf)
    )

    lons1d = lonsf[~maskcoords].ravel()
    lats1d = latsf[~maskcoords].ravel()
    vals1d = imagef[~maskcoords].ravel()

    startt = datetime.datetime.now()

    if debug:
        print(f'regrid_wgs')
        print(f'\tVar        num of NaN or Inf')
        print(f'\tlonsf      {numnaninf(lonsf)}',lonsf[0,:5])
        print(f'\timagef     {numnaninf(imagef)}',imagef[0,:5])
        print(f'\tmaskcoords {numnaninf(maskcoords)}', maskcoords[0,:5])
        print(f'\tlons1d     {numnaninf(lons1d)}', lons1d[:5])
        print(f'\tlats1d     {numnaninf(lats1d)}', lats1d[:5])
        print(f'\tvals1d     {numnaninf(vals1d)}', vals1d[:5])
        print(f'\tgrid_lon   {numnaninf(grid_lon)}', grid_lon[0,:5])
        print(f'\tgrid_lat   {numnaninf(grid_lat)}', grid_lat[0,:5])
    mask_extrap = np.isnan(
        griddata((lons1d, lats1d),
                 vals1d,
                 (grid_lon, grid_lat),
                 method='linear')
    )
    print('  ** griddata linear took', datetime.datetime.now() - startt)

    startt = datetime.datetime.now()
    regrided = griddata((lons1d, lats1d),
                        vals1d,
                        (grid_lon, grid_lat),
                        method='nearest')
    print('  ** griddata nearest took', datetime.datetime.now() - startt)

    regrided = np.where(mask_extrap, np.nan, regrided)

    return (newlon1d, newlat1d, regrided)


def array_to_geotiff(xcoords, ycoords, array, crs, fname, descriptions=None):
    '''
    Write georeferenced array to Geotiff
    Input:
        xcoords - 1D array with x coordenates
        ycoords - 1D array with y coordinates
        array - 2D or 3D array to be saved
        crs - str, dict, or CRS;
            The coordinate reference system.
        fname - file name to be saved to
    '''

    left=xcoords[0]
    right=xcoords[-1]
    bottom=ycoords[-1]
    top=ycoords[0]
    # For single band
    if len(array.shape) == 2:
        height, width=array.shape
        nbands = 1
    # For multiband image, not yet working
    elif len(array.shape) == 3:
        nbands, height, width=array.shape
    transform = rasterio.transform.from_bounds(left,bottom,right,top, 
                                               width, height)

    with rasterio.open(
            fname,
            'w',
            #driver='GTiff',
            width=width,
            height=height,
            count=nbands,
            dtype=array.dtype,
            #nodata=0,
            transform=transform,
            crs=crs) as dst:
        dst.write(array,1)
        if (descriptions and nbands>1):
            dst.descriptions =tuple(descriptions)


def array_to_netcdf(xcoords, ycoords, array, crs, fname, name, time):
    '''
    TO DO add crs. Maybe needs to use rioxarray

    Write georeferenced array to CF compliant netcdf
    Input:
        xcoords - 1D array with x coordenates
        ycoords - 1D array with y coordinates
        array - 2D array of image to be saved
        crs - str, dict, or CRS;
            The coordinate reference system.
        fname - file name to be saved to
        name - string with variable name 
        time - 
    '''

    da = xr.DataArray(name=name,
                      data=array.reshape((1,)+array.shape),
                      dims=['time', 'y','x'], 
                      coords={'time':[time],'latitude':(['y'],ycoords),'longitude':('x',xcoords)})

    # Write ForelUle as uint8 (10-210 to represent 1.0 to 21.0)
    encoding = {da.name:{'dtype':'uint8', 
                         'scale_factor':0.1, 
                         '_FillValue':0,
                         'chunksizes': (1, min([1000, len(ycoords)]), min([1000, len(xcoords)]) ),
                         'zlib':True} }

    ret = da.to_netcdf(fname, encoding=encoding)

    return ret


def reproject(longitude,latitude,source,src_crs,dst_crs):
    '''
    reproject
    Reproject array from src_crs to dst_crs and save as GeoTiff
    Input:
        longitude - 1D array with longitude values for each image pixel (x axis)
        latitude - 1D array with latitude values for each image pixel (y axis)
        source - 2D array of values to be reprojected
        src_crs - str, dict, or CRS;
            The coordinate reference system of the source array.
        dst_crs - str, dict, or CRS;
            The coordinate reference system to reproject to.
    Returns:
        destination - reprojected array
    '''
    with rasterio.Env():

        (src_height, src_width) = source.shape
        west  = longitude[0]
        south = latitude[-1]
        east  = longitude[-1]
        north = latitude[0]

        # DBG
        # print('src_shape, src_height, src_width')
        # print(source.shape, src_height, src_width)
        src_transform = rasterio.transform.from_bounds(west, south, east, north, 
                                                       src_width, src_height)

        dst_transform, dst_width, dst_height = rasterio.warp.calculate_default_transform(
            src_crs, dst_crs, 
            width=src_width, 
            height=src_height, 
            left=west,
            bottom=south,
            right=east,
            top=north)
        dst_shape = (dst_height, dst_width)

        destination = np.zeros(dst_shape, 'float')

        #print('dst_transform:\n', dst_transform)
        print('dst_height, dst_width')
        print(dst_height, dst_width)


        # Reprojection from WGS to UTM
        rasterio.warp.reproject(
            source,
            destination,
            src_transform=src_transform,
            src_crs=src_crs,
            dst_transform=dst_transform,
            dst_crs=dst_crs,
            resampling=rasterio.warp.Resampling.nearest)

        assert destination.any()        

        # Write destination as GeoTiff
        with rasterio.open(
                dst_tiff,
                'w',
                driver='GTiff',
                width=dst_shape[1],
                height=dst_shape[0],
                count=1,
                dtype='float32',
                nodata=0,
                transform=dst_transform,
                crs=dst_crs) as dst:
            dst.write(destination, indexes=1)
