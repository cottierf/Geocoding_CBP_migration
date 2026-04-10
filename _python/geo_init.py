# Geocoding US Apprehension at the US SouthWest Border
# Source: Border patrol
# Author: Fabien Cottier, CIESIN, Climate School, Columbia
# Script 1: Initialization of geocoding script

# import libraries
import os
import sys
import time
import json
import re
import numpy as np
import pandas as pd
#from geopy.geocoders import GoogleV3



## file paths

# input data
rawData_fPath = sys.argv[3]
scratch = sys.argv[4]

# printout path
outFile = os.path.join(scratch, 'log.txt')
progress_bar_fpath = os.path.join(scratch, 'progress_geocoding.txt')

# cached file locations
inCachedLocOSM = 'savedGeoLocations/cachedDataOSM.txt'
inCachedMissingOSM = 'savedGeoLocations/cachedMissingOSM.txt'
inCachedAdminOSM = 'savedGeoLocations/cachedAdminOSM.txt'
matchedStringOSM_fPath = 'savedGeoLocations/matchedStringOSM.txt'

# log locations
time_dict_fPath = 'diagnostics/timeOSM.txt'
cached_dict_fPath = 'diagnostics/cachedOSM.txt'
exception_fPath = 'diagnostics/exceptionOSM.txt'
county_fPath = 'diagnostics/countyOSM.txt'
street_fPath = 'diagnostics/streetOSM.txt'
language_fPath = 'diagnostics/languageOSM.txt'
geo_N_fPath = 'diagnostics/geo_N.txt'


## helper functions

def prepare_data(data_fPath, chunk_size):

    # load file
    file = pd.read_csv(data_fPath)

    ## cleaning city and state of birth fields
   
    # remove parenthesis containing country name in variables state_birth
    file['state_birth'] = file['state_birth'].str.replace(r' \([\w ]*\)', '', regex=True)

    # remove state_birth starting with EL // exception EL PARAISO (Honduras) & EL PROGRESO (Guatemala)
    file['state_birth'] = file['state_birth'].str.replace('^EL (?!PARAISO|PROGRESO)','', regex=True)

    # remove "DEP" (departamento) suffix from city name
    file['city_birth'] = file['city_birth'].str.replace('(,?\\sDEP|^DEP)\\.?.*$', '', regex=True)

    # change empty string into missing
    file['state_birth'] = file['state_birth'].str.replace('^[\\s]*$', '', regex=True)
    file['state_birth'] = file['state_birth'].apply(lambda x: None if x == '' else x)
    file['city_birth'] = file['city_birth'].str.replace('^[\\s]*$', '', regex=True)
    file['city_birth'] = file['city_birth'].str.replace('^[\\.]*$', '', regex=True)
    file['city_birth'] = file['city_birth'].str.replace('^UNKNOWN$', '', regex=True)
    file['city_birth'] = file['city_birth'].apply(lambda x: None if x == '' else x)

    # replace CD with Ciudad (City)
    file['city_birth'] = file['city_birth'].str.replace('^CD(\\.)?', 'Ciudad', regex=True)

    # for Mexico city, specifically relabel "distrito federal (de México)" as "Mexico City"
    file['state_birth'] = file[['city_birth','state_birth']].apply(lambda x: 'DISTRITO FEDERAL' if x.notnull().iloc[0] and re.search('DISTRITO FEDERAL( DE MEXICO)?', x.iloc[0], re.IGNORECASE) else x.iloc[1], axis = 1)
    file['city_birth'] = file['city_birth'].str.replace('DISTRITO FEDERAL( DE MEXICO)?|DF', 'MEXICO CITY', regex=True)
    file['city_birth'] = file[['city_birth','state_birth']].apply(lambda x: 'MEXICO CITY' if x.notnull().iloc[1] and re.search('DISTRITO FEDERAL( DE MEXICO)?', x.iloc[1], re.IGNORECASE) else x.iloc[0], axis = 1)

    ## creating geocoding queries for openstreetmap

    # city query
    file['osmLoc'] = file[['city_birth','state_birth', 'country_birth']].apply(lambda x: f'{{"city":"{x.iloc[0]}","state":"{x.iloc[1]}","country":"{x.iloc[2]}"}}' if x.notnull().iloc[0] else None, axis = 1)
    # recode as none if city_birth is missing
    file['osmLoc'] = file[['osmLoc','city_birth']].apply(lambda x: None if pd.isna(x.iloc[1]) else x.iloc[0], axis = 1) 
    file['osmLoc'] = file[['osmLoc', 'state_birth']].apply(lambda x: None if (x.iloc[1]=='OTHER - FOR COUNTRIES OTH' or pd.isna(x.iloc[1])) else x.iloc[0], axis = 1)

    # admin 1 query
    file['osmAdmin'] = file[['state_birth', 'country_birth']].apply(lambda x: f'{{"state":"{x.iloc[0]}","country":"{x.iloc[1]}"}}' if x.notnull().iloc[0] else None, axis = 1)
    # recode as none if state_birth is missing
    file['osmAdmin'] = file[['osmAdmin','state_birth']].apply(lambda x: None if (pd.isna(x.iloc[1]) or x.iloc[1] == 'OTHER - FOR COUNTRIES OTH') else x.iloc[0], axis = 1) 

    # alternative query if city_birth present, but missing state_birth
    file['osmLoc_noAdmin'] = file[['city_birth', 'state_birth', 'country_birth']].apply(lambda x: f'{{"city":"{x.iloc[0]}","country":"{x.iloc[2]}"}}' if (np.all(x.notnull().iloc[0]) and (x.iloc[1] == "OTHER - FOR COUNTRIES OTH" or pd.isna(x.iloc[1]))) else None, axis = 1)

    # create variables to store geocoding results
    file['lat'] = None
    file['lon'] = None
    file['noAdmin'] = None
    file['admin_only'] = None
    file['country_only'] = 0
    file['notLocated'] = None
    file['notLocatedCity'] = None
    file['notLocatedAdmin'] = None
    file['notLocatedCityOnly'] = None
    file['geocoder_failure'] = 0

    # chunk file (!only first task!)
    Nrows = len(file)
    k=0
    for start in range(0, Nrows, chunk_size):
        end = start + chunk_size if start + chunk_size < Nrows else Nrows
        chunk = file[start:end]
        chunk.to_csv(os.path.join(scratch, f'_tmp/extract_{k}.csv'), index = False)
        k += 1

