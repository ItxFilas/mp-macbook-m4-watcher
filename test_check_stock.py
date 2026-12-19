#!/usr/bin/env python3
"""Unit tests for check_stock.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

import check_stock


def make_variant(
    seo_name: str = "apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
    name: str = 'Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB',
    color: str = "stříbrná",
    grade: str = "B",
    price: int | float = 36990,
    *,
    is_on_stock: bool = False,
    quantity: int = 0,
    online_quantity: int = 0,
    on_stores_count: int = 0,
    is_only_on_offline_stock: bool = False,
    stores: list[str] | None = None,
) -> dict:
    stocks = {
        "is_on_stock": is_on_stock,
        "quantity": quantity,
        "online_quantity": online_quantity,
        "on_stores_count": on_stores_count,
        "is_only_on_offline_stock": is_only_on_offline_stock,
    }
    return {
        "seo_name": seo_name,
        "name": name,
        "color": color,
        "grade": grade,
        "quality_name": "Použitý",
        "price": price,
        "url": f"https://www.mp.cz/{seo_name}",
        "stocks": stocks,
        "available": check_stock.is_available(stocks),
        "stores": stores or [],
    }


class TestAvailability(unittest.TestCase):
    def test_out_of_stock(self) -> None:
        self.assertFalse(
            check_stock.is_available(
                {
                    "is_on_stock": False,
                    "quantity": 0,
                    "online_quantity": 0,
                    "on_stores_count": 0,
                }
            )
        )

    def test_online_stock(self) -> None:
        self.assertTrue(
            check_stock.is_available(
                {
                    "is_on_stock": True,
                    "quantity": 1,
                    "online_quantity": 1,
                    "on_stores_count": 1,
                }
            )
        )

    def test_store_only_offline_stock(self) -> None:
        self.assertTrue(
            check_stock.is_available(
                {
                    "is_on_stock": False,
                    "quantity": 1,
                    "online_quantity": 0,
                    "on_stores_count": 1,
                    "is_only_on_offline_stock": True,
                }
            )
        )


class TestAlertsAndState(unittest.TestCase):
    def test_newly_in_stock_alerts_once(self) -> None:
        variant = make_variant(
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
            stores=["Praha 5 Nádražní"],
        )
        alerts = check_stock.select_alerts([variant], {})
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][1], "Nově skladem!")

        state = check_stock.build_current_state([variant])
        repeat_alerts = check_stock.select_alerts([variant], state)
        self.assertEqual(repeat_alerts, [])

    def test_price_drop_alerts(self) -> None:
        v_initial = make_variant(price=36990, is_on_stock=True, quantity=1, online_quantity=1, on_stores_count=1)
        state = check_stock.build_current_state([v_initial])

        v_cheaper = make_variant(price=34990, is_on_stock=True, quantity=1, online_quantity=1, on_stores_count=1)
        alerts = check_stock.select_alerts([v_cheaper], state)
        self.assertEqual(len(alerts), 1)
        self.assertIn("Sleva z 36 990 Kč", alerts[0][1])

    def test_store_only_to_online_alerts(self) -> None:
        v_offline = make_variant(
            is_on_stock=False,
            quantity=1,
            online_quantity=0,
            on_stores_count=1,
            is_only_on_offline_stock=True,
        )
        state = check_stock.build_current_state([v_offline])

        v_online = make_variant(
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
            is_only_on_offline_stock=False,
        )
        alerts = check_stock.select_alerts([v_online], state)
        self.assertEqual(len(alerts), 1)
        self.assertIn("Nově dostupné i online (e-shop)", alerts[0][1])

    def test_out_of_stock_then_back_in_stock_alerts_again(self) -> None:
        v_in = make_variant(is_on_stock=True, quantity=1, online_quantity=1, on_stores_count=1)
        state_in = check_stock.build_current_state([v_in])

        v_out = make_variant(is_on_stock=False, quantity=0, online_quantity=0, on_stores_count=0)
        state_out = check_stock.build_current_state([v_out])
        self.assertEqual(state_out, {})
        self.assertEqual(check_stock.select_alerts([v_out], state_in), [])

        alerts_again = check_stock.select_alerts([v_in], state_out)
        self.assertEqual(len(alerts_again), 1)
        self.assertEqual(alerts_again[0][1], "Nově skladem!")

    def test_state_save_and_load_round_trip(self) -> None:
        variant = make_variant(price=38090, is_on_stock=False, quantity=1, online_quantity=0, on_stores_count=1)
        state = check_stock.build_current_state([variant])
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / ".mp_state.json"
            self.assertEqual(check_stock.load_state(path), {})
            check_stock.save_state(path, state)
            self.assertEqual(check_stock.load_state(path), state)


class TestFormatting(unittest.TestCase):
    def test_discord_payload_formatting(self) -> None:
        variant = make_variant(
            price=36990,
            is_on_stock=False,
            quantity=1,
            online_quantity=0,
            on_stores_count=1,
            is_only_on_offline_stock=True,
            stores=["Praha 14 Černý Most"],
        )
        payload = check_stock.build_discord_payload([(variant, "Nově skladem!")])
        self.assertEqual(len(payload["embeds"]), 1)
        embed = payload["embeds"][0]
        self.assertEqual(embed["color"], 0x2ECC71)
        self.assertEqual(embed["url"], variant["url"])
        self.assertIn("Nově skladem!", embed["title"])
        fields = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(fields["Cena"], "36 990 Kč")
        self.assertEqual(fields["Stav"], "Použitý – kat. B")
        self.assertIn("Praha 14 Černý Most", fields["Sklad"])
        self.assertIn("Pouze na prodejně", fields["Sklad"])

    def test_telegram_html_escapes_special_chars(self) -> None:
        variant = make_variant(
            name='Apple MacBook Pro 14" <M4> & Co',
            price=31390,
            grade="C",
            is_on_stock=True,
            quantity=2,
            online_quantity=1,
            on_stores_count=2,
            stores=["Praha 5 Nádražní", "Brno"],
        )
        msg = check_stock.build_telegram_message([(variant, "Nově skladem!")])
        self.assertIn("14&quot;", msg)
        self.assertIn("&lt;M4&gt;", msg)
        self.assertIn("&amp; Co", msg)
        self.assertIn("31 390 Kč", msg)
        self.assertIn("Praha 5 Nádražní, Brno", msg)
        self.assertIn(f'<a href="{variant["url"]}">', msg)


if __name__ == "__main__":
    unittest.main()
