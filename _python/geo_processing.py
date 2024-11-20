# Geocoding US Apprehension at the US SouthWest Border (FY10-22)
# Source: Border patrol
# Author: Fabien Cottier, CIESIN, Climate School, Columbia


# import libraries
import os
import sys
from contextlib import redirect_stdout
import time
import json
import re
import numpy as np
import pandas as pd
import geopandas as gpd
#from geopy.geocoders import GoogleV3
from geopy.geocoders import Nominatim



## file paths

# input data
scratch = sys.argv[5]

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

# Filter results based on 'class' or 'type' in OpenStreetMap data
# see also: https://nominatim.org/release-docs/latest/customize/Importance/
# def filter_geo(geo):
#     filtered_results = [
#         loc for loc in geo if loc.raw.get('addresstype') in {'city', 'village', 'town', 'administrative', 'hamlet'}
#         # alt: quarter, neighbourhood, isolated_dwelling
#         # https://wiki.openstreetmap.org/wiki/Key:place (see populated settlements)
#         # not sure what to do: 'residential'
#     ]
#     if len(filtered_results) == 0:
#         return None
#     else:
#         return filtered_results

# Filter results based on 'class' or 'type' in OpenStreetMap data
# see also: https://nominatim.org/release-docs/latest/customize/Importance/
def filter_geo_city(geo):
    # remove 'municipalities' from results will be catched with the county search
    filtered_res = [loc for loc in geo if not re.search('municipio',loc.raw['name'], re.IGNORECASE)]
    # keep only relevant places
    places = {'city', 'village', 'town', 'hamlet'}
    filtered_res = [loc for loc in filtered_res if loc.raw['addresstype'] in places]
        # alt: cty_block, plot,  isolated_dwelling, farm, allotment (too small)
        # https://wiki.openstreetmap.org/wiki/Key:place (see populated settlements)
    if len(filtered_res) == 0:
        return None
    elif len(filtered_res) == 1:
        filtered_res[0].raw['probs'] = 1
        return filtered_res
    else:
        filtered_res = sorted(filtered_res, key=lambda x: x.raw['importance'], reverse=True)
        importance = np.array([loc.raw['importance'] for loc in filtered_res])
        probs = importance/np.sum(importance)
        for i, d in enumerate(filtered_res):
            d.raw['probs'] = probs[i]
        return filtered_res

def filter_geo_street(geo):
    # keep only relevant places // only urban areas
    places = {'borough', 'quarter' , 'suburb', 'neighbourhood'}
    filtered_res = [loc for loc in geo if loc.raw['addresstype'] in places]
        # alt: cty_block, plot,  isolated_dwelling, farm, allotment (too small)
        # https://wiki.openstreetmap.org/wiki/Key:place (see populated settlements)
    if len(filtered_res) == 0:
        return None
    elif len(filtered_res) == 1:
        filtered_res[0].raw['probs'] = 1
        return filtered_res
    else:
        filtered_res = sorted(filtered_res, key=lambda x: x.raw['importance'], reverse=True)
        importance = np.array([loc.raw['importance'] for loc in filtered_res])
        probs = importance/np.sum(importance)
        for i, d in enumerate(filtered_res):
            d.raw['probs'] = probs[i]
        return filtered_res

# same for county level # assume only one and take first
def filter_geo_county(geo):
    # filter on county address or if name contain municipio
    filtered_res = [loc for loc in geo if loc.raw['addresstype'] == 'county' or re.search('municipio',loc.raw['name'], re.IGNORECASE)]
    if len(filtered_res) == 0:
        return None
    else:
        filtered_res[0].raw['probs'] = 1
        return filtered_res[0:1]

# same for state level # assume only one and take first
def filter_geo_state(geo):
    filtered_res = [loc for loc in geo if loc.raw['addresstype'] == 'state']
    if len(filtered_res) == 0:
        return None
    else:
        filtered_res[0].raw['probs'] = 1
        return filtered_res[0:1]

def random_choice(geo):
    if (len(geo) == 1):
        return geo[0]
    else:
        geo = geo[np.random.choice(list(range(len(geo))), p=[x[2] for x in geo])]
        return geo

