#!/usr/bin/env python3

import xarray as xr
import numpy as np
import matplotlib.pyplot as plt
import argparse
import rasterio
import rasterio.warp
from scipy.interpolate import griddata
import cartopy
import cartopy.crs as ccrs
import datetime
import regrid_utils
import resource
import pathlib
import datetime


wgs_crs = 'EPSG:4326'


def calc_stats(da,period):


    # replace 0s by nan
    da = da.where( da.values > 0.1)

    stats = ['mean','std','obs','median','min','max','se']
    # Note: *1.0 converts to float as geotiff of type int in unreadable in qgis
    darrlst = [da.resample(time=period).mean(dim="time", skipna=True),
               da.resample(time=period).std(dim="time", skipna=True),
               da.resample(time=period).count(dim="time"),
               da.resample(time=period).median(dim="time", skipna=True),
               da.resample(time=period).min(dim="time", skipna=True),
               da.resample(time=period).max(dim="time", skipna=True)
              ]
    # Standard error
    darrlst.append( darrlst[1]/darrlst[2]**0.5 )

    return stats, darrlst, 


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument('-f','--fpattern',
                        required=True,
                        type=str, 
                        help="file path with search pattern for input files e.g. \"/home/files/*.nc\"")
    parser.add_argument('-d','--datavar',
                        type=str,
                        required=True,
                        help="Name of data variable in input files")
    parser.add_argument('-p','--period',
                        help='D, W, MS, A for day, week, month, year',
                        type=str,
                        required=True)
    parser.add_argument('-o','--outfile',type=str,
                        required=True)
    args = parser.parse_args()
    fpattern = args.fpattern
    datavar = args.datavar
    period = args.period
    outfile = args.outfile

    chunks={"time": -1, "y":1000,"x":1000}
    print('open_mfdataset chunks=',chunks)
    ds = xr.open_mfdataset(fpattern,  chunks=chunks)
    print('Found',len(ds.time),'images')
    startt = datetime.datetime.now()

    print('Calculating time statistics')
    stats, darrlst = calc_stats(ds[datavar], period)

    usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print('** calc_stats took', datetime.datetime.now() - startt, 'and used', usedkb/1e6,'GB of memory')

    nperiods,rows,cols = darrlst[0].shape
    # save results to netcdf
    outds = xr.Dataset( dict( [(name,val) for name, val in zip(stats,darrlst)] ) )
    print('Saving to netcdf')
    startt = datetime.datetime.now()
    outds.to_netcdf( pathlib.Path(outfile).with_suffix('.nc') )

    usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print('** Saving to netcdf took', datetime.datetime.now() - startt, 'and used', usedkb/1e6,'GB of memory')

    # Placeholder to test argument to save to geotiff
    if True:
        # save each statistic and period to geotiff
        print('Saving to geotiffs')
        startt = datetime.datetime.now()
        for istat, stat in enumerate(stats):
            for iperiod in range(nperiods):

                fparts = outfile.split('.')
                fparts.insert(-1, stat)
                # if only 1 period omit from filename 
                if (nperiods>1):
                    fparts.insert(-1, str(iperiod+1)+period )
                outfilestat = '.'.join( fparts )
                outfilestat = pathlib.Path(outfilestat).with_suffix('.tif')
                print('  outfilestat:',outfilestat)

                print('    min:',np.nanmin( darrlst[istat][iperiod,:,:] ),
                      '    max:',np.nanmax( darrlst[istat][iperiod,:,:] ) )

                regrid_utils.array_to_geotiff(ds.coords['longitude'].values, 
                                              ds.coords['latitude'].values,
                                              darrlst[istat][iperiod,:,:].squeeze(), 
                                              wgs_crs,
                                              outfilestat,
                                              descriptions=stat)

        usedkb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print('** Saving to geotiff took', datetime.datetime.now() - startt, 'and used', usedkb/1e6,'GB of memory')

    print('Finished calc_time_stats')
    

if __name__ == '__main__':
    main()

