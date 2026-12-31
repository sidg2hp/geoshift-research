"""Read calibrated, un-gated Collection 1 scene windows for both coverage arms."""
from fractions import Fraction
import hashlib
import re
from urllib.parse import urlsplit
from urllib.request import urlopen
import xml.etree.ElementTree as ET

from .imagery import ASSETS, BANDS, COG_HOST, MAX_CATALOG_BYTES, SIZE, ImageReject, band_metadata, qa_for

BAND_IDS = {"red": "B04", "green": "B03", "blue": "B02", "nir": "B08"}
PRODUCT_BYTES = 256 * 1024
RASTER_ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
    "GDAL_HTTP_MAX_RETRY": "0", "GDAL_HTTP_TIMEOUT": "30", "VSI_CACHE": "FALSE",
    "GDAL_HTTP_MULTIRANGE": "NO",
}


def read_product(item, budget, folder):
    asset = item["assets"]["product_metadata"]
    href = urlsplit(asset["href"])
    size = asset["file:size"]
    digest = asset["file:checksum"]
    if (href.scheme != "https" or href.netloc != COG_HOST or href.query or href.fragment
            or not href.path.endswith("/product_metadata.xml")
            or type(size) is not int or not 0 < size <= PRODUCT_BYTES
            or re.fullmatch(r"1220[0-9a-f]{64}", digest) is None):
        raise ImageReject("unverified_product_metadata")
    path = folder / (digest[4:] + ".xml")
    if path.exists():
        body = path.read_bytes()
    else:
        remaining = MAX_CATALOG_BYTES - budget.get("_reserved", 0)
        if remaining <= size:
            raise ImageReject("catalog_overall_byte_budget")
        budget["_reserved"] = budget.get("_reserved", 0) + size + 1
        with urlopen(asset["href"], timeout=25) as response:
            if response.geturl() != asset["href"] or response.status != 200:
                raise ImageReject("product_metadata_transport")
            body = response.read(size + 1)
    if len(body) != size or "1220" + hashlib.sha256(body).hexdigest() != digest:
        raise ImageReject("product_metadata_digest_mismatch")
    if not path.exists():
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(body)
        temporary.replace(path)
    return ET.fromstring(body)


def radiometry(item, product):
    properties = item["properties"]
    if (not properties.get("s2:product_uri") or not properties.get("s2:processing_baseline")
            or properties["s2:product_uri"] != product.findtext(".//PRODUCT_URI")
            or properties["s2:processing_baseline"] != product.findtext(".//PROCESSING_BASELINE")):
        raise ImageReject("safe_product_provenance_mismatch")
    quantification = int(product.findtext(".//BOA_QUANTIFICATION_VALUE"))
    nodata = [int(node.findtext("SPECIAL_VALUE_INDEX")) for node in product.findall(".//Special_Values")
              if node.findtext("SPECIAL_VALUE_TEXT") == "NODATA"]
    if nodata != [0] or quantification <= 0:
        raise ImageReject("unexpected_safe_radiometry")
    indices = {node.attrib["physicalBand"]: node.attrib["bandId"]
               for node in product.findall(".//Spectral_Information")}
    offsets = {node.attrib["band_id"]: int(node.text) for node in product.findall(".//BOA_ADD_OFFSET")}
    result = {}
    for band, identity in BAND_IDS.items():
        asset = item["assets"][band]
        _, spec = band_metadata(item, band)
        offset = offsets[indices["B" + str(int(identity[1:]))]]
        if (asset["eo:bands"][0]["name"] != identity or spec["data_type"] != "uint16"
                or Fraction(str(spec["scale"])) != Fraction(1, quantification)
                or Fraction(str(spec["offset"])) != Fraction(offset, quantification)):
            raise ImageReject("safe_cog_radiometry_mismatch")
        result[band] = offset, quantification
    return result


def decode_reflectance(dn, valid, offset, quantification):
    import numpy as np

    reflectance = np.full(dn.shape, np.nan, dtype=np.float64)
    reflectance[valid] = (dn[valid].astype(np.int32) + offset) / quantification
    return reflectance


