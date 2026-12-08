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
if __name__ == "__main__": unittest.main()
