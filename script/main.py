import marimo

__generated_with = "0.25.2"
app = marimo.App()


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # GIS-Based Land Suitability Assessment for *Capsicum annuum L.* in Styria
    This analysis aims to adapt and implement the GIS-AHP-based land suitability assessment approach proposed by Otieno et al. (2023) to identify areas in Styria, Austria, that are potentially suitable for the cultivation of *Capsicum annuum L.* (pepper).\
    The analysis combines spatial data on climate, soil properties, elevation, and slope. These criteria are reclassified according to their suitability for pepper cultivation and integrated using a weighted overlay approach based on the Analytic Hierarchy Process (AHP).\
    The methodology is adapted to the available datasets and regional conditions of Styria rather than being an exact reproduction of the original study.
    ### Reference

    Otieno, M. A., Gitari, H. I., Maitra, S., & Nungula, E. Z. (2023). GIS-AHP Technique Land Suitability Assessment for Capsicum (*Capsicum annuum L.*) Production. *International Journal of Bioresources Science*.\
    [https://doi.org/10.30954/2347-9655.01.2023.3](https://doi.org/10.30954/2347-9655.01.2023.3)
    """)
    return


@app.cell
def _():
    #Import nessesarry libraries. 
    import geopandas as gpd
    from pathlib import Path 
    import xarray as xr 
    import rioxarray as rx
    import rasterio 
    from rasterio.enums import Resampling
    from rasterio import features
    import matplotlib.pyplot as plt
    import numpy as np 


    return Path, Resampling, gpd, np, plt, rasterio, rx, xr


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. Data Import

    First, all input datasets required for the analysis are loaded using Python libraries suitable for their respective file formats.

    | Dataset | File format | Python library |
    |---|---|---|
    | Climate data | NetCDF (`.nc`) | xarray |
    | Soil data | Shapefile (`.shp`) | GeoPandas |
    | Area of Interest (AOI) | Shapefile (`.shp`) | GeoPandas |
    | Digital Elevation Model (DEM) | GeoTIFF (`.tif`) | rioxarray |

    The slope layer is not imported separately. It will be derived from the DEM during the data preparation stage.
    """)
    return


@app.cell
def _(Path, gpd, rx, xr):
    # Import all climatedata per year into a dictionary.
    data_path = Path("../data/Klimadaten_MRZ-OKT")
    nc_files = sorted(data_path.glob("*.nc"))

    # Save climatedata as xarray for further analsis and manipulation
    year = 2020
    climate_data = {}
    for i in range(len(nc_files)):
        climate_data[year]= xr.open_dataset(nc_files[i])
        year = year + 1

    # Import Soil and AOI.
    aoi = gpd.read_file("../data/SteiermarkGrenze.shp")
    soil = gpd.read_file("../data/boka_1km_2024.shp")

    # Import DEM
    dem = rx.open_rasterio("../data/DGM.tif")
    return aoi, climate_data, dem, soil


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Initial Data Inspection

    Before proceeding with the analysis, we briefly inspect the imported datasets to verify that they have been loaded correctly.\
    The following four cells display an overview of the climate data, soil data, Area of Interest (AOI), and Digital Elevation Model (DEM).\
    These inspection steps are optional and can be skipped if you are only interested in the subsequent analysis.
    """)
    return


@app.cell
def _(climate_data):
    print("Climate data")
    climate_data[2026]
    # Perfekt. We have time = 8 (March - Oktober), with lat lot and x y coordinates and our 2 variables RP (percipitaiton) in kg/m² and mean temperautre (TM24) in °C, aggrigated per month.
    return


@app.cell
def _(soil):
    print("Soil data")
    soil.head()
    return


@app.cell
def _(aoi):
    print("AOI")
    aoi.head()
    return


@app.cell
def _(dem):
    print("DEM")
    dem
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Coordinate Reference System (CRS) Check

    Before performing spatial operations, we need to check the Coordinate Reference System (CRS) of each dataset.\
    All datasets must use a common CRS to ensure that their spatial locations align correctly during the subsequent analysis.\
    The climate data use EPSG:3416, the soil data EPSG:3035, while the DEM and AOI use EPSG:31287.
    """)
    return


