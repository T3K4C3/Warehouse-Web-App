import base64
import json
import unittest
from io import BytesIO

import pandas as pd

from engine.browser_folder import (
    create_structure_files,
    edit_structure_files,
    read_structure_parameters,
    valid_folder_name,
)
from engine.structure_builder import generate_rack


class BrowserFolderTests(unittest.TestCase):
    def setUp(self):
        self.common = {
            "type": "R", "structure_type": "R", "loc": "01010101",
            "sa": 1, "ai": 1, "field_base": 1, "bin_base": 1,
            "numeric_direction": "A", "step": 2, "stacklimit": 1,
            "footprint": 1, "pool": "0", "items": "0", "bbds": "0",
            "orientation": 0, "zone_pick": "01", "zone_reserve": "02",
            "id_pick": "001", "ploc_mode": "P", "add_levels": "N",
            "number_levels": 0,
        }
        self.specific = {
            "x_start": 1, "y_start": 2, "width_bin": 90, "bins_base": 1,
            "width_beam": 10, "n_modules": 1, "coord_dir": "X+", "custom_bins": {},
        }

    def test_create_and_edit_keep_existing_numbering_and_parameters(self):
        df = generate_rack(self.common, self.specific)
        files = create_structure_files(
            df, "SECO", "R", {**self.common, **self.specific},
            ["SECO_R2_v1_010126_1000.xlsx"],
        )
        self.assertTrue(files[0]["name"].startswith("SECO_R3_v1_"))
        self.assertEqual(len(pd.read_excel(BytesIO(base64.b64decode(files[0]["content"])))), 1)
        self.assertEqual(json.loads(base64.b64decode(files[1]["content"]))["id_pick"], "001")

        structure = {"file": files[0]["name"], "content": files[0]["content"],
                     "parameters": files[1]["content"]}
        common, specific = read_structure_parameters(structure)
        self.assertEqual(common["id_pick"], "001")
        self.assertEqual(specific["coord_dir"], "X+")
        edited = edit_structure_files(structure, [file["name"] for file in files], "SECO", common, specific)
        self.assertTrue(edited[0]["name"].startswith("SECO_R3_v2_"))

    def test_rejects_path_components(self):
        for name in ("", ".", "..", "a/b", "a\\b", " leading", "trailing."):
            self.assertFalse(valid_folder_name(name), name)
        self.assertTrue(valid_folder_name("Área 1"))
        with self.assertRaises(ValueError):
            create_structure_files(pd.DataFrame(), "SECO", "R", {"type": "R"}, ["..\\escape.xlsx"])


if __name__ == "__main__":
    unittest.main()
