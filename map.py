{
 "cells": [
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "3ed7032f",
   "metadata": {},
   "outputs": [],
   "source": [
    "import psycopg2\n",
    "import pandas as pd\n",
    "import geopandas as gpd\n",
    "from shapely.geometry import Point\n",
    "import folium\n",
    "from folium.plugins import Search"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "bf82aa88",
   "metadata": {},
   "outputs": [],
   "source": [
    "# =====================================================\n",
    "# PostgreSQL Connection\n",
    "# =====================================================\n",
    "\n",
    "DB_CONFIG = {\n",
    "    \"dbname\": \"KarimnagarDB\",\n",
    "    \"user\": \"postgres\",\n",
    "    \"password\": \"karim__nagar@122KN\",\n",
    "    \"host\": \"localhost\",\n",
    "    \"port\": \"5432\"\n",
    "}\n",
    "\n",
    "conn = psycopg2.connect(**DB_CONFIG)\n",
    "\n",
    "# =====================================================\n",
    "# Load Tables\n",
    "# =====================================================\n",
    "\n",
    "ward_query = \"\"\"\n",
    "SELECT ward_no, name, geom\n",
    "FROM ward_geofences\n",
    "\"\"\"\n",
    "\n",
    "route_query = \"\"\"\n",
    "SELECT\n",
    "    id,\n",
    "    route_id,\n",
    "    vehicle_no,\n",
    "    stop_seq,\n",
    "    stop_name,\n",
    "    planned_time,\n",
    "    lat,\n",
    "    lon,\n",
    "    buffer_meters\n",
    "FROM planned_routes\n",
    "\"\"\"\n",
    "\n",
    "ward_df = pd.read_sql(ward_query, conn)\n",
    "route_df = pd.read_sql(route_query, conn)\n",
    "\n",
    "conn.close()"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "794f2134",
   "metadata": {},
   "outputs": [],
   "source": [
    "# geom column already contains geometry\n",
    "ward_gdf = gpd.GeoDataFrame(\n",
    "    ward_df,\n",
    "    geometry=gpd.GeoSeries.from_wkb(ward_df['geom']),\n",
    "    crs=\"EPSG:4326\"\n",
    ")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "ea71a75b",
   "metadata": {},
   "outputs": [],
   "source": [
    "route_geometry = [\n",
    "    Point(xy) for xy in zip(route_df['lon'], route_df['lat'])\n",
    "]\n",
    "\n",
    "route_gdf = gpd.GeoDataFrame(\n",
    "    route_df,\n",
    "    geometry=route_geometry,\n",
    "    crs=\"EPSG:4326\"\n",
    ")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "969fcb40",
   "metadata": {},
   "outputs": [],
   "source": [
    "joined = gpd.sjoin(\n",
    "    route_gdf,\n",
    "    ward_gdf,\n",
    "    how=\"left\",\n",
    "    predicate=\"within\"\n",
    ")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "9e821594",
   "metadata": {},
   "outputs": [],
   "source": [
    "coverage_stats = (\n",
    "    joined.groupby(['ward_no', 'name'])\n",
    "    .size()\n",
    "    .reset_index(name='points_covered')\n",
    ")\n",
    "\n",
    "# Remove existing column if already present\n",
    "if 'points_covered' in ward_gdf.columns:\n",
    "    ward_gdf = ward_gdf.drop(columns=['points_covered'])\n",
    "\n",
    "# Merge\n",
    "ward_gdf = ward_gdf.merge(\n",
    "    coverage_stats,\n",
    "    on=['ward_no', 'name'],\n",
    "    how='left'\n",
    ")\n",
    "\n",
    "# Fill missing values\n",
    "ward_gdf['points_covered'] = (\n",
    "    ward_gdf['points_covered']\n",
    "    .fillna(0)\n",
    "    .astype(int)\n",
    ")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "d282e6bc",
   "metadata": {},
   "outputs": [],
   "source": [
    "ward_gdf['coverage_status'] = ward_gdf['points_covered'].apply(\n",
    "    lambda x: 'Covered' if x > 0 else 'Not Covered'\n",
    ")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "8d14c9f9",
   "metadata": {},
   "outputs": [],
   "source": [
    "ward_area = ward_gdf.to_crs(epsg=32644)\n",
    "\n",
    "ward_gdf['area_sqkm'] = ward_area.geometry.area / 1e6"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "3e65447f",
   "metadata": {},
   "outputs": [],
   "source": [
    "\n",
    "\n",
    "# Clean column names (removes spaces + makes lowercase)\n",
    "route_df.columns = route_df.columns.str.strip().str.lower()\n",
    "\n",
    "# Check and auto-handle common cases\n",
    "if 'latitude' in route_df.columns and 'longitude' in route_df.columns:\n",
    "    lat_col, lon_col = 'latitude', 'longitude'\n",
    "elif 'lat' in route_df.columns and 'lon' in route_df.columns:\n",
    "    lat_col, lon_col = 'lat', 'lon'\n",
    "elif 'lat' in route_df.columns and 'lng' in route_df.columns:\n",
    "    lat_col, lon_col = 'lat', 'lng'\n",
    "else:\n",
    "    raise KeyError(\"No valid latitude/longitude columns found in route_df\")\n",
    "\n",
    "# Compute center\n",
    "center_lat = route_df[lat_col].mean()\n",
    "center_lon = route_df[lon_col].mean()\n",
    "\n",
    "# Create map\n",
    "m = folium.Map(\n",
    "    location=[center_lat, center_lon],\n",
    "    zoom_start=12,\n",
    "    tiles='cartodbpositron'\n",
    ")\n",
    "\n",
    "m"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "1ff30877",
   "metadata": {},
   "outputs": [],
   "source": [
    "def style_function(feature):\n",
    "    status = feature['properties']['coverage_status']\n",
    "\n",
    "    return {\n",
    "        'fillColor': 'green' if status == 'Covered' else 'red',\n",
    "        'color': 'black',\n",
    "        'weight': 1,\n",
    "        'fillOpacity': 0.5\n",
    "    }\n",
    "\n",
    "ward_layer = folium.GeoJson(\n",
    "    ward_gdf,\n",
    "    name='Ward Coverage',\n",
    "    style_function=style_function,\n",
    "    tooltip=folium.GeoJsonTooltip(\n",
    "        fields=[\n",
    "            'ward_no',\n",
    "            'name',\n",
    "            'points_covered',\n",
    "            'coverage_status',\n",
    "            'area_sqkm'\n",
    "        ],\n",
    "        aliases=[\n",
    "            'Ward No',\n",
    "            'Ward Name',\n",
    "            'Points Covered',\n",
    "            'Coverage',\n",
    "            'Area (sqkm)'\n",
    "        ]\n",
    "    )\n",
    ")\n",
    "\n",
    "ward_layer.add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 21,
   "id": "004d8978",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<folium.map.FeatureGroup at 0x287aee28cd0>"
      ]
     },
     "execution_count": 21,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "route_fg = folium.FeatureGroup(name=\"Route Points\")\n",
    "\n",
    "for _, row in joined.iterrows():\n",
    "\n",
    "    # Use geometry (works even after spatial join)\n",
    "    lat = row.geometry.y\n",
    "    lon = row.geometry.x\n",
    "\n",
    "    folium.CircleMarker(\n",
    "        location=[lat, lon],\n",
    "        radius=4,\n",
    "        color='blue',\n",
    "        fill=True,\n",
    "        fill_color='blue',\n",
    "        fill_opacity=0.7,\n",
    "        popup=f\"\"\"\n",
    "        Ward: {row.get('name', row.get('ward_name', 'Outside'))}<br>\n",
    "        Lat: {lat}<br>\n",
    "        Lon: {lon}\n",
    "        \"\"\"\n",
    "    ).add_to(route_fg)\n",
    "\n",
    "route_fg.add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 23,
   "id": "c0a6a5de",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<folium.plugins.search.Search at 0x287aa857cb0>"
      ]
     },
     "execution_count": 23,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "Search(\n",
    "    layer=ward_layer,\n",
    "    geom_type='Polygon',\n",
    "    search_label='name',\n",
    "    placeholder='Search Ward',\n",
    "    collapsed=False\n",
    ").add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 24,
   "id": "78b39f29",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<folium.map.LayerControl at 0x287aa857e00>"
      ]
     },
     "execution_count": 24,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "folium.LayerControl().add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 25,
   "id": "2134a3d5",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<branca.element.Element at 0x287a9d7ea80>"
      ]
     },
     "execution_count": 25,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "legend_html = \"\"\"\n",
    "<div style=\"\n",
    "position: fixed;\n",
    "bottom: 50px;\n",
    "left: 50px;\n",
    "width: 180px;\n",
    "height: 90px;\n",
    "background-color: white;\n",
    "z-index:9999;\n",
    "padding:10px;\n",
    "border:2px solid grey;\n",
    "\">\n",
    "<b>Coverage Status</b><br>\n",
    "<span style=\"color:green;\">■</span> Covered<br>\n",
    "<span style=\"color:red;\">■</span> Not Covered\n",
    "</div>\n",
    "\"\"\"\n",
    "\n",
    "m.get_root().html.add_child(folium.Element(legend_html))"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 26,
   "id": "825f8045",
   "metadata": {},
   "outputs": [
    {
     "name": "stdout",
     "output_type": "stream",
     "text": [
      "Map saved successfully\n"
     ]
    }
   ],
   "source": [
    "m.save(\"ward_coverage_map.html\")\n",
    "\n",
    "print(\"Map saved successfully\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 27,
   "id": "9c9b2652",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "True"
      ]
     },
     "execution_count": 27,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "import webbrowser\n",
    "webbrowser.open(\"ward_coverage_map.html\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 28,
   "id": "dd277132",
   "metadata": {},
   "outputs": [],
   "source": [
    "ward_gdf['coverage_status'] = ward_gdf['points_covered'].apply(\n",
    "    lambda x: 'Covered' if x > 0 else 'Not Covered'\n",
    ")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 31,
   "id": "cfa39dfc",
   "metadata": {},
   "outputs": [],
   "source": [
    "def style_function(feature):\n",
    "    status = feature['properties']['coverage_status']\n",
    "\n",
    "    if status == 'Covered':\n",
    "        return {\n",
    "            'fillColor': 'green',\n",
    "            'color': 'black',\n",
    "            'weight': 1,\n",
    "            'fillOpacity': 0.5\n",
    "        }\n",
    "    else:\n",
    "        return {\n",
    "            'fillColor': 'red',\n",
    "            'color': 'black',\n",
    "            'weight': 1,\n",
    "            'fillOpacity': 0.5\n",
    "        }"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 32,
   "id": "a6018fcd",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<folium.features.GeoJson at 0x287b89b8cd0>"
      ]
     },
     "execution_count": 32,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "ward_layer = folium.GeoJson(\n",
    "    ward_gdf,\n",
    "    name=\"Ward Coverage\",\n",
    "    style_function=style_function,\n",
    "    tooltip=folium.GeoJsonTooltip(\n",
    "        fields=['ward_no', 'name', 'points_covered', 'coverage_status'],\n",
    "        aliases=['Ward No', 'Ward Name', 'Points Covered', 'Status']\n",
    "    )\n",
    ")\n",
    "\n",
    "ward_layer.add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 33,
   "id": "001dd356",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<folium.map.FeatureGroup at 0x287a9d2b230>"
      ]
     },
     "execution_count": 33,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "route_fg = folium.FeatureGroup(name=\"Route Points\")\n",
    "\n",
    "for _, row in joined.iterrows():\n",
    "\n",
    "    folium.CircleMarker(\n",
    "        location=[row.geometry.y, row.geometry.x],\n",
    "        radius=3,\n",
    "        color='blue',\n",
    "        fill=True,\n",
    "        fill_opacity=0.7,\n",
    "        popup=f\"Ward: {row.get('name', 'Outside')}\"\n",
    "    ).add_to(route_fg)\n",
    "\n",
    "route_fg.add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 35,
   "id": "9e0e9033",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<folium.map.FeatureGroup at 0x287a9dae0f0>"
      ]
     },
     "execution_count": 35,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "route_fg = folium.FeatureGroup(name=\"Route Points\")\n",
    "\n",
    "for _, row in joined.iterrows():\n",
    "\n",
    "    folium.CircleMarker(\n",
    "        location=[row.geometry.y, row.geometry.x],\n",
    "        radius=3,\n",
    "        color='blue',\n",
    "        fill=True,\n",
    "        fill_opacity=0.7,\n",
    "        popup=f\"Ward: {row.get('name', 'Outside')}\"\n",
    "    ).add_to(route_fg)\n",
    "\n",
    "route_fg.add_to(m)"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 36,
   "id": "1dbd2225",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<branca.element.Element at 0x287a9d7ea80>"
      ]
     },
     "execution_count": 36,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "legend_html = \"\"\"\n",
    "<div style=\"\n",
    "position: fixed;\n",
    "bottom: 50px;\n",
    "left: 50px;\n",
    "width: 170px;\n",
    "background-color: white;\n",
    "border:2px solid grey;\n",
    "z-index:9999;\n",
    "padding:10px;\n",
    "\">\n",
    "<b>Ward Coverage</b><br>\n",
    "<span style=\"color:green;\">■</span> Covered<br>\n",
    "<span style=\"color:red;\">■</span> Not Covered\n",
    "</div>\n",
    "\"\"\"\n",
    "\n",
    "m.get_root().html.add_child(folium.Element(legend_html))"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 37,
   "id": "774fb210",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "<branca.element.Element at 0x287a9d7ea80>"
      ]
     },
     "execution_count": 37,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "legend_html = \"\"\"\n",
    "<div style=\"\n",
    "position: fixed;\n",
    "bottom: 50px;\n",
    "left: 50px;\n",
    "width: 170px;\n",
    "background-color: white;\n",
    "border:2px solid grey;\n",
    "z-index:9999;\n",
    "padding:10px;\n",
    "\">\n",
    "<b>Ward Coverage</b><br>\n",
    "<span style=\"color:green;\">■</span> Covered<br>\n",
    "<span style=\"color:red;\">■</span> Not Covered\n",
    "</div>\n",
    "\"\"\"\n",
    "\n",
    "m.get_root().html.add_child(folium.Element(legend_html))"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 38,
   "id": "6e55d4a8",
   "metadata": {},
   "outputs": [
    {
     "name": "stdout",
     "output_type": "stream",
     "text": [
      "Map saved as ward_coverage_map.html\n"
     ]
    }
   ],
   "source": [
    "folium.LayerControl().add_to(m)\n",
    "\n",
    "m.save(\"ward_coverage_map.html\")\n",
    "\n",
    "print(\"Map saved as ward_coverage_map.html\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 39,
   "id": "3e4ee194",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/html": [
       "<a href='ward_coverage_map.html' target='_blank'>ward_coverage_map.html</a><br>"
      ],
      "text/plain": [
       "e:\\VS_Code\\SWM_Python\\Microsoft VS Code\\ward_coverage_map.html"
      ]
     },
     "execution_count": 39,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "from IPython.display import FileLink\n",
    "\n",
    "FileLink(\"ward_coverage_map.html\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 40,
   "id": "5a5efc0e",
   "metadata": {},
   "outputs": [],
   "source": [
    "import webbrowser\n",
    "import os\n",
    "\n",
    "file_path = os.path.abspath(\"ward_coverage_map.html\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": 41,
   "id": "77ff8fdc",
   "metadata": {},
   "outputs": [
    {
     "data": {
      "text/plain": [
       "True"
      ]
     },
     "execution_count": 41,
     "metadata": {},
     "output_type": "execute_result"
    }
   ],
   "source": [
    "webbrowser.open(f\"file://{file_path}\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "ece9f32f",
   "metadata": {},
   "outputs": [],
   "source": [
    "m.save(\"ward_coverage_map.html\")\n",
    "\n",
    "print(\"Map saved as ward_coverage_map.html\")\n",
    "\n",
    "import webbrowser\n",
    "import os\n",
    "webbrowser.open(f\"file://{os.path.abspath('ward_coverage_map.html')}\")"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "d2634127",
   "metadata": {},
   "outputs": [],
   "source": [
    "import os\n",
    "\n",
    "m.save(\"ward_coverage_map.html\")\n",
    "os.startfile(os.getcwd())"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "id": "faa93778",
   "metadata": {},
   "outputs": [],
   "source": []
  }
 ],
 "metadata": {
  "kernelspec": {
   "display_name": "Python 3",
   "language": "python",
   "name": "python3"
  },
  "language_info": {
   "codemirror_mode": {
    "name": "ipython",
    "version": 3
   },
   "file_extension": ".py",
   "mimetype": "text/x-python",
   "name": "python",
   "nbconvert_exporter": "python",
   "pygments_lexer": "ipython3",
   "version": "3.14.3"
  }
 },
 "nbformat": 4,
 "nbformat_minor": 5
}