@app.cell
def _(aoi, dem, soil):
    # As it can be seen above in "Attributes", the Climate Data is in the CRS: 3416
    print("Climate Data: EPSG:3416")
    print("DEM CRS:     ",dem.rio.crs)
    print("Soil Data:   ", soil.crs)
    print("AOI:         ", aoi.crs)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Data Preparation and CRS Transformation

    Since the input datasets use different Coordinate Reference Systems (CRSs), they must be transformed into a common CRS before they can be combined in the spatial analysis.\
    The target CRS for this project is **EPSG:31287** (MGI / Austria Lambert).\
    The following steps are performed:

    1. **Soil data:** The soil dataset is reprojected from EPSG:3035 to EPSG:31287.
    2. **Climate data:** The monthly climate data cover the period from March to October for each year from 2020 to 2026.
       - Temperature (`TM24`): The mean temperature over the eight months is calculated for each year.
       - Precipitation (`RR`): The precipitation values are summed over the eight months and multiplied by 12/8 to estimate annual precipitation.

    3. **Multi-year aggregation:** The resulting annual temperature and precipitation values are averaged across the seven-year period (2020–2026).

    4. **Climate reprojection:** The climate dataset is assigned its original CRS (EPSG:3416) and subsequently reprojected to EPSG:31287.

    This results in climate and soil datasets using the same target CRS as the DEM and AOI.\
    *Note: Annual precipitation is estimated by extrapolating the March–October total to twelve months. It is therefore an approximation rather than an observed annual total.*
    """)
    return


@app.cell
def _(climate_data, soil, xr):
    # Change to CRS 31287
    soil_31287 = soil.to_crs("EPSG:31287")

    # For the climate data, we have to calculate the mean temperature and percipitation during the vegetation period.
    yearly = {}
    for index in range(2020, 2027):
        yearly[index] = xr.Dataset({
            "TM24": climate_data[index]["TM24"].mean(dim="time"),
            "RR": climate_data[index]["RR"].sum(dim="time") * (12/8)
        })

    # Merge the mean temp and sum percipitation per year into one value.
    climate_merge = xr.concat( [yearly[index] for index in range(2020, 2027)],
    dim = "year")

    # Calculate the mean temp and annual percipitatoion for the vegetation period over the 7 years.
    yearly_climate = climate_merge.mean(dim="year")
    # Check projection
    print(yearly_climate.rio.crs)

    # CRS informatin was lost due to data manipulation. But we know, the CRS is supossed to be EPSG:3416
    yearly_climate = yearly_climate.rio.write_crs("EPSG:3416")
    # Now we can reproject it to the desired EPSG:31287
    climate = yearly_climate.rio.reproject("EPSG:31287")
    print(climate.rio.crs)
    return climate, soil_31287


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Clipping to the Area of Interest (AOI)

    To restrict the analysis to Styria, the climate and soil datasets are clipped to the boundaries of the AOI.\
    The DEM already covers the study area and therefore does not require additional clipping. (This can take some time)
    """)
    return


@app.cell
def _(aoi, climate, soil_31287):
    #Clip climate data
    styria_climate = climate.rio.clip(aoi.geometry, crs = aoi.crs)
    #Clip soil data
    styria_soil = soil_31287.clip(aoi.geometry)

    # DEM is already in the extent.
    return styria_climate, styria_soil


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Optional Data Visualization

    The following three cells visualize the clipped temperature, precipitation, and soil data within the study area.\
    The AOI boundary is added for spatial reference. These visualizations are optional and can be skipped.
    """)
    return


@app.cell
def _(aoi, plt, styria_climate):
    #Temperature
    fig_temp, ax_temp = plt.subplots(figsize=(10, 10))

    styria_climate["TM24"].plot(ax=ax_temp)
    aoi.plot(ax=ax_temp, facecolor="none", edgecolor="red")

    plt.show()
    return


@app.cell
def _(aoi, plt, styria_climate):
    #Percipitation
    fig_percip, ax_percip = plt.subplots(figsize=(10, 10))

    styria_climate["RR"].plot(ax=ax_percip)
    aoi.plot(ax=ax_percip, facecolor="none", edgecolor="red")

    plt.show()
    return


@app.cell
def _(aoi, plt, styria_soil):
    #Soil
    fig_Soil, ax_soil = plt.subplots(figsize=(10, 10))

    styria_soil.plot(ax=ax_soil)
    aoi.plot(ax=ax_soil, facecolor="none", edgecolor="red")

    plt.show()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Common Raster Grid and Soil Rasterization

    To combine all criteria in the suitability analysis, they must share the same raster grid, including spatial resolution, extent, and alignment.\
    The climate data serve as the reference grid at a resolution of 1 km. The DEM is resampled to match this grid, while the soil attributes are converted from vector polygons into raster layers.\
    The slope is subsequently derived from the resampled DEM.
    """)
    return


