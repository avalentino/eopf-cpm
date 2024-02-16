
<style>
    red { background-color: red }
    yellow { background-color: yellow }
</style>

<table>
   <thead>
      <tr >
         <th>Topic vs format</th>
         <th>ZARR justification</th>
         <th>COG justification</th>
      </tr>
   </thead>
   <tbody>
      <tr style="background-color:gray">
         <td>Community</td>
         <td></td>
         <td></td>
      </tr>
      <tr>
         <td>Open source</td>
         <td style="background-color:green">Open source</td>
         <td style="background-color:green">Open source</td>
      </tr>
       <tr>
        <td>Endorsement</td>
         <td style="background-color:darkgreen">Zarr 2.0 recently endorsed by OGC</td>
         <td style="background-color:green">Endorsed by OGC</td>
      </tr>
      <tr style="background-color:gray">
         <td>Existing software/languages compatibility</td>
         <td></td>
         <td></td>
      </tr>
       <tr>
         <td>QGIS/ArcGIS</td>
         <td style="background-color:green">Compatible</td>
         <td style="background-color:green">Compatible</td>
      </tr>
      <tr>
         <td>Panoply, GDAL</td>
         <td style="background-color:green">Compatible</td>
         <td style="background-color:green">Compatible</td>
      </tr>
       <tr>
         <td>Interoperability with DASK, Pandas and Xarray</td>
         <td style="background-color:green">Format accepted</td>
         <td style="background-color:green">Format accepted</td>
      </tr>
      <tr style="background-color:gray">
         <td>Usability/Maintenance</td>
         <td></td>
         <td></td>
      </tr>
       <tr>
         <td>Native multi-tiling(for image visualization)</td>
         <td style="background-color:darkorange">AddOn available, upgrade forseen</td>
         <td style="background-color:darkgreen">Native</td>
      </tr>
      <tr>
         <td>Main languages compatibility (Python, Java, C)</td>
         <td style="background-color:green">Compatible</td>
         <td style="background-color:green">Compatible</td>
      </tr>
       <tr>
         <td>Files readability</td>
         <td style="background-color:darkorange">One file per variable per block</td>
         <td style="background-color:green">One file per variable</td>
      </tr>
      <tr style="background-color:gray">
         <td>Performance</td>
         <td></td>
         <td></td>
      </tr>
       <tr>
         <td>Consumption in networked environment</td>
         <td style="background-color:green">Compatible</td>
         <td style="background-color:green">Compatible</td>
      </tr>
      <tr>
         <td>Optimization for Cloud environment</td>
         <td style="background-color:darkgreen">Native</td>
         <td style="background-color:darkorange">Legacy format upgrade</td>
      </tr>
       <tr>
         <td>Streaming</td>
         <td style="background-color:darkgreen">Read and write</td>
         <td style="background-color:darkorange">Read only</td>
      </tr>
      <tr>
         <td>Cluster processing</td>
         <td style="background-color:darkgreen">Optimized</td>
         <td style="background-color:green">Available</td>
      </tr>
       <tr>
         <td>Sub-data extraction</td>
         <td style="background-color:darkgreen">Optimized</td>
         <td style="background-color:green">Available</td>
      </tr>
      <tr>
         <td>N-dimensions compatibility (time, bands, etc...)</td>
         <td style="background-color:darkgreen">Available & Native</td>
         <td style="background-color:green">Native 2D limitation due to GeoTIFF specification</td>
      </tr>
       <tr>
         <td>Optimization for Datacube or Datalake (I/O)</td>
         <td style="background-color:darkgreen">YES</td>
         <td style="background-color:darkorange">NO</td>
      </tr>
      <tr>
         <td>Zipped format for dissemination</td>
         <td style="background-color:darkgreen">Available</td>
         <td style="background-color:darkorange">Not available</td>
      </tr>
       <tr>
         <td>Source</td>
         <td style="background-color:darkgreen"><a href="https://zarr.readthedocs.io/en/stable/">Zarr documentation</a></td>
         <td style="background-color:darkorange"><a href="https://www.cogeo.org/">Cog documentation</a></td>
      </tr>
   </tbody>
</table>