# geocoder
def geocoder(geolocator, query, dict_loc, dict_missing, iso2c_code, admin_level = "city", admin_missing = False, max_attempt = 3):
    """
    Handle geocoding query, including check if duplicated requests
    """
    
    # declare global variables
    global cached_dict
    global geocoder_failure
    global exception
    global county
    global street
    global language
    global savedGeocodes_osm
    global savedGeocodesAdmin_osm
    global savedMissing_osm
    global matched_string
    global idx
    global eff_idx
    global geo_N

    # print message parameters
    # Define message based on admin level
    msg = f' (admin 1)' if admin_level == 'state' else ' (city, but no admin)' if admin_missing else ''

    # check if query is none
    if pd.isna(query):
        if admin_level == 'state':
            print('ignored - no admin1 provided')
        return None
    
    # check if query already submitted 
    if query in dict_loc.keys():
        print(f'cached{msg}\n')
        cached_dict['cached'] += 1
        geo_N[query] = len(dict_loc[query])
        return dict_loc[query]
        #geo = dict_loc[query]
        #if len(geo)==1:
        #    return geo[0]
        #else:
        #    return np.random.choice(geo, p=[x.raw['probs'] for x in geo])
        
    # check if query already submitted, but no location found
    if query in dict_missing.keys():
        if admin_level == "city" and admin_missing == False:
            print("cached - not geolocated at city/municipal level, trying state level")
            data.at[idx, 'notLocatedCity'] = 1
        elif admin_level == "city" and admin_missing == True:
            data.at[idx, 'notLocatedCityOnly'] = 1
            print("cached - not geolocated at city/municipal level (no admin 1)")
        else:
            data.at[idx, 'notLocatedAdmin'] = 1
            print("cached - not geolocated at state level")
        cached_dict['cachedMissing'] += 1
        return None 
    
    # submit geocoding query
    for attempt in range(1, max_attempt + 1):
        try: 
            geo = geolocator.geocode(json.loads(query), country_codes = iso2c_code, exactly_one = False, addressdetails = True)

            # filter results based on Open Street Map data
            if geo is not None:
                if admin_level == "city":
                    geo = filter_geo_city(geo)
                    if geo and len(geo) > 1:
                        cntyList = [item.raw['address']['county'] if 'county' in item.raw['address'] else None for item in geo]
                        if cntyList.count(cntyList[0]) == len(cntyList):
                            county[query] = "multiple cities, same county"
                else:
                    geo = filter_geo_state(geo)
                    #geo = geo[0]
            time.sleep(1)

            # if unsuccessful but admin present and city level, try alternative approaches
            # using county query
            if geo == None and admin_level == "city":
                print("Switching to county query...")
                item_dict = json.loads(query)
                item_dict = {key if key != 'city' else 'county': value for key, value in item_dict.items()}
                geo = geolocator.geocode(item_dict, country_codes = iso2c_code, exactly_one = False, addressdetails = True)
                time.sleep(1)
                if geo is not None: 
                    geo = filter_geo_county(geo)
                    if geo is not None:
                        county[query] = "county query"
                
                # if no result, try inverting letters for phonetic confusion
                if geo is None and admin_missing == False:
                    print("trying inverting phonetically closed letters...")
                    item_dict_lan = json.loads(query)
                    # Define phonetic replacements
                    replacements = {
                        'S' : 'Z', 'Z' : 'S',
                        'S' : 'C', 'C' : 'S',
                        'Y' : 'LL', 'LL' : 'Y',
                        'B' : 'V', 'V' : 'B',
                        'J' : 'G', 'G' : 'J',
                        'Y' : 'I', 'I' : 'Y',
                    }
                    # Iterate through replacements
                    for original, replacement in replacements.items():
                        if re.search(original, item_dict_lan['city'], re.IGNORECASE) and geo is None:
                            item_dict_tmp = item_dict_lan.copy()
                            item_dict_tmp['city'] = re.sub(original, replacement, item_dict_tmp['city'], flags=re.IGNORECASE)
                            geo = geolocator.geocode(item_dict_tmp, country_codes=iso2c_code,  exactly_one = False, addressdetails = True)
                            time.sleep(1)
                            if geo is not None:
                                geo = filter_geo_city(geo)
                                if geo is not None:
                                    language[query] = f"{original} to {replacement}"
                                    cntyList = [item.raw['address']['county'] if 'county' in item.raw['address'] else None for item in geo]
                                    if cntyList.count(cntyList[0]) == len(cntyList):
                                        county[query] = "multiple cities, same county"
                                    break
                
                # # using street query    
                # if geo is None and admin_missing == False:
                #     # try street
                #     print("trying street level...")
                #     item_dict_st = json.loads(query)
                #     item_dict_st = {key if key != 'city' else 'street': value for key, value in item_dict_st.items()}
                #     geo = geolocator.geocode(item_dict_st, country_codes = iso2c_code, exactly_one = False, addressdetails = True)
                #     time.sleep(1)
                #     if geo is not None:
                #         if len(geo) == 1:
                #             geo = geo[0:1]
                #             geo[0].raw['probs'] = 1
                #             street[query] = "Unique result" 
                #         else: # if multiple results, take only if same county
                #             cntyList = [item.raw['address']['county'] for item in geo if 'county' in item.raw['address'].keys()]
                #             if len(cntyList) > 0:
                #                 if cntyList.count(cntyList[0]) == len(cntyList):
                #                     geo = geo[0:1]
                #                     geo[0].raw['probs'] = 1
                #                     street[query] = "multiple results, same county" 
                #                 else:
                #                     geo = None
                #             else:
                #                 geo = None

                # using street query    
                # note: this query uses the city tag AND NOT the street, but filter for neighborhood, etc
                if geo is None and admin_missing == False:
                    # try street
                    print("trying street level...")
                    item_dict_st = json.loads(query)
                    geo = geolocator.geocode(item_dict_st, country_codes = iso2c_code, exactly_one = False, addressdetails = True)
                    time.sleep(1)
                    if geo is not None:
                        geo = filter_geo_street(geo)
                        if geo and len(geo) == 1:
                            street[query] = "Unique result" 
                        if geo and len(geo) > 1:
                            street[query] = "multiple results" 
                            cntyList = [item.raw['address']['county'] if 'county' in item.raw['address'] else None for item in geo]
                            if cntyList.count(cntyList[0]) == len(cntyList):
                                county[query] = "multiple cities, same county"
            
            # Successful geocoding
            if geo:
                #print(len(geo))
                #list_geo = [json.dumps(item.raw) for item in geo]
                #print("\n".join(list_geo))
                print(f'not cached - geocoded {msg}\n')
                cached_dict['notCached'] += 1
                geo = [
                    # return latitude, longitude, probability (based on normalized weights), osm address type, osm type, osm id
                    [x.point.latitude, x.point.longitude, x.raw['probs'], x.raw["addresstype"], x.raw['osm_type'], x.raw['osm_id']] for x in geo
                ]
                geo_N[query] = len(geo)
                if admin_level == "city" and admin_missing == False:
                    savedGeocodes_osm[query] = geo
                    matched_string[query] = 'city'
                elif admin_level == "city" and admin_missing == True:
                    savedGeocodes_osm[query] = geo
                    matched_string[query] = 'city, no state'
                else:
                    savedGeocodesAdmin_osm[query] = geo
                    matched_string[query] = 'state'
                return geo
            
            # Unsuccessful geocoding
            savedMissing_osm[query] = None
            if admin_level == "city" and admin_missing == False:
                print("not cached - not geolocated at city/municipal level, trying state level")
                data.at[idx, 'notLocatedCity'] = 1
            elif admin_level == "city" and admin_missing == True:
                data.at[idx, 'notLocatedCityOnly'] = 1
                print("not cached - not geolocated at city/municipal level (no admin 1)")
            else:
                data.at[idx, 'notLocatedAdmin'] = 1
                print("not cached - not geolocated at admin 1 level")
            return None
        
        # geocoder error
        except Exception as e:
            if attempt == max_attempt:
                geocoder_failure = 1
                exception[query] = f"Geocoding error (#{eff_idx}): {e}"
                print(f'geocoder failure {msg}, aborting...\n')
                return None
            else:
                print('geocoder error, retrying')
            time.sleep(1)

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

