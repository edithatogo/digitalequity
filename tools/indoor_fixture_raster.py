#!/usr/bin/python3
"""Create tiny, explicitly synthetic native raster inputs for a dev-only gate."""
import argparse
import struct
from osgeo import gdal, osr


def main():
    p = argparse.ArgumentParser()
    p.add_argument('output')
    p.add_argument('--variant', choices=['base', 'nodata', 'internal_mask', 'nan', 'unknown_crs', 'rgb'], default='base')
    a = p.parse_args()
    gdal.UseExceptions()
    gdal.SetConfigOption('GDAL_PAM_ENABLED', 'NO')
    gdal.SetConfigOption('GDAL_TIFF_INTERNAL_MASK', 'YES')
    rgb = a.variant == 'rgb'
    ds = gdal.GetDriverByName('GTiff').Create(a.output, 3, 2, 3 if rgb else 1, gdal.GDT_Byte if rgb else gdal.GDT_Float32)
    ds.SetGeoTransform([145.70, 0.001, 0.0, -16.87, 0.0, -0.001])
    if a.variant != 'unknown_crs':
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(4326)
        ds.SetSpatialRef(srs)
    if rgb:
        for i in range(1, 4):
            ds.GetRasterBand(i).WriteRaster(0, 0, 3, 2, bytes([0, 1, 10, 20, 30, 40]), buf_type=gdal.GDT_Byte)
    else:
        values = [0.0, -2.0, 10.0, 20.0, 30.0, 40.0]
        if a.variant == 'nodata':
            values[3] = -9999.0
            ds.GetRasterBand(1).SetNoDataValue(-9999.0)
        if a.variant == 'nan':
            values[3] = float('nan')
        ds.GetRasterBand(1).WriteRaster(0, 0, 3, 2, struct.pack('=6f', *values), buf_type=gdal.GDT_Float32)
        if a.variant == 'internal_mask':
            band = ds.GetRasterBand(1)
            band.CreateMaskBand(gdal.GMF_PER_DATASET)
            band.GetMaskBand().WriteRaster(0, 0, 3, 2, bytes([255, 255, 255, 255, 255, 0]), buf_type=gdal.GDT_Byte)
    ds = None


if __name__ == '__main__':
    main()