def verify_grid(dataset, item, band, spec):
    from affine import Affine
    from rasterio.crs import CRS

    asset = item["assets"][band]
    spacing = 20 if band == "scl" else 10
    grid = Affine(*asset["proj:transform"][:6])
    epsg = asset.get("proj:epsg", item["properties"]["proj:epsg"])
    if (dataset.crs != CRS.from_epsg(epsg) or not dataset.crs.is_projected
            or dataset.crs.linear_units.lower() not in ("metre", "meter")
            or (grid.a, grid.b, grid.d, grid.e) != (spacing, 0, 0, -spacing)
            or dataset.transform != grid or dataset.shape != tuple(asset["proj:shape"])):
        raise ImageReject("cog_grid_mismatch")
    dtype = "uint8" if band == "scl" else "uint16"
    if dataset.count != 1 or dataset.dtypes != (dtype,) or dataset.nodata != spec["nodata"]:
        raise ImageReject("cog_type_or_nodata_mismatch")
    if band != "scl" and (dataset.scales[0], dataset.offsets[0]) != (spec["scale"], spec["offset"]):
        raise ImageReject("cog_header_radiometry_mismatch")


def read_scene(row, item, proxy, product):
    import numpy as np
    import rasterio as rio
    from rasterio.warp import Resampling, reproject, transform
    from rasterio.windows import Window, bounds, from_bounds

    calibration = radiometry(item, product)
    metadata = {band: band_metadata(item, band) for band in ASSETS}
    values, valid = [], []
    with rio.Env(**RASTER_ENV):
        for band in BANDS:
            url, spec = metadata[band]
            with rio.open(proxy.register(url, size=item["assets"][band]["file:size"])) as dataset:
                verify_grid(dataset, item, band, spec)
                if band == "red":
                    crs, optical_grid = dataset.crs, dataset.transform
                    x, y = transform("EPSG:4326", crs, [row["longitude"]], [row["latitude"]])
                    rr, cc = dataset.index(x[0], y[0])
                    window = Window(cc - SIZE // 2, rr - SIZE // 2, SIZE, SIZE)
                    chip_grid = dataset.window_transform(window)
                if (dataset.crs, dataset.transform) != (crs, optical_grid):
                    raise ImageReject("reflectance_bands_off_grid")
                raw = dataset.read(1, window=window, masked=True)
                if raw.shape != (SIZE, SIZE):
                    raise ImageReject("outside_native_full_footprint")
                good = ~np.ma.getmaskarray(raw) & (raw.data != spec["nodata"])
                valid.append(good)
                values.append(decode_reflectance(raw.data, good, *calibration[band]))

        url, spec = metadata["scl"]
        with rio.open(proxy.register(url, size=item["assets"]["scl"]["file:size"])) as dataset:
            verify_grid(dataset, item, "scl", spec)
            if dataset.crs != crs or dataset.transform != optical_grid * rio.Affine.scale(2):
                raise ImageReject("scl_off_optical_grid")
            w = from_bounds(*bounds(window, optical_grid), dataset.transform)
            left, top = int(np.floor(w.col_off)), int(np.floor(w.row_off))
            right, bottom = int(np.ceil(w.col_off+w.width)), int(np.ceil(w.row_off+w.height))
            if left < 0 or top < 0 or right > dataset.width or bottom > dataset.height:
                raise ImageReject("scl_off_native_footprint")
            sw = Window(left, top, right-left, bottom-top)
            src = dataset.read(1, window=sw, masked=True).filled(0)
            scl = np.zeros((SIZE, SIZE), dtype=np.uint8)
            reproject(src, scl, src_transform=dataset.window_transform(sw), src_crs=crs, src_nodata=0,
                      dst_transform=chip_grid, dst_crs=crs, dst_nodata=0, resampling=Resampling.nearest)

    clear, qa = qa_for(scl, valid)
    spatial = np.logical_and.reduce(valid) & (scl != 0)
    return np.stack(values), spatial, clear, (crs.to_epsg(), *chip_grid[:6]), qa
