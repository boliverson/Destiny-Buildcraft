import sys
from pathlib import Path
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from item_art import gear_art


class EquipmentArtwork(TestCase):
    def setUp(self):
        self.label = "Test Gun · Sole copy · Heavy weapon"
        self.build = {"weapons": "Heavy: Test Gun", "weapon_copies": [self.label]}

    def test_resolve_public_definition_not_instance(self):
        first={"Hash":"123","Name":"Test Gun","Id":"691234567"}
        second=first|{"Id":"697654321"}
        index={("weapon",self.label):[(first,"Power"),(second,"Power")]}
        self.assertEqual(gear_art(self.build,index),{"Power":(123,"Test Gun")})

    def test_ambiguity_or_report_mismatch_has_no_art(self):
        first={"Hash":"123","Name":"Test Gun"}
        second=first|{"Hash":"456"}
        index={("weapon",self.label):[(first,"Power"),(second,"Power")]}
        self.assertEqual(gear_art(self.build,index),{})
        index={("weapon",self.label):[(first,"Power")]}
        self.assertEqual(gear_art(self.build|{"weapons":"Heavy: Other Gun"},index),{})
