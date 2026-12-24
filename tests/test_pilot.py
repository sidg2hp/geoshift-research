import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path

from geoshift.pilot import (
    PREDICTORS, choose_sample, derive_sale, eligible_scene, extract_sales,
    read_config, validate_rows, write_private_json,
)

CFG = read_config()
MARKET = "Nantes"
CITY = CFG["markets"][MARKET]
SALE = {
    "id_mutation": "synthetic-01", "date_mutation": "2024-06-10", "numero_disposition": "001",
    "nature_mutation": "Vente", "valeur_fonciere": "275000", "type_local": "Maison",
    "id_parcelle": "synthetic-p", "code_commune": "44109", "surface_reelle_bati": "90",
    "nombre_pieces_principales": "4", "latitude": "47.21", "longitude": "-1.55",
}

class PilotContract(unittest.TestCase):
    def test_single_sale(self):
        reason,row=derive_sale([SALE],MARKET,CITY,2024,7)
        self.assertEqual(reason,"eligible")
        self.assertEqual(row["t0"],"2024-06-03")
        self.assertTrue(set(PREDICTORS).isdisjoint({"price_eur","sale_day","t0","parcel_id"}))
        validate_rows([row],CFG)

    def test_bundled_sale_quarantined(self):
        self.assertEqual(derive_sale([SALE,dict(SALE)],MARKET,CITY,2024,7)[0],"multirow_mutation_quarantine")

    def test_other_commune_group_row_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"dvf.csv.gz"
            with gzip.open(path,"wt",newline="") as f:
                w=csv.DictWriter(f,fieldnames=SALE)
                w.writeheader()
                w.writerows([SALE,dict(SALE,code_commune="99999")])
            rows,audit=extract_sales(path,MARKET,CITY,2024,7,10)
            self.assertEqual(rows,[])
            self.assertEqual(audit["exclusions_and_eligibility"]["multirow_mutation_quarantine"],1)

    def test_cutoffs(self):
        self.assertTrue(eligible_scene("2024-06-01T09:00:00Z","2024-06-03"))
        self.assertFalse(eligible_scene("2024-06-02T09:00:00Z","2024-06-03"))
        self.assertFalse(eligible_scene("2023-12-01T09:00:00Z","2024-06-03"))
        with self.assertRaises(ValueError):
            eligible_scene("2024-06-01T09:00:00","2024-06-03")

    def test_unsupported_market_and_duplicate(self):
        _,row=derive_sale([SALE],MARKET,CITY,2024,7)
        with self.assertRaisesRegex(ValueError,"non-development"):
            validate_rows([dict(row,market="Lyon")],CFG)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            validate_rows([row,dict(row)],CFG)

    def test_sample_is_reproducible_across_order(self):
        _,row=derive_sale([SALE],MARKET,CITY,2024,7)
        rows=[row,dict(row,sale_id="synthetic-second"),dict(row,sale_id="synthetic-third",parcel_id="p3")]
        self.assertEqual(choose_sample(rows,2),choose_sample(list(reversed(rows)),2))
        self.assertEqual(choose_sample(rows,2)[1],1)

    def test_cannot_remap_dev_name_to_other_geography(self):
        cfg=json.loads(json.dumps(CFG))
        cfg["markets"]["Nantes"]["commune"]="69123"
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"cfg.json"
            path.write_text(json.dumps(cfg))
            with self.assertRaisesRegex(ValueError,"pinned development"):
                read_config(path)

    def test_rejects_visual_data_without_provenance_and_nonfinite_data(self):
        _,row=derive_sale([SALE],MARKET,CITY,2024,7)
        with self.assertRaisesRegex(ValueError,"provenance"):
            validate_rows([dict(row,image_features=[0.0]*16)],CFG)
        with self.assertRaisesRegex(ValueError,"invalid pilot fields"):
            validate_rows([dict(row,latitude=float("nan"))],CFG)

    def test_real_output_path_guard(self):
        with self.assertRaises(ValueError):
            write_private_json("/tmp/disallowed-geoshift.json",{})
