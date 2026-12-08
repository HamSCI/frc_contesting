#!/usr/bin/env python3
"""
Build static/vendor/sections/arrl_rac_sections.json: the 85 ARRL/RAC
sections that are the ARRL November Sweepstakes multipliers, as one
GeoJSON feature per section (used by the States tab, static/js/states.js).

This is a one-off developer tool: it needs the internet and geopandas.  The
dashboard itself only reads the generated, git-tracked JSON file (offline
first, FR-OFF-05).

Sources
  * ARRL section definitions (county lists for the split states):
    https://www.arrl.org/section-boundaries  (fetched 2026-11-18)
  * RAC Ontario sections: ARRL news "RAC announces new Ontario section
    boundaries" (2012), with Hamilton and Niagara moved ONS -> GTA (2020)
    and GTA renamed GH, NT/NU/YT combined as TER (RAC, Jan 1 2023).
  * US counties: Census cartographic boundaries cb_2023_us_county_5m.
  * Ontario census divisions (2021): OpenDataSoft georef-canada-census-division.
  * Other Canadian provinces: the vendored Natural Earth states-50m.json.

Usage:  python tools/build_arrl_sections.py [cache_dir]
"""

import json
import os
import sys
import urllib.request

import geopandas as gpd
import pandas as pd
from shapely.geometry import mapping

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "static", "vendor", "sections", "arrl_rac_sections.json")
NE_STATES = os.path.join(ROOT, "static", "vendor", "basemap", "states-50m.json")

COUNTY_URL = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_5m.zip"
ONCD_URL = ("https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/"
            "georef-canada-census-division/exports/geojson?refine=prov_name_en%3AOntario")

SIMPLIFY_DEG = 0.01      # ~1 km; spot locations come from 4/6-char grids anyway
DIGITS = 3               # coordinate rounding in the output

# --- Section names, in the call-area order the States tab shows them ------
SECTIONS = {
    "CT": "Connecticut", "EMA": "Eastern Massachusetts", "ME": "Maine", "NH": "New Hampshire",
    "RI": "Rhode Island", "VT": "Vermont", "WMA": "Western Massachusetts",
    "ENY": "Eastern New York", "NLI": "New York City - Long Island", "NNJ": "Northern New Jersey",
    "NNY": "Northern New York", "SNJ": "Southern New Jersey", "WNY": "Western New York",
    "DE": "Delaware", "EPA": "Eastern Pennsylvania", "MDC": "Maryland - DC", "WPA": "Western Pennsylvania",
    "AL": "Alabama", "GA": "Georgia", "KY": "Kentucky", "NC": "North Carolina", "NFL": "Northern Florida",
    "PR": "Puerto Rico", "SC": "South Carolina", "SFL": "Southern Florida", "TN": "Tennessee",
    "VA": "Virginia", "VI": "US Virgin Islands", "WCF": "West Central Florida",
    "AR": "Arkansas", "LA": "Louisiana", "MS": "Mississippi", "NM": "New Mexico", "NTX": "North Texas",
    "OK": "Oklahoma", "STX": "South Texas", "WTX": "West Texas",
    "EB": "East Bay", "LAX": "Los Angeles", "ORG": "Orange", "PAC": "Pacific", "SB": "Santa Barbara",
    "SCV": "Santa Clara Valley", "SDG": "San Diego", "SF": "San Francisco", "SJV": "San Joaquin Valley",
    "SV": "Sacramento Valley",
    "AK": "Alaska", "AZ": "Arizona", "EWA": "Eastern Washington", "ID": "Idaho", "MT": "Montana",
    "NV": "Nevada", "OR": "Oregon", "UT": "Utah", "WWA": "Western Washington", "WY": "Wyoming",
    "MI": "Michigan", "OH": "Ohio", "WV": "West Virginia",
    "IL": "Illinois", "IN": "Indiana", "WI": "Wisconsin",
    "CO": "Colorado", "IA": "Iowa", "KS": "Kansas", "MN": "Minnesota", "MO": "Missouri",
    "NE": "Nebraska", "ND": "North Dakota", "SD": "South Dakota",
    "AB": "Alberta", "BC": "British Columbia", "GH": "Golden Horseshoe", "MB": "Manitoba",
    "NB": "New Brunswick", "NL": "Newfoundland and Labrador", "NS": "Nova Scotia",
    "ONE": "Ontario East", "ONN": "Ontario North", "ONS": "Ontario South",
    "PE": "Prince Edward Island", "QC": "Québec", "SK": "Saskatchewan", "TER": "Territories (YT, NT, NU)",
}
assert len(SECTIONS) == 85, len(SECTIONS)

