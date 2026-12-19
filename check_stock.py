#!/usr/bin/env python3
"""Stock watcher for used Apple MacBook Pro 14" 2024 M4 10-Core 48GB/1TB on MP.cz."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import sys
import time
from typing import Any
import urllib.error
import urllib.request

BASE_URL = "https://www.mp.cz"
PRODUCT_PREVIEW_URL = f"{BASE_URL}/mp-product-detail/get-product-preview/{{seo_name}}"
STORES_URL = f"{BASE_URL}/api/new/mp-menu/stores/{{seo_name}}/false/true"

SEED_SEOS = [
    "apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-stribrny-b-pouzity-p-303358",
    "apple-macbook-pro-14-2024-m4-10-core-48gb-1tb-vesmirne-cerny-b-pouzity-p-303360",
]

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
DISCORD_USER_AGENT = "mp-macbook-m4-watcher/1.0"
RETRY_DELAYS = (2, 5)


def fetch_json(url: str, retries: int = 3) -> dict[str, Any]:
    """Fetch JSON from MP.cz with browser headers and transient-error retries."""
    headers = {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": "application/json",
        "Accept-Language": "cs-CZ,cs;q=0.9",
    }
    last_error: Exception | None = None

    for attempt in range(retries):
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            retryable = exc.code == 429 or 500 <= exc.code < 600
            if not retryable or attempt >= retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt >= retries - 1:
                raise

        delay = RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]
        time.sleep(delay)

    assert last_error is not None
    raise last_error


def normalize_price(raw_price: Any) -> int | float:
    """Normalize API price to int when whole CZK, otherwise float."""
    if raw_price is None:
        return 0
    if isinstance(raw_price, dict):
        raw_price = raw_price.get("CZK", 0)
    value = float(raw_price)
    if value.is_integer():
        return int(value)
    return round(value, 2)


def format_price(price: int | float) -> str:
    """Format CZK price with space thousands separator."""
    if isinstance(price, float) and not price.is_integer():
        integer_part, frac_part = f"{price:.2f}".split(".")
        grouped = f"{int(integer_part):,}".replace(",", " ")
        return f"{grouped},{frac_part} Kč"
    grouped = f"{int(round(float(price))):,}".replace(",", " ")
    return f"{grouped} Kč"


def normalize_stocks(raw_stocks: dict[str, Any] | None) -> dict[str, Any]:
    """Extract normalized stock fields from MP.cz product preview JSON."""
    stocks = raw_stocks or {}
    return {
        "quantity": int(stocks.get("quantity") or 0),
        "online_quantity": int(stocks.get("online_quantity") or 0),
        "is_on_stock": bool(stocks.get("is_on_stock")),
        "on_stores_count": int(stocks.get("on_stores_count") or 0),
        "is_only_on_offline_stock": bool(stocks.get("is_only_on_offline_stock")),
    }


def is_available(stocks: dict[str, Any] | None) -> bool:
    """Return True if a product is available online OR on at least one physical store."""
    if not stocks:
        return False
    return bool(
        stocks.get("is_on_stock")
        or (stocks.get("quantity") or 0) > 0
        or (stocks.get("online_quantity") or 0) > 0
        or (stocks.get("on_stores_count") or 0) > 0
    )


def fetch_stores(seo_name: str) -> list[str]:
    """Return names of physical MP.cz stores where the product is currently in stock."""
    try:
        data = fetch_json(STORES_URL.format(seo_name=seo_name))
    except Exception as exc:
        print(f"[WARN] Nepodařilo se načíst prodejny pro {seo_name}: {exc}", file=sys.stderr)
        return []

    stores = data.get("stores") or []
    return [
        str(store["name"])
        for store in stores
        if isinstance(store, dict) and store.get("is_product_on_stock") and store.get("name")
    ]


def _build_variant(
    *,
    seo_name: str,
    name: str,
    color: str,
    quality: dict[str, Any] | None,
    raw_price: Any,
    raw_stocks: dict[str, Any] | None,
    fetch_store_list: bool = True,
) -> dict[str, Any]:
    stocks = normalize_stocks(raw_stocks)
    available = is_available(stocks)
    quality_data = quality or {}
    grade = str(quality_data.get("short_name") or "").strip()
    quality_name = str(quality_data.get("name") or "Použitý").strip()
    stores = fetch_stores(seo_name) if (available and fetch_store_list) else []

    return {
        "seo_name": seo_name,
        "name": name,
        "color": color,
        "grade": grade,
        "quality_name": quality_name,
        "price": normalize_price(raw_price),
        "url": f"{BASE_URL}/{seo_name}",
        "stocks": stocks,
        "available": available,
        "stores": stores,
    }


def fetch_variants(seed_seos: list[str]) -> list[dict[str, Any]]:
    """Fetch all color and grade variants discovered from seed MP.cz product SEO names."""
    pending = list(dict.fromkeys(seed_seos))
    fetched_seos: set[str] = set()
    variants_by_seo: dict[str, dict[str, Any]] = {}

    while pending:
        seo = pending.pop(0)
        if seo in fetched_seos:
            continue
        fetched_seos.add(seo)

        data = fetch_json(PRODUCT_PREVIEW_URL.format(seo_name=seo))

        # Automatically follow any additional colors reported by MP.cz.
        for color_entry in data.get("available_colors") or []:
            alt_seo = (color_entry or {}).get("product_seo_name")
            if alt_seo and alt_seo not in fetched_seos and alt_seo not in pending:
                pending.append(alt_seo)

        master = data.get("master_product") or {}
        base_name = str(
            master.get("name")
            or data.get("long_name")
            or data.get("short_name")
            or seo
        ).strip()
        color_info = data.get("color") or {}
        color_label = str(color_info.get("label") or "").strip() or "neznámá"

        used_entries = data.get("used_products_of_same_color") or []
        seen_seed_in_used = False

        for entry in used_entries:
            entry_seo = (entry or {}).get("seo_name")
            if not entry_seo:
                continue
            if entry_seo == seo:
                seen_seed_in_used = True
            if entry_seo in variants_by_seo:
                continue
            variants_by_seo[entry_seo] = _build_variant(
                seo_name=entry_seo,
                name=base_name,
                color=color_label,
                quality=entry.get("quality"),
                raw_price=entry.get("price"),
                raw_stocks=entry.get("stocks"),
            )

        # Fallback when used_products_of_same_color is empty or omits the fetched product.
        if (not used_entries or not seen_seed_in_used) and seo not in variants_by_seo:
            variants_by_seo[seo] = _build_variant(
                seo_name=seo,
                name=base_name,
                color=color_label,
                quality=data.get("quality"),
                raw_price=data.get("price"),
                raw_stocks=data.get("stocks"),
            )

    return sorted(
        variants_by_seo.values(),
        key=lambda v: (v["color"], v["grade"], v["seo_name"]),
    )


def load_state(path: Path) -> dict[str, dict[str, Any]]:
    """Load previous stock state JSON; return empty dict if absent or unreadable."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[WARN] Nepodařilo se načíst stav z {path}: {exc}", file=sys.stderr)
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def save_state(path: Path, state: dict[str, dict[str, Any]]) -> None:
    """Persist current stock state as UTF-8 JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build_current_state(variants: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Build compact deduplication state mapping for all currently available variants."""
    state: dict[str, dict[str, Any]] = {}
    for variant in variants:
        if not variant["available"]:
            continue
        stocks = variant["stocks"]
        state[variant["seo_name"]] = {
            "price": variant["price"],
            "quantity": stocks["quantity"],
            "online_quantity": stocks["online_quantity"],
            "on_stores_count": stocks["on_stores_count"],
        }
    return state


