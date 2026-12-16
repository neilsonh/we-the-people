CENSUS_PROFILE = "https://api.census.gov/data/{year}/acs/acs5/profile"
CENSUS_PROFILE_VARIABLES = CENSUS_PROFILE + "/variables.json"
TIGERWEB_LEGISLATIVE = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer"
TIGERWEB_LAYERS = TIGERWEB_LEGISLATIVE + "?f=json"
TIGERWEB_DISTRICTS = (
    TIGERWEB_LEGISLATIVE + "/{layer}/query?where=STATE%3D%27{fips}%27&outFields=STATE,CD{congress},NAME"
    "&outSR=4326&maxAllowableOffset=0.0002&geometryPrecision=6&f=geojson"
)