# --- Split US states: section -> counties (ARRL section-boundaries page) ----
SPLIT = {
    "PA": {
        "EPA": "Adams, Berks, Bradford, Bucks, Carbon, Chester, Columbia, Cumberland, Dauphin, Delaware, "
               "Juniata, Lackawanna, Lancaster, Lebanon, Lehigh, Luzerne, Lycoming, Monroe, Montgomery, "
               "Montour, Northampton, Northumberland, Perry, Philadelphia, Pike, Schuylkill, Snyder, Sullivan, "
               "Susquehanna, Tioga, Union, Wayne, Wyoming, York",
        "WPA": "Allegheny, Armstrong, Beaver, Bedford, Blair, Butler, Cambria, Cameron, Centre, Clarion, "
               "Clearfield, Clinton, Crawford, Elk, Erie, Fayette, Forest, Franklin, Fulton, Greene, Huntingdon, "
               "Indiana, Jefferson, Lawrence, McKean, Mercer, Mifflin, Potter, Somerset, Venango, Warren, "
               "Washington, Westmoreland",
    },
    "NY": {
        "NNY": "Clinton, Essex, Franklin, Fulton, Hamilton, Jefferson, Lewis, Montgomery, St. Lawrence, Schoharie",
        "WNY": "Allegany, Broome, Cattaraugus, Cayuga, Chautauqua, Chemung, Chenango, Cortland, Delaware, Erie, "
               "Genesee, Herkimer, Livingston, Madison, Monroe, Niagara, Oneida, Onondaga, Ontario, Orleans, "
               "Oswego, Otsego, Schuyler, Seneca, Steuben, Tioga, Tompkins, Wayne, Wyoming, Yates",
        "ENY": "Albany, Columbia, Dutchess, Greene, Orange, Putnam, Rensselaer, Rockland, Saratoga, Schenectady, "
               "Sullivan, Ulster, Warren, Washington, Westchester",
        "NLI": "Bronx, Kings, Nassau, New York, Queens, Richmond, Suffolk",
    },
    "NJ": {
        "SNJ": "Atlantic, Burlington, Camden, Cape May, Cumberland, Gloucester, Mercer, Ocean, Salem",
        "NNJ": "Bergen, Essex, Hudson, Hunterdon, Middlesex, Monmouth, Morris, Passaic, Somerset, Sussex, "
               "Union, Warren",
    },
    "MA": {
        "EMA": "Barnstable, Bristol, Dukes, Essex, Middlesex, Nantucket, Norfolk, Plymouth, Suffolk",
        "WMA": "Berkshire, Franklin, Hampden, Hampshire, Worcester",
    },
    "WA": {
        "EWA": "Adams, Asotin, Benton, Chelan, Columbia, Douglas, Ferry, Franklin, Garfield, Grant, Kittitas, "
               "Klickitat, Lincoln, Okanogan, Pend Oreille, Spokane, Stevens, Walla Walla, Whitman, Yakima",
        "WWA": "Clallam, Clark, Cowlitz, Grays Harbor, Island, Jefferson, King, Kitsap, Lewis, Mason, Pacific, "
               "Pierce, San Juan, Skagit, Skamania, Snohomish, Thurston, Wahkiakum, Whatcom",
    },
    "CA": {
        "EB": "Alameda, Contra Costa, Napa, Solano",
        "SV": "Alpine, Amador, Butte, Colusa, El Dorado, Glenn, Lassen, Modoc, Nevada, Placer, Plumas, "
              "Sacramento, Shasta, Sierra, Siskiyou, Sutter, Tehama, Trinity, Yolo, Yuba",
        "SF": "Del Norte, Humboldt, Lake, Marin, Mendocino, San Francisco, Sonoma",
        "SJV": "Calaveras, Fresno, Kern, Kings, Madera, Mariposa, Merced, Mono, San Joaquin, Stanislaus, "
               "Tulare, Tuolumne",
        "SCV": "Monterey, San Benito, San Mateo, Santa Clara, Santa Cruz",
        "LAX": "Los Angeles",
        "ORG": "Inyo, Orange, Riverside, San Bernardino",
        "SDG": "Imperial, San Diego",
        "SB": "San Luis Obispo, Santa Barbara, Ventura",
    },
    "FL": {
        "NFL": "Alachua, Baker, Bay, Bradford, Calhoun, Citrus, Clay, Columbia, Dixie, Duval, Escambia, Flagler, "
               "Franklin, Gadsden, Gilchrist, Gulf, Hamilton, Hernando, Holmes, Jackson, Jefferson, Lafayette, "
               "Lake, Leon, Levy, Liberty, Madison, Marion, Nassau, Okaloosa, Orange, Putnam, Santa Rosa, "
               "Seminole, St. Johns, Sumter, Suwannee, Taylor, Union, Volusia, Wakulla, Walton, Washington",
        "SFL": "Brevard, Broward, Collier, Glades, Hendry, Indian River, Lee, Martin, Miami-Dade, Monroe, "
               "Okeechobee, Osceola, Palm Beach, St. Lucie",
        "WCF": "Charlotte, DeSoto, Hardee, Highlands, Hillsborough, Manatee, Pasco, Pinellas, Polk, Sarasota",
    },
    "TX": {
        "NTX": "Anderson, Archer, Baylor, Bell, Bosque, Bowie, Brown, Camp, Cass, Cherokee, Clay, Collin, "
               "Comanche, Cooke, Coryell, Dallas, Delta, Denton, Eastland, Ellis, Erath, Falls, Fannin, Franklin, "
               "Freestone, Grayson, Gregg, Hamilton, Harrison, Henderson, Hill, Hood, Hopkins, Hunt, Jack, "
               "Johnson, Kaufman, Lamar, Lampasas, Limestone, McLennan, Marion, Mills, Montague, Morris, "
               "Nacogdoches, Navarro, Palo Pinto, Panola, Parker, Rains, Red River, Rockwall, Rusk, Shelby, "
               "Smith, Somervell, Stephens, Tarrant, Throckmorton, Titus, Upshur, Van Zandt, Wichita, Wilbarger, "
               "Wise, Wood, Young",
        "STX": "Angelina, Aransas, Atascosa, Austin, Bandera, Bastrop, Bee, Bexar, Blanco, Brazoria, Brazos, "
               "Brooks, Burleson, Burnet, Caldwell, Calhoun, Cameron, Chambers, Colorado, Comal, Concho, DeWitt, "
               "Dimmit, Duval, Edwards, Fayette, Fort Bend, Frio, Galveston, Gillespie, Goliad, Gonzales, Grimes, "
               "Guadalupe, Hardin, Harris, Hays, Hidalgo, Houston, Jackson, Jasper, Jefferson, Jim Hogg, "
               "Jim Wells, Karnes, Kendall, Kenedy, Kerr, Kimble, Kinney, Kleberg, La Salle, Lavaca, Lee, Leon, "
               "Liberty, Live Oak, Llano, Madison, Mason, Matagorda, Maverick, McCulloch, McMullen, Medina, "
               "Menard, Milam, Montgomery, Newton, Nueces, Orange, Polk, Real, Refugio, Robertson, Sabine, "
               "San Augustine, San Jacinto, San Patricio, San Saba, Starr, Travis, Trinity, Tyler, Uvalde, "
               "Val Verde, Victoria, Walker, Waller, Washington, Webb, Wharton, Willacy, Williamson, Wilson, "
               "Zapata, Zavala",
        "WTX": "Andrews, Armstrong, Bailey, Borden, Brewster, Briscoe, Callahan, Carson, Castro, Childress, "
               "Cochran, Coke, Coleman, Collingsworth, Cottle, Crane, Crockett, Crosby, Culberson, Dallam, "
               "Dawson, Deaf Smith, Dickens, Donley, Ector, El Paso, Fisher, Floyd, Foard, Gaines, Garza, "
               "Glasscock, Gray, Hale, Hall, Hansford, Hardeman, Hartley, Haskell, Hemphill, Hockley, Howard, "
               "Hudspeth, Hutchinson, Irion, Jeff Davis, Jones, Kent, King, Knox, Lamb, Lipscomb, Loving, "
               "Lubbock, Lynn, Martin, Midland, Mitchell, Moore, Motley, Nolan, Ochiltree, Oldham, Parmer, Pecos, "
               "Potter, Presidio, Randall, Reagan, Reeves, Roberts, Runnels, Schleicher, Scurry, Shackelford, "
               "Sherman, Sterling, Stonewall, Sutton, Swisher, Taylor, Terrell, Terry, Tom Green, Upton, Ward, "
               "Wheeler, Winkler, Yoakum",
    },
}
# Whole states / territories that map to a differently named section.
STATE_SECTION = {"MD": "MDC", "DC": "MDC", "HI": "PAC", "GU": "PAC", "MP": "PAC", "AS": "PAC"}

