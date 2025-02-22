# Geocoding US Apprehension at the US SouthWest Border (FY10-22)
# Source: Border patrol
# Author: Fabien Cottier, CIESIN, Climate School, Columbia


# import libraries
import os
import sys
from contextlib import redirect_stdout
from collections import Counter
import time
import json
import numpy as np
import pandas as pd
import geopandas as gpd



## file paths

# input data
scratch = sys.argv[2]

# output data fPath
geocodedDatset_fPath = os.path.join(scratch, 'geo_CBP_apprehensions.csv')

# printout path
gecodingResults = os.path.join(scratch, 'geocodingResults.txt')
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

def load_cached_dicts():
    savedGeocodes_osm = open_dict(inCachedLocOSM)
    savedGeocodesAdmin_osm = open_dict(inCachedAdminOSM)
    savedMissing_osm = open_dict(inCachedMissingOSM)
    matched_string = open_dict(matchedStringOSM_fPath)
    return savedGeocodes_osm, savedGeocodesAdmin_osm, savedMissing_osm, matched_string

def load_log_dicts():
    time_dict = open_dict(time_dict_fPath)
    cached_dict = open_dict(cached_dict_fPath)
    exception = open_dict(exception_fPath)
    county = open_dict(county_fPath)
    street = open_dict(street_fPath)
    language = open_dict(language_fPath)
    geo_N = open_dict(geo_N_fPath)
    return time_dict, cached_dict, exception, county, street, language, geo_N

def open_dict(file):
    with open(file) as f:
        my_dict = f.read()
    my_dict = json.loads(my_dict)
    if type(my_dict) != dict:
        my_dict = dict()
    return my_dict

def collate_dataset(iterMax):
    for i in range(0, iterMax+1):
        if i == 0:
            data = pd.read_csv(os.path.join(scratch, f'_tmp/geo_extract_{i}.csv'))
        else:
            data = pd.concat([data, pd.read_csv(os.path.join(scratch, f'_tmp/geo_extract_{i}.csv'))], ignore_index = True)
    return data 

def compute_elapsed_time(end_time, start_time):
    elapsed_time = round(end_time - start_time)
    # Convert to days, hours, minutes, and seconds
    days, remainder = divmod(elapsed_time, 86400)       # 86400 seconds in a day
    hours, remainder = divmod(remainder, 3600)          # 3600 seconds in an hour
    minutes, seconds = divmod(remainder, 60)            # 60 seconds in a minute
    elapsed_time_formatted = f'{int(days)}d {int(hours):02}:{int(minutes):02}:{int(seconds):02}'
    return elapsed_time_formatted