def select_alerts(
    variants: list[dict[str, Any]],
    prev_state: dict[str, dict[str, Any]],
) -> list[tuple[dict[str, Any], str]]:
    """Select variants that should trigger notifications compared to previous state."""
    alerts: list[tuple[dict[str, Any], str]] = []
    for variant in variants:
        if not variant["available"]:
            continue
        seo = variant["seo_name"]
        stocks = variant["stocks"]
        prev = prev_state.get(seo)

        if prev is None:
            alerts.append((variant, "Nově skladem!"))
            continue

        reasons: list[str] = []
        prev_price = prev.get("price")
        if prev_price is not None and variant["price"] < prev_price:
            reasons.append(f"Sleva z {format_price(prev_price)}")
        if prev.get("online_quantity", 0) == 0 and stocks.get("online_quantity", 0) > 0:
            reasons.append("Nově dostupné i online (e-shop)")

        if reasons:
            alerts.append((variant, " • ".join(reasons)))

    return alerts


def format_condition(variant: dict[str, Any]) -> str:
    """Format product condition/grade label in Czech."""
    quality_name = variant.get("quality_name") or "Použitý"
    grade = variant.get("grade") or ""
    if grade:
        return f"{quality_name} – kat. {grade}"
    return quality_name


def format_stock_summary(variant: dict[str, Any]) -> str:
    """Format online, store, and total availability summary in Czech."""
    stocks = variant["stocks"]
    online_qty = stocks["online_quantity"]
    qty = stocks["quantity"]
    on_stores = stocks["on_stores_count"]
    stores = variant.get("stores") or []

    parts: list[str] = []
    if online_qty > 0:
        parts.append(f"Online (e-shop): {online_qty} ks")
    else:
        parts.append("Pouze na prodejně (online: 0 ks)")

    parts.append(f"Celkem: {qty} ks | Prodejny: {on_stores}")
    if stores:
        parts.append(f"Pobočky: {', '.join(stores)}")

    return "\n".join(parts)