# --- Ontario: census division -> RAC section ----------------------------
ONTARIO = {
    "ONN": ["Algoma", "Cochrane", "Greater Sudbury / Grand Sudbury", "Kenora", "Manitoulin", "Nipissing",
            "Rainy River", "Sudbury", "Thunder Bay", "Timiskaming"],
    "ONE": ["Renfrew", "Hastings", "Prince Edward", "Haliburton", "Peterborough", "Northumberland",
            "Frontenac", "Lennox and Addington", "Lanark", "Leeds and Grenville", "Ottawa",
            "Prescott and Russell", "Stormont, Dundas and Glengarry"],
    "GH": ["Toronto", "Halton", "Peel", "York", "Durham", "Hamilton", "Niagara"],
    # "the remainder of Southwestern Ontario".  Muskoka and Kawartha Lakes are
    # not named by RAC; both lie between ONS's Parry Sound/Simcoe and ONE, and
    # are assigned to ONS here.
    "ONS": ["Parry Sound", "Simcoe", "Grey", "Bruce", "Dufferin", "Wellington", "Muskoka", "Kawartha Lakes",
            "Waterloo", "Brant", "Haldimand-Norfolk", "Oxford", "Perth", "Huron", "Middlesex", "Elgin",
            "Lambton", "Chatham-Kent", "Essex"],
}
CANADA = {"AB": "AB", "BC": "BC", "MB": "MB", "NB": "NB", "NL": "NL", "NS": "NS", "PE": "PE",
          "QC": "QC", "SK": "SK", "YT": "TER", "NT": "TER", "NU": "TER"}


