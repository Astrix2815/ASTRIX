import unittest
from _loader import load
config = load("config")
class AstralShopPriceTests(unittest.TestCase):
  def test_permanent_items_use_agreed_shard_prices(self):
    expected = {"auto_curate":25,"afk_radar":35,"luck_charm":30,"vault_ledger":40,"auto_upgrade":45,"celestial_frame":15}
    for item_id,cost in expected.items():
      with self.subTest(item=item_id):
        self.assertEqual(config.SHOP_ITEMS[item_id]["cost"],cost)
        self.assertEqual(config.SHOP_ITEMS[item_id]["currency"],"shards")
  def test_fissure_beacon_remains_coin_consumable(self):
    beacon=config.SHOP_ITEMS["fissure_beacon"]
    self.assertEqual(beacon["cost"],12000)
    self.assertEqual(beacon.get("currency","coins"),"coins")
    self.assertTrue(beacon["consumable"])

  def test_shop_effect_descriptions_match_implemented_effects(self):
    from pathlib import Path
    radar = config.SHOP_ITEMS["afk_radar"]["desc"]
    ledger = config.SHOP_ITEMS["vault_ledger"]["desc"]
    frame = config.SHOP_ITEMS["celestial_frame"]["desc"]
    self.assertIn("+20%", radar)
    self.assertIn("+15%", ledger)
    self.assertIn("duplicate", ledger.lower())
    self.assertIn("gallery artwork", frame.lower())
    self.assertNotIn("passive income", ledger.lower())
    self.assertIn("restored Curios", config.SHOP_ITEMS["auto_curate"]["desc"])
    self.assertIn("Armaments", config.SHOP_ITEMS["auto_curate"]["desc"])
    self.assertIn("`a team`", config.SHOP_ITEMS["auto_equip_best"]["desc"])
    self.assertIn("current team", config.SHOP_ITEMS["auto_equip_best"]["desc"])
    source = (Path(__file__).resolve().parents[1] / "museum" / "cog.py").read_text(encoding="utf-8")
    self.assertIn("+ (0.20 if has_radar else 0.0)", source)
    self.assertIn("dup_coins = 85 if has_ledger else 35", source)
    self.assertIn("dup_coins = 90 if has_ledger else 40", source)
if __name__ == "__main__": unittest.main()
