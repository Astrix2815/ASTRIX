import unittest

from museum import catalog


class EndfieldWeaponCatalogTests(unittest.TestCase):
  ROSTER = {
      "Aggeloslayer", "Amaranthine Tassel", "Ancient Canal",
      "Aspirant", "Artzy Tyrannical", "Beacon of Duty",
      "Bedazzling Night Debut", "Blessing of Lustrous Carmine",
      "Brigand's Calling", "Chimeric Justice", "Chivalric Virtues",
      "Clannibal", "Cohesive Traction", "Complexed Industry",
      "Darhoff 7", "Delivery Guaranteed", "Dessert Moment",
      "Detonation Unit", "Dreams of the Starry Beach", "Eminent Repute",
      "Exemplar", "Farsight", "Finchaser 3.0", "Finishing Call",
      "Flickers in the Mist", "Florescent Roc", "Forgeborn Scathe",
      "Former Finery", "Fortmaker", "Freedom to Proselytize",
      "Glorious Memory", "Golden Age", "Grand Vision", "Howling Guard",
      "Home Longing", "Hypernova Auto", "Industry 0.1", "Jade Vessel",
      "JET", "Jiminy 12", "Junction Point", "Khravengger",
      "Long Heritage", "Long Road", "Lone Barge", "Lunar Calling",
      "Lupine Scarlet", "Monaihe", "Mountain Bearer", "Never Rest",
      "Navigator", "OBJ Arts Identifier", "OBJ Edge of Lightness",
      "OBJ Heavy Burden", "OBJ Razorhorn", "OBJ Velocitous", "Oblivion",
      "Opus: Etch Figure", "Opus: The Living", "Opero 77",
      "Pathfinder's Beacon", "Peco 5", "Phantom Pain", "Prominent Edge",
      "Quencher", "Raid Comet", "Rapid Ascent", "Rational Farewell",
      "Seeker of Dark Lung", "Stanza of Memorials", "Suffering's End",
      "Sundering Steel", "Sundered Prince", "Sweet Deal", "Tarr 11",
      "Thermite Cutter", "Thunderberge", "Twelve Questions",
      "Type 42: Solemn Phalanx", "Umbral Torch",
      "Umbra of Frigid Eventide", "Valiant", "Wave Tide", "Wedge",
      "White Night Nova", "Wild Wanderer",
  }

  def test_every_version_1_7_weapon_has_a_source_backed_description(self):
    records = catalog.WEAPON_CATALOG_DESCRIPTIONS["AE"]
    self.assertEqual(set(records), {catalog.norm_key(name) for name in self.ROSTER})
    for name in self.ROSTER:
      description = catalog.get_weapon_desc(name, [], "AE")
      self.assertTrue(description)
      self.assertNotIn("verified in-game description is not available", description.lower())
      # Endfield lore may be intentionally condensed to 1–2 lines.
      self.assertGreaterEqual(len(description), 20)

  def test_version_1_7_operator_and_armament_rosters_are_in_the_index(self):
    _pool, entries = catalog.build_registry()
    operators = {
        entry["name"] for entry in entries
        if entry.get("game") == "AE" and entry.get("section") == "Characters"
    }
    armaments = {
        entry["name"] for entry in entries
        if entry.get("game") == "AE" and entry.get("section") == "Armaments"
    }
    self.assertEqual(operators, set(catalog.load_game_rosters()["AE"]["characters"]))
    self.assertEqual(len(operators), 36)
    self.assertEqual(catalog.load_game_rosters()["AE"]["version"], "1.7")
    expected_armaments = {
        record["name"] for record in catalog.WEAPON_CATALOG_DESCRIPTIONS["AE"].values()
    } | set(catalog.load_game_rosters()["AE"]["armaments"])
    self.assertTrue(expected_armaments.issubset(armaments))
    self.assertGreaterEqual(len(armaments), 87)
    self.assertIn("Star of Tomorrow", armaments)
    self.assertFalse(any(entry.get("game") == "HI3" for entry in entries))

  def test_artwork_stem_preserves_the_in_game_weapon_name(self):
    name, owners = catalog._parse_weapon_asset_stem("Florescent-Roc", "AE")
    self.assertEqual(name, "Florescent Roc")
    self.assertEqual(owners, [])

  def test_non_roster_legacy_names_are_not_in_description_catalog(self):
    records = catalog.WEAPON_CATALOG_DESCRIPTIONS["AE"]
    self.assertNotIn("contingentmeasure", records)
    self.assertNotIn("phantomrain", records)
    self.assertIn("florescentroc", records)


if __name__ == "__main__":
  unittest.main()
