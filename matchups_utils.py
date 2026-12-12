#!/usr/bin/env python3
'''
Utils to create and plot matchups between in situ and satellite observations

    forelulecmap()
    plot_fu_map(inputimg, samplestep=1, figsize=(6, 6))
    plot_obs(df, dataname, ax, buffer=0.5)
    median_window(ds, vnames, point, window=3, tolerance=None)
    match_obs(obssel, ds, vnames)
    
'''

import os
from pathlib import Path
import xarray as xr
import pandas as pd
import numpy as np
from datetime import datetime
import matplotlib.pyplot as plt
import cartopy
import cartopy.crs as ccrs
from matplotlib.colors import LinearSegmentedColormap


def _hex_to_rgb(value):
    '''
    Converts hex to rgb colours
    value: string of 6 characters representing a hex colour.
    Returns: list length 3 of RGB values'''
    value = value.strip("#") # removes hash symbol if present
    lv = len(value)
    return tuple(int(value[i:i + lv // 3], 16)/256 for i in range(0, lv, lv // 3))


def forelulecmap():
    # Returns Forel Ule colormap
    
    fuh ={"1":"#2158bc",
          "2":"#316dc5",
          "3":"#327cbb",
          "4":"#4b80a0",
          "5":"#568f96",
          "6":"#6d9298",
          "7":"#698c86",
          "8":"#759e72",
          "9":"#7ba654",
          "10":"#7dae38",
          "11":"#95b645",
          "12":"#94b660",
          "13":"#a5bc76",
          "14":"#aab86d",
          "15":"#adb55f",
          "16":"#a8a965",
          "17":"#ae9f5c",
          "18":"#b3a053",
          "19":"#af8a44",
          "20":"#a46905",
          "21":"#a14d04"}
    
    furgb = [_hex_to_rgb(hexstr) for hexstr in fuh.values()]

    cm = LinearSegmentedColormap.from_list('ForelUle',furgb,N=21)
    cm.set_under(color='k', alpha=None)
    cm.set_over(color='k', alpha=None)
    cm.set_bad(color='k', alpha=0)
    
    return cm


# Plot a Forel ule map from netcdf
def plot_fu_map(inputimg, ax=None, samplestep=1, figsize=(6, 6), origin=None, cbar=True):
    '''
    inputimg - xarray dataarray or path for netcdf image or xarray dataarray
    ax - matplotlib axes or None is reading from file
    samplestep - sampling step for FU array, to spedd up plotting
    figsize - Tuple with width and heigh of figure
    origin - 'upper' or 'lower' for plotting latitude increasing upward
    '''
    
    if isinstance(inputimg, xr.DataArray):
        da = inputimg
        extent=(da.coords['longitude'][0], da.coords['longitude'][-1],
                da.coords['latitude'][-1], da.coords['latitude'][0])

    else: # ifr read from netcdf file
        ds = xr.open_dataset(inputimg)
        extent=(ds['longitude'][0], ds['longitude'][-1], 
                ds['latitude'][0], ds['latitude'][-1])
        da = ds['mean']
        

    if ax is None:
        fig = plt.figure(figsize=figsize)
        ax = plt.axes(projection=ccrs.PlateCarree())
    
    da = da.where(da>0.1)
    
    mapp = ax.imshow(da.squeeze()[::samplestep,::samplestep], 
                     extent=extent,
                     origin=origin,
                     cmap=forelulecmap(),
                     vmin=0.5,
                     vmax=21.5,
                     interpolation='none',
                     transform=ccrs.PlateCarree())
    if cbar:
        cbar = plt.colorbar(mapp, ax=ax)
        cbar.set_ticks(range(1,21+1))
        cbar.set_ticklabels(range(1,21+1))
        cbar.set_label('Forel Ule classes')

    try:
        return fig, ax
    except:
        return None, ax


# Plot location of insitu observations
def plot_obs(df, dataname, ax, buffer=0.5):
    """
    df - dataframe with observations. Must have fields latitude and longitude 
    dataname - name to use in legend and figure title
    ax - figure axes to plot on
    
    returns modified axes
    """

    new_extent = [df['longitude'].min()-buffer,
                  df['longitude'].max()+buffer,
                  df['latitude'].min()-buffer,
                  df['latitude'].max()+buffer]
    ax.set_extent(new_extent, ccrs.PlateCarree())

    ax.plot(df['longitude'], 
            df['latitude'],
            transform = ccrs.PlateCarree(),
            marker = '.', 
            c = 'r', 
            linewidth = 0, 
            label = dataname)
    
    plt.title(dataname)
    
    return ax


def _find_idx(coords,point, tolerance=None):
    idxs=[]
    for coordn in coords:
        pval = point[coordn]
        coordvec = coords[coordn].values        
        diff = abs(coordvec-pval)
        idx = diff.argmin()
        if tolerance:
            if diff.min() > tolerance[coordn]:
                return None

        idxs.append(idx)
        

    idxs = dict( zip(coords,idxs) )
    return idxs


def median_window(ds, vnames, point, window=3,tolerance=None):

    idxs = _find_idx(ds.coords, point,tolerance=tolerance)

    if idxs:
        w = round((window-1)/2)
        xi = max( [ idxs['longitude']-w, 0 ] )
        xf = min( [ idxs['longitude']+w, len(ds.coords['longitude']) ] )
    
        yi = max( [ idxs['latitude']-w, 0 ] )
        yf = min( [ idxs['latitude']+w, len(ds.coords['latitude']) ] )
    
        vals = []
        for vname in vnames:
            vals.append(
                np.nanmedian(
                    ds[vname].isel(
                        time=idxs['time'],
                        x=slice(xi,xf+1),
                        y=slice(yi,yf+1)
                    ).values
                )
            )

        return dict(zip(vnames,vals)) 
    
    else:
        return None
    

# Test
#point={'latitude':20.2,'longitude':86.7,'time':np.datetime64('2021-05-31T00:00:00.00')} 

#mw = median_window(ds=ds,
#                   vnames=['mean','se','obs'],
#                   point=point,
#                   window=3,
#                   tolerance={'time':np.timedelta64(16,'D'),'latitude':0.03,'longitude':0.03} )


def match_obs(obssel,ds,vnames):

    ti = datetime.now()

    # sorts and reindexes to skip searching for repeated time-locations
    obssel.sort_values(by=['latitude','longitude','Date_Time'], inplace=True)
    obssel.reset_index(inplace=True)

    nmatches=0
    for iobs, obs in obssel.iterrows():

        point = {'time':obs['Date_Time'].to_datetime64(),
                 'latitude':obs['latitude'],
                 'longitude':obs['longitude']
                }
        if iobs > 0:
            # If repeat locations, reuse last result to save time
            if point == prev_point:
                #print('skip')
                pass # fu = fu
            else:
                fu = median_window(
                    ds=ds,
                    vnames=vnames,
                    point=point,
                    window=1,   # NO WINDOW 
                    tolerance={'time':np.timedelta64(20,'D'),'latitude':0.03,'longitude':0.03}
                )
                print(iobs, fu)
        else: # Very ugly if else with repeated code
            fu = median_window(
                ds=ds,
                vnames=vnames,
                point=point,
                window=1,   # NO WINDOW 
                tolerance={'time':np.timedelta64(20,'D'),'latitude':0.03,'longitude':0.03}
            )

        # assign fu value to table
        if (fu is not None):
            nmatches = nmatches + 1
            for stat in fu:
                obssel.loc[iobs,'FU'+stat]=fu[stat]
            
        prev_point = point
        
    tf = datetime.now()
    if nmatches==0:
        tpermatch = '-'
    else:
        tpermatch = (tf-ti)/nmatches
        
    print(f'Found {nmatches} matches. Took {tf-ti}     {tpermatch} per match     {(tf-ti)/iobs} per obs')

    return obssel