def build_discord_payload(alerts: list[tuple[dict[str, Any], str]]) -> dict[str, Any]:
    """Build Discord webhook payload with rich embeds."""
    now_iso = datetime.now(timezone.utc).isoformat()
    embeds: list[dict[str, Any]] = []

    for variant, reason in alerts[:10]:
        grade_part = f", kat. {variant['grade']}" if variant.get("grade") else ""
        title = f"{reason}: {variant['name']} ({variant['color']}{grade_part})"
        embeds.append(
            {
                "title": title[:256],
                "url": variant["url"],
                "color": 0x2ECC71,
                "fields": [
                    {"name": "Cena", "value": format_price(variant["price"]), "inline": True},
                    {"name": "Stav", "value": format_condition(variant), "inline": True},
                    {"name": "Barva", "value": str(variant["color"]), "inline": True},
                    {"name": "Sklad", "value": format_stock_summary(variant)[:1024], "inline": False},
                ],
                "timestamp": now_iso,
                "footer": {"text": "MP.cz MacBook Pro M4 Watcher"},
            }
        )

    return {
        "content": f"Nalezeno {len(alerts)} upozornění na MP.cz!" if len(alerts) > 1 else None,
        "embeds": embeds,
    }


def build_telegram_message(alerts: list[tuple[dict[str, Any], str]]) -> str:
    """Build HTML-escaped Telegram message for stock alerts."""
    blocks: list[str] = []
    for variant, reason in alerts:
        esc_reason = html.escape(reason, quote=True)
        esc_name = html.escape(variant["name"], quote=True)
        esc_color = html.escape(str(variant["color"]), quote=True)
        esc_condition = html.escape(format_condition(variant), quote=True)
        esc_price = html.escape(format_price(variant["price"]), quote=True)
        esc_stock = html.escape(format_stock_summary(variant), quote=True)
        esc_url = html.escape(variant["url"], quote=True)

        blocks.append(
            "\n".join(
                [
                    f"<b>🟢 {esc_reason}</b>",
                    f"<b>{esc_name}</b>",
                    f"Cena: <b>{esc_price}</b> | Barva: {esc_color}",
                    f"Stav: {esc_condition}",
                    esc_stock,
                    f'<a href="{esc_url}">Otevřít na MP.cz</a>',
                ]
            )
        )

    return "\n\n".join(blocks)