def progress_bar(file_path):
    percent_complete = 100
    bar_length = 50
    filled_length = int(bar_length * percent_complete // 100)
    bar = '=' * filled_length + '-' * (bar_length - filled_length)
    # Write progress to file every 0.1%
    with open(file_path, 'w') as f:
        f.write(f'Geocoding progress:\r[{bar}] {percent_complete:.1f}% (Completed)')
        f.write('\n')

# launch geocoding script
if __name__ == "__main__":
   
    # command arguments
    maxIter = int(sys.argv[1])

    # load gelocation dictionaries
    savedGeocodes_osm, savedGeocodesAdmin_osm, savedMissing_osm, matched_string = load_cached_dicts()

    # load cached dictionaries
    time_dict, cached_dict, exception, county, street, language, geo_N = load_log_dicts()

    # collate dfset
    df = collate_dataset(maxIter)

    # record end time
    time_dict['end_time'] = time.time()
    time_dict['elapsed_time'] = compute_elapsed_time(time_dict['end_time'], time_dict['start_time'])

    # # add flag for geocoding level
    df['geo_lvl'] = None
    df['geo_lvl'] = df.apply(lambda row: matched_string.get(row['osmLoc'], row['geo_lvl']), axis=1)
    df['geo_lvl'] = df.apply(lambda row: matched_string.get(row['osmLoc_noAdmin'], row['geo_lvl']) if pd.isna(row['geo_lvl']) else row['geo_lvl'], axis=1)
    df['geo_lvl'] = df.apply(lambda row: matched_string.get(row['osmAdmin'], row['geo_lvl']) if pd.isna(row['geo_lvl']) else row['geo_lvl'], axis=1)
    df['geo_lvl'] = df.apply(lambda row: 'country' if row['country_only'] == 1 else row['geo_lvl'], axis=1)
    df['geo_lvl'] = df.apply(lambda row: 'country' if row['notLocated'] == 1 else row['geo_lvl'], axis=1)
    df['geo_lvl'] = df[['geo_lvl', 'geocoder_failure']].map(lambda x: None if x.iloc[1] == 1 else x.iloc[0])

    # add flags for county, street and language
    df['county_Q'] = df['osmLoc'].map(lambda x: 1 if x in county else 0)
    df['county_Q'] = df[['lat','county_Q']].apply(lambda x: None if pd.isna(x.iloc[0]) else x.iloc[1], axis = 1)
    df['street_Q'] = df['osmLoc'].map(lambda x: 1 if x in street else 0)
    df['street_Q'] = df[['lat','street_Q']].apply(lambda x: None if pd.isna(x.iloc[0]) else x.iloc[1], axis = 1)
    df['lang_Q'] = df['osmLoc'].map(lambda x: 1 if x in language else 0)
    df['lang_Q'] = df[['lat','lang_Q']].apply(lambda x: None if pd.isna(x.iloc[0]) else x.iloc[1], axis = 1)
    df['multi_R'] = None
    df['multi_R'] = df.apply(lambda row: geo_N.get(row['osmLoc'], row['multi_R']), axis=1)
    df['multi_R'] = df.apply(lambda row: geo_N.get(row['osmLoc_noAdmin'], row['multi_R']) if pd.isna(row['multi_R']) else row['multi_R'], axis=1)

    # reorganize columns
    columns = [
        'rID','FY', 'year', 'month', 'appr_date', 'age', 'citizenship', 'city_birth',
        'state_birth', 'country_birth', 'iso2c_birth', 'demographic',
        'N_subject_event', 'N_subject_fmu', 'osmLoc', 'osmAdmin',
        'osmLoc_noAdmin', 'noAdmin', 'admin_only', 'country_only',
        'notLocated', 'notLocatedCity', 'notLocatedAdmin', 'notLocatedCityOnly',
        'county_Q', 'street_Q', 'lang_Q','multi_R',
        'lat', 'lon', 'geo_lvl', 'geocoder_failure'
    ]
    columns = [col for col in columns if col in df.columns] # rID does not in the test datasets
    df = df[columns]
    
    # export geocoded dataset
    df.to_csv(geocodedDatset_fPath, index = False)

    # export time dict
    json.dump(time_dict, open(time_dict_fPath,'w'))

    # extract summaries
    geo = df["lat"].count()
    geoMun = df.shape[0]-(df['admin_only'].sum()+df['noAdmin'].sum()+df['country_only'].sum()+df['notLocated'].sum()+df['geocoder_failure'].sum())
    noLoc = df[['country_only', 'notLocated']].sum().sum()

    # print report
    with open(gecodingResults, 'w') as f:
        with redirect_stdout(f):
            print('\n------------------------')
            print('--- Geocoding Report ---')
            print('------------------------\n')
            print('Algorithm diagnostics:')
            print(f'Length list of coordinates: {df.shape[0]}')
            print(f'Number cached: {cached_dict["cached"]}')
            #print(f'Number missing cached: {cachedMissing}') # number should not be added due to potential multiple geolocation request at city and admin 1 level
            print(f'Number geocoded, but not cached: {cached_dict["notCached"]}')
            print(f'Number not gelocated at any level: {round(df["notLocated"].sum())}')
            print(f'Number not gelocated at city/county level: {round(df[['notLocatedCity', 'notLocatedCityOnly']].sum().sum())}')
            print(f'Number country only: {df["country_only"].sum()}')
            print(f'Number geocoder failure : {len(exception)}')
            print(f'Elapsed time: {time_dict["elapsed_time"]} seconds') # do not add

            print('\nGeocoding results:')
            print(f'Number geolocated: {geo} ({round(100*geo/df.shape[0],2)}%)')
            print(f'Number geolocated at city/county level: {round(geoMun)} ({round(100*geoMun/df.shape[0],2)}%)')
            print(f'Number geolocated at city/county level, but no admin: {round(df["noAdmin"].sum())} ({round(100*df["noAdmin"].sum()/df.shape[0],2)}%)')
            print(f'Number geolocated at admin 1 level: {round(df["admin_only"].sum())} ({round(100*df["admin_only"].sum()/df.shape[0],2)}%)')
            print(f'Number not geocoded: {round(noLoc)} ({round(100*noLoc/df.shape[0],2)}%)')

            print('\nAddditional information (!dictionary based!):')
            print(f'Unique geolocations based on county reformulated query: {len(county)} ({round(df["county_Q"].sum())} obs)') # do not add
            print(f'Unique geolocations based on street reformulated query: {len(street)} ({round(df["street_Q"].sum())} obs)') # do not add
            print(f'Unique geolocations based on letter inversion reformulated query: {len(language)} ({round(df["lang_Q"].sum())} obs)') # do not add

            # print unique list of matched letter inversion
            print('\nLetter inversion reformulated queries:')
            counted_values =  Counter(list(language.values()))
            for reformulation, count in counted_values.most_common():
                print(f'{reformulation}: {count}')

            # print unique list of matched letter inversion
            print('\nStreet reformulated queries:')
            counted_values =  Counter(list(street.values()))
            for reformulation, count in counted_values.most_common():
                print(f'{reformulation}: {count}')
            
            # print unique list of matched letter inversion
            print('\nCounty reformulated queries:')
            counted_values =  Counter(list(county.values()))
            for reformulation, count in counted_values.most_common():
                print(f'{reformulation}: {count}')
            
            # print number of queries return
            print('\nCount of returns per query:')
            counted_values =  Counter(list(geo_N.values()))
            for occurence, count in counted_values.most_common():
                print(f'{occurence}: {count}')
            print('\n')
    # complete progress bar
    progress_bar(progress_bar_fpath)

# END SCRIPT