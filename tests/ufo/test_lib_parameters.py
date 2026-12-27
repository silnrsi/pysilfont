"""Font parameter plists must remain usable by other UFO tools."""

import plistlib
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from silfont.core import parameters
from silfont.ufo import Ufont


PARAMS_KEY = "org.sil.pysilfontparams"
GLIF_ORDER = ["lib", "unicode", "note", "image", "guideline", "anchor", "outline", "advance"]


class TestLibParameters(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.counter = 0

    def open_font(self, values, legacy=False, overrides=None):
        self.counter += 1
        source = self.root / ("input%d.ufo" % self.counter)
        (source / "glyphs").mkdir(parents=True)
        lib = {"org.example.keep": {"enabled": True, "names": ["alpha", "beta"]}, PARAMS_KEY: values}
        for name, data in {
            "metainfo.plist": {"creator": "org.example.test", "formatVersion": 3},
            "layercontents.plist": [["public.default", "glyphs"]],
            "glyphs/contents.plist": {"a": "a.glif"},
            "fontinfo.plist": {"familyName": "Example", "styleName": "Regular", "unitsPerEm": 1000},
            "lib.plist": lib,
        }.items():
            (source / name).write_bytes(plistlib.dumps(data, sort_keys=False))
        (source / "glyphs/a.glif").write_text(
            '<glyph name="a" format="2"><advance width="500"/><unicode hex="0061"/></glyph>')
        if legacy:
            tree = ET.parse(source / "lib.plist")
            array = ET.Element("array")
            for name, value in values.items():
                ET.SubElement(array, name).text = value
            dictionary = tree.getroot()[0]
            dictionary.remove(dictionary[-1])
            dictionary.append(array)
            tree.write(source / "lib.plist", encoding="utf-8", xml_declaration=True)
        params = parameters()
        params.logger.scrlevel = "S"
        params.addset("main", copyset="default")
        params.sets["main"]["checkfix"] = "none"
        params.sets["main"]["updateTimestamps"] = False
        if overrides:
            params.addset("command line", inputdict=overrides)
        return Ufont(str(source), params=params)

    def written_lib(self, font):
        output = self.root / ("output%d.ufo" % self.counter)
        font.write(str(output))
        with (output / "lib.plist").open("rb") as stream:
            return plistlib.load(stream)

    def test_standard_dictionary_preserves_typed_values(self):
        values = {"indentIncr": "\t", "indentFirst": "", "sortDicts": False,
                  "precision": 4, "glifElemOrder": GLIF_ORDER}
        font = self.open_font(values)
        for name, value in values.items():
            self.assertEqual(font.paramset[name], value)
        written = self.written_lib(font)
        self.assertEqual(written[PARAMS_KEY], values)
        self.assertEqual(written["org.example.keep"], {"enabled": True, "names": ["alpha", "beta"]})

    def test_legacy_array_is_written_as_standard_dictionary(self):
        font = self.open_font({"indentIncr": "\t", "sortDicts": "False",
                               "glifElemOrder": ",".join(GLIF_ORDER), "precision": "4"}, legacy=True)
        self.assertEqual(self.written_lib(font)[PARAMS_KEY], {
            "indentIncr": "\t", "sortDicts": False, "glifElemOrder": GLIF_ORDER, "precision": 4})

    def test_command_line_override_is_not_saved_to_lib(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                font = self.open_font({"indentIncr": "\t"}, legacy=legacy,
                                      overrides={"indentIncr": "    "})
                self.assertEqual(font.outparams["indentIncr"], "    ")
                self.assertEqual(self.written_lib(font)[PARAMS_KEY], {"indentIncr": "\t"})

    def test_invalid_parameters_are_rejected(self):
        for values in ({"backup": False}, {"indentML": 1}, {"glifElemOrder": [1, 2]}, {"glifElemOrder": ["lib"]}):
            with self.subTest(values=values), self.assertRaises(SystemExit):
                self.open_font(values)


if __name__ == "__main__":
    unittest.main()