def init_cached_dicts():
    savedGeocodes_osm = {}
    savedGeocodesAdmin_osm = {}
    savedMissing_osm = {}
    matched_string = {}
    return savedGeocodes_osm, savedGeocodesAdmin_osm, savedMissing_osm, matched_string

def init_log_dicts():
    time_dict = {'start_time' : time.time()}
    cached_dict = {'notCached' : 0, 'cached' : 0, 'cachedMissing' : 0}
    exception = {}
    county = {}
    street = {}
    language = {}
    geo_N = {}
    return time_dict, cached_dict, exception, county, street, language, geo_N

def open_dict(file):
    with open(file) as f:
        my_dict = f.read()
    my_dict = json.loads(my_dict)
    if type(my_dict) != dict:
        my_dict = dict()
    return my_dict

def progress_bar(file_path):
    percent_complete = 0
    bar_length = 50
    filled_length = int(bar_length * percent_complete // 100)
    bar = '=' * filled_length + '-' * (bar_length - filled_length)
    # Write progress to file every 0.1%
    with open(file_path, 'w') as f:
        f.write(f'Geocoding progress:\r[{bar}] {percent_complete:.1f}% (Initialization)')
        f.write('\n')


# launch geocoding script
if __name__ == "__main__":
    
    # progress bar
    progress_bar(progress_bar_fpath)
    
    # command arguments
    init = (sys.argv[1] == 'True')
    chunk_size = int(sys.argv[2])
    
    # preprocess data
    prepare_data(rawData_fPath, chunk_size)
    
    if init:
        # initialize geolocation dictionaries
        savedGeocodes_osm, savedGeocodesAdmin_osm, savedMissing_osm, matched_string = init_cached_dicts()
        
        # initialize log dictionaries
        time_dict, cached_dict, exception, county, street, language, geo_N = init_log_dicts()
        
        # write geo dictionaries to disk
        with open(inCachedLocOSM, 'w') as f:
            json.dump(savedGeocodes_osm, f)
        with open(inCachedAdminOSM, 'w') as f:
            json.dump(savedGeocodesAdmin_osm, f)
        with open(inCachedMissingOSM, 'w') as f:
            json.dump(savedMissing_osm, f)
        with open(matchedStringOSM_fPath, 'w') as f:
            json.dump(matched_string, f)

        # write geocoding logs to disk
        with open(time_dict_fPath, 'w') as f:
            json.dump(time_dict, f)
        with open(cached_dict_fPath, 'w') as f:
            json.dump(cached_dict, f)
        with open(county_fPath, 'w') as f:
            json.dump(county, f)
        with open(street_fPath, 'w') as f:
            json.dump(street, f)
        with open(exception_fPath, 'w') as f:
            json.dump(exception, f)
        with open(language_fPath, 'w') as f:
            json.dump(language, f)
        with open(geo_N_fPath, 'w') as f:
            json.dump(geo_N, f)
        
    # initialize log file
    with open(outFile, 'w') as f:
        f.write('')

# END SCRIPT