def fetch(url, path):
    if not os.path.exists(path):
        print(f"downloading {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
            f.write(r.read())
    return path


def norm(name):
    return name.replace("St ", "St. ").replace(".", "").replace("-", " ").lower().strip()


def us_sections(cache):
    counties = gpd.read_file("zip://" + fetch(COUNTY_URL, os.path.join(cache, "cb_2023_us_county_5m.zip")))
    counties = counties.to_crs(4326)
    lookup = {}
    for st, secs in SPLIT.items():
        for sec, names in secs.items():
            for n in names.split(","):
                key = (st, norm(n))
                assert key not in lookup, f"{key} listed twice"
                lookup[key] = sec

    def section(row):
        st = row.STUSPS
        if st in SPLIT:
            sec = lookup.get((st, norm(row.NAME)))
            if sec is None:
                raise SystemExit(f"county not in any section: {row.NAME}, {st}")
            return sec
        return STATE_SECTION.get(st, st)

    counties["sec"] = counties.apply(section, axis=1)
    used = {(r.STUSPS, norm(r.NAME)) for r in counties.itertuples() if r.STUSPS in SPLIT}
    unused = set(lookup) - used
    assert not unused, f"listed counties not found in the Census file: {sorted(unused)}"
    return counties[["sec", "geometry"]]


def canada_sections(cache):
    ne = gpd.read_file(NE_STATES)
    ne = ne[(ne.adm0_a3 == "CAN") & (ne.postal != "ON")].copy()
    ne["sec"] = ne.postal.map(CANADA)
    assert ne.sec.notna().all(), ne[ne.sec.isna()].postal.tolist()

    path = fetch(ONCD_URL, os.path.join(cache, "ontario_cd_2021.geojson"))
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)["features"]
    oncd = gpd.GeoDataFrame.from_features(raw, crs=4326)
    name = pd.Series([", ".join(f["properties"]["cd_name_en"]) for f in raw])
    by_name = {n: sec for sec, ns in ONTARIO.items() for n in ns}
    oncd["sec"] = name.map(by_name)
    missing = name[oncd.sec.isna()].tolist()
    assert not missing, f"Ontario census divisions with no section: {missing}"
    assert set(by_name) == set(name), set(by_name) ^ set(name)
    return pd.concat([ne[["sec", "geometry"]], oncd[["sec", "geometry"]]], ignore_index=True)


def rounded(geom):
    def r(c):
        return [round(c[0], DIGITS), round(c[1], DIGITS)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    m = mapping(geom)
    return {"type": m["type"], "coordinates": r(m["coordinates"])}


def main():
    cache = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "tools", ".cache")
    os.makedirs(cache, exist_ok=True)
    allsec = pd.concat([us_sections(cache), canada_sections(cache)], ignore_index=True)
    allsec = gpd.GeoDataFrame(allsec, geometry="geometry", crs=4326)
    allsec["geometry"] = allsec.geometry.make_valid()
    dissolved = allsec.dissolve(by="sec")
    got = set(dissolved.index)
    assert got == set(SECTIONS), f"missing {set(SECTIONS) - got}, extra {got - set(SECTIONS)}"

    feats = []
    for sec in SECTIONS:
        g = dissolved.loc[sec, "geometry"].simplify(SIMPLIFY_DEG, preserve_topology=True)
        feats.append({"type": "Feature", "properties": {"sec": sec, "name": SECTIONS[sec]},
                      "geometry": rounded(g)})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection",
                   "source": "tools/build_arrl_sections.py (ARRL section-boundaries, RAC 2023, "
                             "Census cb_2023 counties, StatCan 2021 census divisions, Natural Earth)",
                   "features": feats}, f, separators=(",", ":"), ensure_ascii=False)
    print(f"wrote {OUT}: {len(feats)} sections, {os.path.getsize(OUT) / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
