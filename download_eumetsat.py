#!/usr/bin/env python3

#import libraries
import argparse
import eumdac
import datetime
import shutil
import json
import shapely.geometry
import os
import requests.exceptions
import pandas as pd
import sys

# Parameters
credentials_file='credentials_eumetsat.csv'
EXIT_SUCESS=0
EXIT_FAILURE=1
EXIT_SKIP=-1

def read_credentials(credentials_file):

    login = pd.read_csv(credentials_file)
    consumer_key = login["consumer_key"][0]
    consumer_secret = login["consumer_secret"][0]
    credentials = (consumer_key, consumer_secret)

    return credentials


def download_image(product, outdir, credentials_file):

    print("Downloading " + str(product))
  
    credentials = read_credentials(credentials_file)
    token = eumdac.AccessToken(credentials)
    print(f"This token '{token}' expires {token.expiration}")
    
    tstart = datetime.datetime.now()
    out_file = os.path.join(outdir,str(product) + ".zip")
    sen3dir = os.path.join(outdir,str(product))
    print(out_file)
    if (os.path.exists(out_file) or os.path.exists(sen3dir)):
        print('File exists, skipping...')
        return EXIT_SKIP
    else:
        with product.open() as source:
            try:
                dest_file = open(out_file,'wb')
                shutil.copyfileobj(source,dest_file)
                tnow=datetime.datetime.now()
                print(f'Finished in {(tnow-tstart).seconds} seconds')
                return EXIT_SUCESS

            except (FileNotFoundError,requests.exceptions.HTTPError) as err:
                print('Failed with',err)
                return EXIT_FAILURE


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument('-d','--daterange',
                        nargs=2,
                        type=str,
                        required=True, 
                        help='Start_date end_date in YYYYMMDD format. End date is not included in range.')
    parser.add_argument('-p','--polygon',
                        nargs=1,
                        type=str,
                        required=True, 
                        help='File path to geojson file with search area')
    parser.add_argument('-o','--outdir',type=str)
    parser.add_argument('-s','--sat',type=str)
    args = parser.parse_args()
    dtstr = args.daterange
    dtstart = datetime.datetime.strptime(dtstr[0],'%Y%m%d')
    dtend   = datetime.datetime.strptime(dtstr[1],'%Y%m%d')
    polyfile = args.polygon[0]
    outdir = args.outdir
    if not outdir:
        outdir='./'
    sat = args.sat

    credentials = read_credentials(credentials_file)
    token = eumdac.AccessToken(credentials)

    datastore = eumdac.DataStore(token)
    if dtstart >= datetime.datetime.strptime('2024-07-26','%Y-%m-%d'):
        collection='EO:EUM:DAT:0409'
    else:
        collection='EO:EUM:DAT:0885'

    selected_collection = datastore.get_collection(collection)
    print(selected_collection)

    # Read footprint from file
    with open(polyfile) as fobj:
        gj = json.load(fobj)
    footprint = shapely.geometry.shape( gj['features'][0]['geometry'])


    # Retrieve datasets that match our filter
    if sat:
        products = selected_collection.search(
            sat=sat,
            geo=footprint.wkt,
            dtstart=dtstart, 
            dtend=dtend)
    else:
        products = selected_collection.search(
            geo=footprint.wkt,
            dtstart=dtstart, 
            dtend=dtend)
                      
    print(f'Found Datasets: {len(products)} datasets for the given time range')


    nsucess, nfail, nskip = 0,0,0
    for product in products:
        code = download_image(product, outdir, credentials_file)
        if code==EXIT_SUCESS:
            nsucess += 1
        elif code==EXIT_FAILURE:
            nfail += 1
        elif code==EXIT_SKIP:
            nskip += 1

    print('Finished downloading.')
    print('  sucess:',nsucess)
    print('  fail:',  nfail)
    print('  skip:',  nskip)

    if nfail != 0:
        sys.exit(EXIT_FAILURE)
    else:
        sys.exit(EXIT_SUCESS)

if __name__ == '__main__':
    main()

