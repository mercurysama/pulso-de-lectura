import tempfile
import unittest
from pathlib import Path

from reader import line_anchor, paginate, resolve_anchor, text_units, SAMPLE
from reader_prefs import DEFAULTS, Preferences, validate

class PreferencesTest(unittest.TestCase):
    def test_defaults_corrupt_and_partial(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reader-settings.json"
            path.write_text("malformed", encoding="utf-8")
            prefs = Preferences(directory)
            self.assertEqual(prefs.values, DEFAULTS)
            prefs.save({"snap":False,"theme":"Noche cálida","font_size":25,"padding":28,
                        "font":"Serif","text_align":"Derecha","opacity":100,"margin":48,"marker":"Cian"})
            self.assertEqual(Preferences(directory).values,prefs.values)
            self.assertEqual(prefs.values["margin"],48)
            self.assertEqual(Preferences(directory).values["text_align"],"Derecha")
        self.assertEqual(validate({"opacity":85,"theme":["Cian"],"padding":True,"margin":444}),DEFAULTS)

    def test_reflow_preserves_text_address(self):
        baseline = paginate(SAMPLE,360,640)
        target = line_anchor(baseline,1,2)
        new = paginate(SAMPLE,360,640,font_size=25,padding=30,row_height=40)
        p,r = resolve_anchor(new,target)
        start = line_anchor(new,p,r)
        self.assertLessEqual(start,target)
        self.assertLess(target,start+text_units(new[p][r]))