def progress_bar(progress, total, file_path, last_progress, iter, maxIter):
    # Calculate the percentage completed
    percent_complete = (progress / total) * 100
    if abs(percent_complete - last_progress) >= 0.1:  # If progress changed by 0.1%
        bar_length = 50
        filled_length = int(bar_length * percent_complete // 100)
        bar = '=' * filled_length + '-' * (bar_length - filled_length)
        # Write progress to file every 0.1%
        with open(file_path, 'w') as f:
            f.write(f'Geocoding progress:\r[{bar}] {percent_complete:.1f}% (slice {iter}/{maxIter})')
            f.write('\n')
            last_progress = percent_complete
    return last_progress

def flush_std(index, file):
    if ((index+1) % 1000) == 0:
        file.flush() # flush



# launch geocoding script
if __name__ == "__main__":
   
    # command arguments
    iter = int(sys.argv[1])
    maxIter = int(sys.argv[2])
    chunk_size = int(sys.argv[3])
    N_row = int(sys.argv[4])

    # load gelocation dictionaries
    savedGeocodes_osm, savedGeocodesAdmin_osm, savedMissing_osm, matched_string = load_cached_dicts()

    # load cached dictionaries
    time_dict, cached_dict, exception, county, street, language, geo_N = load_log_dicts()

    # load input data to geocode
    data = pd.read_csv(os.path.join(scratch, f'_tmp/extract_{iter}.csv'))

    # start geocoder
    geolocator = Nominatim(user_agent="CBP_geocode")

    #geocoding loop
    last_progress = 0.0 # for progress bar
    with open(outFile, 'a') as f:
        with redirect_stdout(f):
            for idx , row in data.iterrows():

                eff_idx = idx+(iter*chunk_size)
                print(eff_idx)
                geocoder_failure = 0 # crucial: proceed to next row if geocoder fails
                item, second, third = row['osmLoc'], row['osmLoc_noAdmin'], row['osmAdmin']
                print(f'Geocoding query: {item} - {second} - {third}')

                # do not run script if only country provided
                if pd.isna(item) and pd.isna(second) and pd.isna(third):
                    data.at[idx, 'country_only'] = 1
                    print('ignored - Only country provided\n')

                # attempt to geocode: city level
                else:
                    geocodedLocation = geocoder(
                        geolocator = geolocator , query = item,
                        dict_loc = savedGeocodes_osm, dict_missing = savedMissing_osm,
                        iso2c_code = row['iso2c_birth']
                    )

                    if geocoder_failure == 1:
                        data.at[idx,'geocoder_failure'] = 1
                        flush_std(idx, f)
                        continue
                    
                    # if not attempt to geocode: city level (but no state)
                    if geocodedLocation is None:
                        secondaryGeo = geocoder(
                            geolocator = geolocator , query = second,
                            dict_loc = savedGeocodes_osm, dict_missing = savedMissing_osm,
                            iso2c_code = row['iso2c_birth'], admin_missing = True
                        )

                        if geocoder_failure == 1:
                            data['geocoder_failure'] = 1
                            flush_std(idx, f)
                            continue
                        
                        if secondaryGeo is not None:
                            # if multiple results, select randomly 1 based on normalized importance
                            # otherwise, return the unique result
                            secondaryGeo = random_choice(secondaryGeo)
                            data.at[idx, 'lat'] = secondaryGeo[0]
                            data.at[idx, 'lon'] = secondaryGeo[1]
                            data.at[idx, 'noAdmin'] = 1
                            data.at[idx, 'admin_only'] = 0
                            #savedGeocodes_osm[second] = secondaryGeo
                            #matched_string[second] = 'city, no state'

                        # if not attempt to geocode: state level
                        else:
                            thirdGeo = geocoder(
                                geolocator = geolocator , query = third,
                                dict_loc = savedGeocodesAdmin_osm, dict_missing = savedMissing_osm,
                                iso2c_code = row['iso2c_birth'], admin_level = 'state'
                            )

                            if geocoder_failure == 1:
                                data['geocoder_failure'] = 1
                                flush_std(idx, f)
                                continue

                            if thirdGeo is not None:
                                # if multiple results, select randomly 1 based on normalized importance
                                # otherwise, return the unique result
                                thirdGeo = random_choice(thirdGeo)
                                data.at[idx, 'lat'] = thirdGeo[0]
                                data.at[idx, 'lon'] = thirdGeo[1]
                                data.at[idx, 'noAdmin'] = 0
                                data.at[idx, 'admin_only'] = 1
                                #savedGeocodesAdmin_osm[third] = thirdGeo
                                #matched_string[third] = 'state'

                            else:
                                data.at[idx, 'notLocated'] = 1
                                print('not cached - Not geolocated\n')

                    else:
                        # if multiple results, select randomly 1 based on normalized importance
                        # otherwise, return the unique result
                        geocodedLocation = random_choice(geocodedLocation)
                        data.at[idx, 'lat'] = geocodedLocation[0]
                        data.at[idx, 'lon'] = geocodedLocation[1]
                        data.at[idx, 'noAdmin'] = 0
                        data.at[idx, 'admin_only'] = 0
                        #savedGeocodes_osm[item] = geocodedLocation
                        #matched_string[item] = 'city'
                
                # update progress bar if required 
                last_progress = progress_bar(eff_idx+1, N_row, progress_bar_fpath, last_progress, iter, maxIter)
                # flush printout to standout file
                flush_std(idx, f)

    # export data file
    data.to_csv(os.path.join(scratch, f'_tmp/geo_extract_{iter}.csv'), index = False)

    # save geo dictionaries
    json.dump(savedGeocodes_osm, open(inCachedLocOSM,'w'))
    json.dump(savedGeocodesAdmin_osm, open(inCachedAdminOSM,'w'))
    json.dump(savedMissing_osm, open(inCachedMissingOSM,'w'))
    json.dump(matched_string, open(matchedStringOSM_fPath,'w'))

    # save geocoding logs
    json.dump(time_dict, open(time_dict_fPath,'w'))
    json.dump(cached_dict, open(cached_dict_fPath,'w'))
    json.dump(county, open(county_fPath,'w'))
    json.dump(street, open(street_fPath,'w'))
    json.dump(exception, open(exception_fPath,'w'))
    json.dump(language, open(language_fPath,'w'))
    json.dump(geo_N, open(geo_N_fPath,'w'))

# END SCRIPT