@app.cell
def _(Resampling, aoi, dem, np, rasterio, rx, styria_climate, styria_soil, xr):
    #Export Climate data as two raster data. Temp and percipitation
    import xrspatial.slope as slope
    import profile
    styria_climate["RR"].rio.to_raster("../Data/processed/styria_precip_1km.tif")
    styria_climate["TM24"].rio.to_raster("../Data/processed/styria_temp_1km.tif")

    # Now, we have to define a common grid for all our data to make sure, that the pixels from different datasources overlap and have the same spatial resolution.
    # Because percip and temp raster are already in the same raster grid with 1km resolution, we will use the temp-raster as a reference raster for the other datasources.
    styria_temp_1km = rx.open_rasterio("../Data/processed/styria_temp_1km.tif")

    # Changing the spatial resolution to 1km and alinge the raster with the temp-raster.
    styria_dem_1km = dem.rio.reproject_match(styria_temp_1km, resampling= Resampling.average)
    styria_dem_1km = styria_dem_1km.where(styria_dem_1km != styria_dem_1km.rio.nodata)
    # The slope data is calculated based on the dem data.
    styria_dem_1km = styria_dem_1km.squeeze("band", drop=True)
    styria_slope_1km = slope(agg=styria_dem_1km,name="styria_slope_1km",method="planar",boundary="nan")
    # Convert slope into %
    styria_slope_1km = np.tan(np.deg2rad(styria_slope_1km)) * 100

    # Export new 1km dem and slope raster data.
    styria_slope_1km.rio.to_raster("../Data/processed/styria_slope_1km.tif")
    styria_dem_1km.rio.to_raster("../Data/processed/styria_dem_1km.tif")

    # Convert the .shp soil layer to 1km raster layers based on the temp-raster grid.
    # We are only interested in the attriutes drainage, soil texture and ph.
    ph_1km = rasterio.features.rasterize(shapes = zip(styria_soil.geometry, styria_soil["ph"]),
                                                           out_shape = (styria_temp_1km.rio.height, styria_temp_1km.rio.width), transform = styria_temp_1km.rio.transform(), 
                                                           fill = np.nan, nodata = np.nan,all_touched = False, dtype = "float32")

    # For drainage, we will combine the drainage categories 0-9 into 3 based on the literature.
    drainage_mapping = {
        0: 3, 1: 3, 2: 3, 3: 3,  # Poorly drained
        4: 2, 5: 2, 6: 2,        # Imperfectly drained
        7: 1, 8: 1, 9: 1}        # Well drained
    # Add new coloum.
    styria_soil["drainage_class"] = styria_soil["durchl"].map(drainage_mapping)
    drainage_1km = rasterio.features.rasterize(shapes = zip(styria_soil.geometry, styria_soil["drainage_class"]),
                                                           out_shape = (styria_temp_1km.rio.height, styria_temp_1km.rio.width), transform = styria_temp_1km.rio.transform(), 
                                                           fill = np.nan, nodata = np.nan,all_touched = False, dtype = "float32")


    # Soil Texture data is only avaible as str. Rasterio cannot save strings--> convert strings into numerical code.
    print(styria_soil["l_bodenart"].unique())
    # As it can be seen, we have 13 categories for soil texture. We will combine them into 4 types on a numerical code (same as the paper)
    # 1 = Loamy (Lehm, schluffiger Lehm, sandiger Lehm, lehmiger Schluff, Schluff); 2 = Clayey (lehmiger Ton, toniger Sand, lehmiger Sand) 
    # 3 = Extremely sandy = (Sand, schluffiger Sand, sandiger Schluff); 4 = Very clayey (Ton)
    texture_mapping = {"Lehm": 1, "schluffiger Lehm": 1, "sandiger Lehm": 1, "Schluff":1, "lehmiger Schluff": 1,
                                        "lehmiger Ton": 2, "toniger Sand":2, "lehmiger Sand":2,
                                        "Sand":3, "schluffiger Sand": 3, "sandiger Schluff":3,
                                        "Ton": 4}
    # Add new coloum with the texture_class to the .shp file
    styria_soil["texture_class"] = styria_soil["l_bodenart"].map(texture_mapping)
    # Convert .shp file to raster data.
    texture_1km = rasterio.features.rasterize(shapes = zip(styria_soil.geometry, styria_soil["texture_class"]),
                                                           out_shape = (styria_temp_1km.rio.height, styria_temp_1km.rio.width), transform = styria_temp_1km.rio.transform(), 
                                                           fill = np.nan, nodata = np.nan, all_touched = False, dtype = "float32")


    # Convert ndarray to GeoTIFF
    styria_drainage_1km = xr.DataArray(data = drainage_1km, dims = ("y", "x"), coords = { "y": styria_temp_1km.y, "x":styria_temp_1km.x}, attrs = dict(description = "drainage"))
    styria_ph_1km = xr.DataArray(data = ph_1km, dims = ("y", "x"), coords = { "y": styria_temp_1km.y, "x":styria_temp_1km.x}, attrs = dict(description = "pH"))
    styria_texture_1km = xr.DataArray(data = texture_1km, dims = ("y", "x"), coords = { "y": styria_temp_1km.y, "x":styria_temp_1km.x}, attrs = dict(description = "soil texture"))
    # Give back CRS
    styria_drainage_1km = styria_drainage_1km.rio.write_crs("EPSG:31287")
    styria_ph_1km = styria_ph_1km.rio.write_crs("EPSG:31287")
    styria_texture_1km = styria_texture_1km.rio.write_crs("EPSG:31287")
    #Cut to AOI
    styria_drainage_1km = styria_drainage_1km.rio.clip(aoi.geometry, crs = aoi.crs)
    styria_ph_1km = styria_ph_1km.rio.clip(aoi.geometry, crs = aoi.crs)
    styria_texture_1km = styria_texture_1km.rio.clip(aoi.geometry, crs = aoi.crs)
    #Export
    styria_drainage_1km.rio.to_raster("../Data/processed/styria_drainage_1km.tif")
    styria_ph_1km.rio.to_raster("../Data/processed/styria_ph_1km.tif")
    styria_texture_1km.rio.to_raster("../Data/processed/styria_texture_1km.tif")
    return (
        styria_dem_1km,
        styria_drainage_1km,
        styria_ph_1km,
        styria_slope_1km,
        styria_temp_1km,
        styria_texture_1km,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Reclassification of Suitability Criteria

    Each input criterion is reclassified into three suitability classes. A score of **1 represents the highest suitability**, while **3 represents the lowest suitability**.

    The following thresholds are applied:

    | Criterion | Unit / Category | Class 1 | Class 2 | Class 3 |
    |---|---|---|---|---|
    | Elevation (DEM) | m | ≤ 2,000 | > 2,000 – 2,500 | > 2,500 |
    | Slope | % | ≤ 15 | > 15 – 30 | > 30 |
    | Precipitation | mm | 600 – 1,250 | 500 – < 600 or > 1,250 – 1,500 | < 500 or > 1,500 |
    | Temperature | °C | 15 – 25 | > 25 – 30 | < 15 or > 30 |
    | Soil drainage | Category | Well drained | Imperfectly drained | Poorly drained |
    | Soil pH | pH value | 5.5 – 6.8 | < 5.5 or > 6.8 – 7.5 | > 7.5 |
    | Soil texture | Category | Loamy | Clayey | Extremely sandy or very clayey |

    The soil drainage and texture categories are derived from the original soil attribute values and grouped into the three suitability classes.\

    **Note:** The original paper contains some inconsistencies and ambiguities regarding the suitability thresholds. \
    Therefore, some class boundaries were slightly adapted to ensure a consistent classification and to account for the available datasets and regional conditions in Styria. \
    Missing input values are preserved as NoData.
    """)
    return


@app.cell
def _(
    np,
    rx,
    styria_dem_1km,
    styria_drainage_1km,
    styria_ph_1km,
    styria_slope_1km,
    styria_temp_1km,
    styria_texture_1km,
    xr,
):
    # DEM
    styria_dem_class = xr.where(styria_dem_1km <= 2000, 1,xr.where(styria_dem_1km <= 2500, 2, 3))
    styria_dem_class = styria_dem_class.where(styria_dem_1km.notnull()).astype("float32")
    styria_dem_class = styria_dem_class.rio.write_crs("EPSG:31287")
    styria_dem_class.rio.to_raster("../data/processed/styria_dem_class.tif")

    #Sope
    styria_slope_class = xr.where(styria_slope_1km <= 15, 1,xr.where(styria_slope_1km <= 30, 
                                  2,xr.where(styria_slope_1km > 30, 3, np.nan)))
    styria_slope_class = styria_slope_class.where(styria_slope_1km.notnull()).astype("float32")
    styria_slope_class = styria_slope_class.rio.write_crs("EPSG:31287")
    styria_slope_class.rio.to_raster("../data/processed/styria_slope_class.tif")

    #Percipitation
    styria_precip_1km = rx.open_rasterio("../data/processed/styria_precip_1km.tif")
    styria_precip_class = xr.where( (styria_precip_1km >= 600) & (styria_precip_1km <= 1250), 1,xr.where(
                              ((styria_precip_1km >= 500) & (styria_precip_1km < 600)) | ((styria_precip_1km > 1250) & (styria_precip_1km <= 1500)),2, 3))
    styria_precip_class = styria_precip_class.where(styria_precip_1km.notnull()).astype("float32")
    styria_precip_class = styria_precip_class.rio.write_crs("EPSG:31287")
    styria_precip_class.rio.to_raster("../data/processed/styria_precip_class.tif")

    #Temp
    styria_temp_class = xr.where((styria_temp_1km >= 15) & (styria_temp_1km <= 25), 1,xr.where(
                                (styria_temp_1km > 25) & (styria_temp_1km <= 30), 2, 3))
    styria_temp_class = styria_temp_class.where(styria_temp_1km.notnull()).astype("float32")
    styria_temp_class = styria_temp_class.rio.write_crs("EPSG:31287")
    styria_temp_class.rio.to_raster("../data/processed/styria_temp_class.tif")

    # Drainage was already correctly classified in the cell above.
    styria_drainage_class = styria_drainage_1km.astype("float32")
    styria_drainage_class = styria_drainage_class.rio.write_crs("EPSG:31287")
    styria_drainage_class.rio.to_raster("../data/processed/styria_drainage_class.tif")

    # Soil pH
    styria_ph_class = xr.where((styria_ph_1km >= 5.5) & (styria_ph_1km <= 6.8), 1, xr.where(
                          styria_ph_1km <= 7.5, 2, 3))
    styria_ph_class = styria_ph_class.where(styria_ph_1km.notnull()   ).astype("float32")
    styria_ph_class = styria_ph_class.rio.write_crs("EPSG:31287")
    styria_ph_class.rio.to_raster("../data/processed/styria_ph_class.tif")

    # Soil Texture
    styria_texture_class = xr.where(styria_texture_1km == 1, 1,xr.where(styria_texture_1km == 2, 2,xr.where(
                                (styria_texture_1km == 3) | (styria_texture_1km == 4),3, np.nan)))
    styria_texture_class = styria_texture_class.where(styria_texture_1km.notnull()).astype("float32")
    styria_texture_class = styria_texture_class.rio.write_crs("EPSG:31287")
    styria_texture_class.rio.to_raster("../data/processed/styria_texture_class.tif")

    return (
        styria_dem_class,
        styria_drainage_class,
        styria_ph_class,
        styria_precip_class,
        styria_slope_class,
        styria_temp_class,
        styria_texture_class,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Analytic Hierarchy Process (AHP)

    The relative importance of the seven suitability criteria is determined using the Analytic Hierarchy Process (AHP).\
    A pairwise comparison matrix is constructed based on expert judgement using Saaty's scale from 1 to 9. The values express the relative importance of each criterion compared to the others.

    #### Pairwise Comparison Matrix

    | Criterion | Elevation | Slope | Precipitation | Temperature | Drainage | Soil pH | Soil texture |
    |---|---:|---:|---:|---:|---:|---:|---:|
    | Elevation | 1 | 2 | 1/3 | 1/5 | 1/3 | 1/2 | 1/2 |
    | Slope | 1/2 | 1 | 1/5 | 1/7 | 1/5 | 1/3 | 1/3 |
    | Precipitation | 3 | 5 | 1 | 1/2 | 1 | 2 | 3 |
    | Temperature | 5 | 7 | 2 | 1 | 2 | 4 | 4 |
    | Drainage | 3 | 5 | 1 | 1/2 | 1 | 2 | 2 |
    | Soil pH | 2 | 3 | 1/2 | 1/4 | 1/2 | 1 | 1 |
    | Soil texture | 2 | 3 | 1/3 | 1/4 | 1/2 | 1 | 1 |

    #### Resulting AHP Weights

    | Criterion | Weight |
    |---|---:|
    | Elevation | 0.059 |
    | Slope | 0.036 |
    | Precipitation | 0.194 |
    | Temperature | 0.339 |
    | Drainage | 0.181 |
    | Soil pH | 0.097 |
    | Soil texture | 0.093 |
    | **Total** | **1.000** |

    The consistency ratio (CR) is approximately **0.0088**, indicating a consistent set of pairwise comparisons (CR < 0.01).

    *Note: The comparison values and resulting weights are project-specific expert assessments and are not taken directly from the original paper.*
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Weighted Overlay and Final Suitability Classification

    In the final step, the seven reclassified criteria are combined using their respective AHP weights to calculate a weighted suitability index for each raster cell.\
    The resulting index is divided into three suitability classes using equal intervals:

    | Class | Weighted suitability index | Description |
    |---|---|---|
    | S1 | ≤ 1.67 | Highly suitable |
    | S2 | > 1.67 – 2.33 | Moderately suitable |
    | S3 | > 2.33 | Low suitability |

    Since lower scores indicate higher suitability, areas with values closer to 1 are considered more suitable for pepper cultivation.\
    Missing input values are preserved as NoData.
    """)
    return


