TIGERWEB_LEGISLATIVE = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer"
TIGERWEB_LAYERS = TIGERWEB_LEGISLATIVE + "?f=json"
TIGERWEB_LAYER = TIGERWEB_LEGISLATIVE + "/{layer}?f=json"
TIGERWEB_STATE_DISTRICTS = (
    TIGERWEB_LEGISLATIVE + "/{layer}/query?where=STATE%3D%27{fips}%27&outFields=STATE,{field},BASENAME,NAME"
    "&outSR=4326&maxAllowableOffset=0.0002&geometryPrecision=6&f=geojson"
)