def build_test_discord_payload() -> dict[str, Any]:
    """Build a Discord test webhook payload."""
    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "embeds": [
            {
                "title": "Test notifikace – MP.cz MacBook Pro M4 Watcher",
                "description": (
                    "Notifikace na Discord jsou správně nastavené. "
                    "Jakmile se objeví skladem jakákoliv varianta Apple MacBook Pro 14\" 2024 "
                    "M4 10-Core 48GB/1TB (stříbrná/černá, kat. A/B/C), přijde ti upozornění sem."
                ),
                "url": f"{BASE_URL}/{SEED_SEOS[0]}",
                "color": 0x3498DB,
                "timestamp": now_iso,
                "footer": {"text": "MP.cz MacBook Pro M4 Watcher (test)"},
            }
        ]
    }


def build_test_telegram_message() -> str:
    """Build a Telegram HTML test notification message."""
    url = html.escape(f"{BASE_URL}/{SEED_SEOS[0]}", quote=True)
    return "\n".join(
        [
            "<b>Test notifikace – MP.cz MacBook Pro M4 Watcher</b>",
            "Notifikace na Telegram jsou správně nastavené.",
            html.escape(
                'Sleduji všech 6 variant Apple MacBook Pro 14" 2024 M4 10-Core 48GB/1TB '
                "(stříbrná/černá, kat. A/B/C, online i prodejny).",
                quote=True,
            ),
            f'<a href="{url}">Sledovaný produkt na MP.cz</a>',
        ]
    )


def post_json(url: str, payload: dict[str, Any], user_agent: str) -> None:
    """Send HTTP POST with JSON payload."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": user_agent,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"Neočekávaný HTTP status {resp.status}")


def send_discord(webhook_url: str, payload: dict[str, Any]) -> None:
    """Send webhook message to Discord using a non-urllib User-Agent."""
    # Strip null content so Discord accepts the payload cleanly.
    cleaned = {k: v for k, v in payload.items() if v is not None}
    post_json(webhook_url, cleaned, user_agent=DISCORD_USER_AGENT)


def send_telegram(bot_token: str, chat_id: str, message_html: str) -> None:
    """Send HTML notification message via Telegram Bot API."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message_html,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    post_json(url, payload, user_agent=DISCORD_USER_AGENT)


def get_webhook_config() -> tuple[str, str, str]:
    """Read Discord/Telegram settings from environment variables."""
    discord_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if bool(tg_token) ^ bool(tg_chat_id):
        print(
            "[WARN] Telegram vyžaduje oba secrets: TELEGRAM_BOT_TOKEN i TELEGRAM_CHAT_ID.",
            file=sys.stderr,
        )
    return discord_url, tg_token, tg_chat_id


def write_github_output(state_changed: bool, in_stock_count: int) -> None:
    """Write workflow outputs to GITHUB_OUTPUT when running in GitHub Actions."""
    output_path = os.environ.get("GITHUB_OUTPUT")
    if not output_path:
        return
    with open(output_path, "a", encoding="utf-8") as fh:
        fh.write(f"state_changed={'true' if state_changed else 'false'}\n")
        fh.write(f"in_stock_count={in_stock_count}\n")


def print_status_summary(variants: list[dict[str, Any]]) -> None:
    """Print concise Czech status summary of all checked variants."""
    print(f"Zkontrolováno variant: {len(variants)}")
    for variant in variants:
        stocks = variant["stocks"]
        status = "SKLADEM" if variant["available"] else "vyprodáno"
        grade = variant["grade"] or "?"
        store_info = f", prodejny: {', '.join(variant['stores'])}" if variant["stores"] else ""
        print(
            f" - [{status}] {variant['color']} | kat. {grade} | {format_price(variant['price'])} "
            f"| online={stocks['online_quantity']}, celkem={stocks['quantity']}, "
            f"prodejen={stocks['on_stores_count']}{store_info} | {variant['seo_name']}"
        )