@app.cell
def _(
    styria_dem_class,
    styria_drainage_class,
    styria_ph_class,
    styria_precip_class,
    styria_slope_class,
    styria_temp_class,
    styria_texture_class,
    xr,
):
    # This raster shows us the suitablility of each pixel based on the AHP Weights (Range 1-3)
    # Low Value means good suitabliltiy, high value means bad suitability
    weighted_suitability = (0.059 * styria_dem_class + 0.036 * styria_slope_class + 0.194 * styria_precip_class +
                                    0.339 * styria_temp_class + 0.181 * styria_drainage_class + 0.097 * styria_ph_class + 
                                    0.093 * styria_texture_class)
    weighted_suitability = weighted_suitability.rio.write_crs("EPSG:31287")
    weighted_suitability = weighted_suitability.transpose("band", "y", "x")
    weighted_suitability.rio.to_raster("../data/processed/weighted_suitability.tif", dytype = "float32", nodata = 255)


    # Lastly, categorize the weighted suitablilty into the 3 suitability classes: S1 Highly Suitable (1), S2 Moderaelty Suitable (2), N Low Suitable (3)
    # For the intervals we use same interval area S1 (<1,67), S2 (1,67 - 2,33) S3 (>2,33)
    weighted_suitability_class = xr.where(weighted_suitability <= 1.67, 1,xr.where(weighted_suitability <= 2.33, 2,3))

    # NoData-Pixel explizit beibehalten
    weighted_suitability_class = weighted_suitability_class.where(weighted_suitability.notnull()).astype("float32")

    # CRS und NoData-Wert setzen
    weighted_suitability_class = weighted_suitability_class.rio.write_crs("EPSG:31287")
    weighted_suitability_class = weighted_suitability_class.rio.write_nodata(255)

    # Export
    weighted_suitability_class.rio.to_raster("../data/processed/suitability_map.tif",dtype="float32",nodata=255)
    return (weighted_suitability_class,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Visualization of the Final Suitability Map

    The final suitability map displays the spatial distribution of areas classified as highly, moderately, and poorly suitable for pepper cultivation in Styria.
    """)
    return


@app.cell
def _(aoi, plt, weighted_suitability_class):
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch

    # Prepar data
    plot_data = weighted_suitability_class.squeeze(drop=True)
    plot_data = plot_data.where(plot_data != 255)
    plot_data = plot_data.transpose("y", "x")

    # Classes
    colors = ["#2ca25f", "#ffdf33", "#de2d26"]  # Grün, Gelb, Rot
    cmap = ListedColormap(colors)
    norm = BoundaryNorm([0.5, 1.5, 2.5, 3.5], cmap.N)

    # Map
    fig, ax = plt.subplots(figsize=(10, 12))
    plot_data.plot.imshow(
        ax=ax,
        cmap=cmap,
        norm=norm,
        add_colorbar=False,
        interpolation="nearest"
    )
    #Boundary
    aoi.boundary.plot( ax=ax, color="black",linewidth=0.7)

    # Legend
    legend_elements = [
        Patch(facecolor=colors[0], label="S1 – Highly suitable"),
        Patch(facecolor=colors[1], label="S2 – Moderately suitable"),
        Patch(facecolor=colors[2], label="S3 – Low suitability"),
    ]
    ax.legend(handles=legend_elements, loc="lower left",title="Suitability classes")

    # Labels
    ax.set_title( "Capsicum annuum L. Suitability – Styria", fontsize=15, pad=15)
    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.set_aspect("equal")

    plt.tight_layout()

    # Export as png
    plt.savefig("../data/results/suitability_map.png", dpi=300, bbox_inches="tight")

    plt.show()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Barchart
    Based on the defined suitability class boundaries, the following charts show the absolute area (km²) and relative share (%) of Styria classified as highly, moderately, or poorly suitable for Capsicum annuum L. cultivation.\
    The percentages are calculated relative to the total area of Styria, including areas classified as NoData.
    """)
    return


