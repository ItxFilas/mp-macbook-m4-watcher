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
    screen_size = check_stock.detect_screen_size(name, seo_name)
    return {
        "seo_name": seo_name,
        "name": name,
        "screen_size": screen_size,
        "priority": screen_size == '16"',
        "color": color,
        "grade": grade,
        "quality_name": "Použitý",
        "price": price,
        "url": f"https://www.mp.cz/{seo_name}",
        "stocks": stocks,
        "available": check_stock.is_available(stocks),
        "stores": stores or [],
    }


class TestAvailabilityAndPriority(unittest.TestCase):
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

    def test_screen_size_and_16_inch_priority(self) -> None:
        self.assertEqual(
            check_stock.detect_screen_size(
                'Apple MacBook Pro 16" 2024, M4 Pro 14-Core 48GB/1TB',
                "apple-macbook-pro-16-2024-m4-pro-14-core-48gb-1tb-stribrny-b-pouzity-p-280830",
            ),
            '16"',
        )
        self.assertTrue(
            check_stock.is_priority_variant(
                'Apple MacBook Pro 16" 2024, M4 Pro 14-Core 48GB/1TB',
                "apple-macbook-pro-16-2024-m4-pro-14-core-48gb-1tb-stribrny-b-pouzity-p-280830",
            )
        )
        self.assertEqual(
            check_stock.detect_screen_size(
                'Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB',
                "apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
            ),
            '14"',
        )
        self.assertFalse(
            check_stock.is_priority_variant(
                'Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB',
                "apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
            )
        )
        air_name = 'Apple MacBook Air 13" 2025, M4 10-Core 32GB/1TB'
        air_seo = "apple-macbook-air-13-2025-m4-10-core-32gb-1tb-temne-inkoustovy-b-pouzity-p-293128"
        self.assertEqual(check_stock.detect_screen_size(air_name, air_seo), '13"')
        self.assertFalse(check_stock.is_priority_variant(air_name, air_seo))
        air_variant = make_variant(seo_name=air_seo, name=air_name, price=28790)
        self.assertEqual(check_stock.format_size_badge(air_variant), '💻 Air 13"')

    def test_ram_detection_and_min_ram_filter(self) -> None:
        self.assertEqual(
            check_stock.detect_ram_gb(
                'Apple MacBook Pro 14" 2024, M4 10-Core 16GB/512GB',
                "apple-macbook-pro-14-2024-m4-10-core-16gb-512gb-stribrny-pouzity-kat-b-p-265303",
            ),
            16,
        )
        self.assertEqual(
            check_stock.detect_ram_gb(
                'Apple MacBook Pro 14" 2024, M4 Pro 14-Core 24GB/1TB',
                "apple-macbook-pro-14-2024-m4-pro-14-core-24gb-1tb-vesmirne-cerny-a-pouzity-p-285882",
            ),
            24,
        )
        self.assertEqual(
            check_stock.detect_ram_gb(
                'Apple MacBook Air 13" 2025, M4 10-Core 32GB/1TB',
                "apple-macbook-air-13-2025-m4-10-core-32gb-1tb-temne-inkoustovy-b-pouzity-p-293128",
            ),
            32,
        )
        self.assertEqual(
            check_stock.detect_ram_gb(
                'Apple MacBook Pro 16" 2024, M4 Max 14-Core 36GB/1TB',
                "apple-macbook-pro-16-2024-m4-max-14-core-36gb-1tb-stribrny-pouzity-kat-b-p-265775",
            ),
            36,
        )
        self.assertEqual(
            check_stock.detect_ram_gb(
                'Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB',
                "apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
            ),
            48,
        )
        # Ensure SSD-only values like 512GB are not mistaken for RAM.
        self.assertIsNone(
            check_stock.detect_ram_gb('Apple MacBook Pro 14" 2024, 512GB SSD', "macbook-512gb")
        )

        v24 = make_variant(
            name='Apple MacBook Pro 14" 2024, M4 Pro 14-Core 24GB/1TB',
            seo_name="apple-macbook-pro-14-2024-m4-pro-14-core-24gb-1tb-vesmirne-cerny-a-pouzity-p-285882",
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
        )
        v32 = make_variant(
            name='Apple MacBook Air 13" 2025, M4 10-Core 32GB/1TB',
            seo_name="apple-macbook-air-13-2025-m4-10-core-32gb-1tb-temne-inkoustovy-b-pouzity-p-293128",
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
        )
        v48 = make_variant(
            name='Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB',
            seo_name="apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
        )
        alerts = check_stock.select_alerts([v24, v32, v48], {}, min_ram_gb=32)
        self.assertEqual([v["seo_name"] for v, _ in alerts], [v32["seo_name"], v48["seo_name"]])
        # Unknown RAM fails open so nothing unexpected gets dropped.
        v_unknown = make_variant(
            name='Apple MacBook Pro 16" Custom',
            seo_name="macbook-pro-16-custom",
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
        )
        self.assertTrue(check_stock.meets_ram_filter(v_unknown, 32))


class TestAlertsAndState(unittest.TestCase):
    def test_16_inch_sorted_before_14_inch(self) -> None:
        v14 = make_variant(
            seo_name="apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
            name='Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB',
            price=36990,
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
        )
        v16 = make_variant(
            seo_name="apple-macbook-pro-16-2024-m4-pro-14-core-48gb-1tb-stribrny-b-pouzity-p-280830",
            name='Apple MacBook Pro 16" 2024, M4 Pro 14-Core 48GB/1TB',
            price=55590,
            is_on_stock=True,
            quantity=1,
            online_quantity=1,
            on_stores_count=1,
        )
        alerts = check_stock.select_alerts([v14, v16], {})
        self.assertEqual(len(alerts), 2)
        self.assertTrue(alerts[0][0]["priority"])
        self.assertEqual(alerts[0][0]["screen_size"], '16"')
        self.assertEqual(alerts[1][0]["screen_size"], '14"')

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
    def test_discord_payload_priority_16_inch(self) -> None:
        variant = make_variant(
            seo_name="apple-macbook-pro-16-2024-m4-pro-14-core-48gb-1tb-stribrny-b-pouzity-p-280830",
            name='Apple MacBook Pro 16" 2024, M4 Pro 14-Core 48GB/1TB',
            price=55590,
            is_on_stock=False,
            quantity=1,
            online_quantity=0,
            on_stores_count=1,
            is_only_on_offline_stock=True,
            stores=["Praha 14 Černý Most"],
        )
        payload = check_stock.build_discord_payload([(variant, "Nově skladem!")])
        embed = payload["embeds"][0]
        self.assertEqual(embed["color"], 0xF1C40F)
        self.assertIn('⭐ PRIORITA 16"', embed["title"])
        fields = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(fields["Cena"], "55 590 Kč")
        self.assertIn("Praha 14 Černý Most", fields["Sklad"])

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