def dispatch_notifications(
    *,
    discord_payload: dict[str, Any],
    telegram_html: str,
    dry_run: bool,
    is_test: bool,
) -> tuple[bool, bool]:
    """Send configured notifications.

    Returns (any_channel_configured, any_send_succeeded_or_dry_run_ok) and
    raises/logs failures cleanly.
    """
    discord_url, tg_token, tg_chat_id = get_webhook_config()
    has_discord = bool(discord_url)
    has_telegram = bool(tg_token and tg_chat_id)
    any_configured = has_discord or has_telegram

    if dry_run:
        print("\n=== DRY-RUN: Discord payload ===")
        print(json.dumps({k: v for k, v in discord_payload.items() if v is not None}, ensure_ascii=False, indent=2))
        print("\n=== DRY-RUN: Telegram HTML ===")
        print(telegram_html)
        return any_configured, True

    if not any_configured:
        msg = (
            "Není nastaven žádný notifikační kanál. Přidej GitHub Actions secret "
            "DISCORD_WEBHOOK_URL nebo dvojici TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID."
        )
        if is_test:
            print(f"[ERROR] {msg}", file=sys.stderr)
            return False, False
        print(f"[WARN] Upozornění vyvoláno, ale: {msg}", file=sys.stderr)
        return False, False

    succeeded = 0
    failed = 0

    if has_discord:
        try:
            send_discord(discord_url, discord_payload)
            print("[OK] Discord notifikace odeslána.")
            succeeded += 1
        except Exception as exc:
            print(f"[ERROR] Odeslání na Discord selhalo: {exc}", file=sys.stderr)
            failed += 1

    if has_telegram:
        try:
            send_telegram(tg_token, tg_chat_id, telegram_html)
            print("[OK] Telegram notifikace odeslána.")
            succeeded += 1
        except Exception as exc:
            print(f"[ERROR] Odeslání na Telegram selhalo: {exc}", file=sys.stderr)
            failed += 1

    if is_test:
        return True, (failed == 0 and succeeded > 0)
    return True, (succeeded > 0)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Kontrola dostupnosti MacBook Pro 14\" M4 48GB/1TB na MP.cz"
    )
    parser.add_argument(
        "--state-file",
        type=Path,
        default=Path(".mp_state.json"),
        help="Cesta k souboru se stavem pro deduplikaci upozornění.",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Odešle testovací notifikaci na nastavený Discord/Telegram webhook.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Neodesílá HTTP požadavky na webhooky ani neukládá stavový soubor.",
    )
    parser.add_argument(
        "--simulate-seo",
        default=None,
        help="Nahradí sledované produkty jedním zadaným seo_name (pro testování parsování).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.test:
        discord_payload = build_test_discord_payload()
        telegram_html = build_test_telegram_message()
        _, ok = dispatch_notifications(
            discord_payload=discord_payload,
            telegram_html=telegram_html,
            dry_run=args.dry_run,
            is_test=True,
        )
        return 0 if ok else 1

    seed_seos = [args.simulate_seo] if args.simulate_seo else SEED_SEOS
    try:
        variants = fetch_variants(seed_seos)
    except Exception as exc:
        print(f"[ERROR] Nepodařilo se načíst data z MP.cz: {exc}", file=sys.stderr)
        write_github_output(state_changed=False, in_stock_count=0)
        return 1

    print_status_summary(variants)

    prev_state = load_state(args.state_file)
    current_state = build_current_state(variants)
    alerts = select_alerts(variants, prev_state)
    in_stock_count = len(current_state)
    state_changed = current_state != prev_state

    if alerts:
        print(f"\nDetekováno {len(alerts)} upozornění:")
        for variant, reason in alerts:
            print(f" * {reason}: {variant['name']} ({variant['color']}, kat. {variant['grade']}) – {format_price(variant['price'])}")

        discord_payload = build_discord_payload(alerts)
        telegram_html = build_telegram_message(alerts)
        any_configured, sent_ok = dispatch_notifications(
            discord_payload=discord_payload,
            telegram_html=telegram_html,
            dry_run=args.dry_run,
            is_test=False,
        )

        if not args.dry_run:
            if any_configured and not sent_ok:
                # Do not advance state so the next run retries delivery.
                write_github_output(state_changed=False, in_stock_count=in_stock_count)
                return 1
            if any_configured and sent_ok and state_changed:
                save_state(args.state_file, current_state)
            elif not any_configured:
                # Keep previous state until a notification channel is configured.
                state_changed = False
    else:
        print("\nŽádné nové upozornění.")
        if not args.dry_run and state_changed:
            save_state(args.state_file, current_state)

    if args.dry_run:
        state_changed = False

    write_github_output(state_changed=state_changed, in_stock_count=in_stock_count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