@app.cell
def _(aoi, np, plt, weighted_suitability_class):
    # Raster values and pixel area
    suitability = weighted_suitability_class.squeeze(drop=True)
    values = suitability.values

    pixel_width, pixel_height = suitability.rio.resolution()
    pixel_area_km2 = abs(pixel_width * pixel_height) / 1_000_000

    # Total area of Styria
    aoi_projected = aoi.to_crs(suitability.rio.crs)
    aoi_area_km2 = aoi_projected.geometry.area.sum() / 1_000_000

    # Calculate area for each suitability class
    classes = [1, 2, 3]
    labels = ["S1 - Highly suitable", "S2 - Moderately suitable", "S3 - Low suitability"]
    colors1 = ["green", "gold", "red"]

    areas = np.array([np.count_nonzero(values == cls) * pixel_area_km2
        for cls in classes
    ])
    percentages = areas / aoi_area_km2 * 100

    # Create bar charts
    fig1, axes = plt.subplots(1, 2, figsize=(13, 5))

    # Relative area
    bars1 = axes[0].bar(labels, percentages, color=colors1)
    axes[0].set_title("Relative Area")
    axes[0].set_ylabel("Percentage of Styria (%)")
    axes[0].tick_params(axis="x", rotation=20)

    for bar in bars1:
        axes[0].text( bar.get_x() + bar.get_width() / 2, bar.get_height(),
            f"{bar.get_height():.1f}%", ha="center", va="bottom")

    # Absolute area
    bars2 = axes[1].bar(labels, areas, color=colors1)
    axes[1].set_title("Absolute Area")
    axes[1].set_ylabel("Area (km²)")
    axes[1].tick_params(axis="x", rotation=20)

    for bar in bars2:
        axes[1].text(
            bar.get_x() + bar.get_width() / 2, bar.get_height(),
            f"{bar.get_height():.0f} km²", ha="center", va="bottom")

    plt.suptitle("Capsicum annuum L. Suitability in Styria")
    plt.tight_layout()

    # Export
    plt.savefig("../data/results/suitability_barchart.png", dpi=300, bbox_inches="tight")
    plt.show()
    return


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
