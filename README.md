# MP.cz MacBook Pro M4 Watcher (16" priorita + 14")

Automatický hlídač dostupnosti **všech MacBook Pro M4 (16" i 14")** na **Mobil Pohotovosti (MP.cz)**. Běží zdarma 24/7 na GitHub Actions bez externích knihoven (pouze standardní Python 3) a bez spotřeby AI kvóty.

## Co hlídá

Skript každých ~10 minut prohledává celou kategorii **MacBook Pro M4** na MP.cz (všechny konfigurace M4 / M4 Pro / M4 Max, všechny kapacity RAM/SSD, všechny barvy i stavy A/B/C, včetně nově přidaných kusů):

- **⭐ PRIORITA 16"** — všechny 16" MacBook Pro M4 Pro / M4 Max (v notifikacích se řadí na první místo a jsou zvýrazněny štítkem `⭐ PRIORITA 16"`).
- **💻 14"** — všechny 14" MacBook Pro M4 / M4 Pro / M4 Max.

Detekuje jak **online sklad (e-shop)**, tak kusy dostupné **pouze na prodejně** (včetně výpisu konkrétních poboček). Díky ukládání stavu do GitHub Actions cache neposílá duplicitní zprávy — upozorní jen když:

- se jakákoliv konfigurace **nově objeví skladem** (online nebo na prodejně),
- dojde ke **snížení ceny**,
- se kus dostupný jen na prodejně stane **dostupným i online**.

## Nastavení notifikací (Discord nebo Telegram)

V repozitáři pod **Settings → Secrets and variables → Actions**:

- **Telegram**: `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`
- **Discord**: `DISCORD_WEBHOOK_URL`

## Test na jedno kliknutí

1. Přejdi do **Actions → Check MP.cz MacBook Pro M4 Stock**.
2. Klikni na **Run workflow**, zaškrtni **`Poslat testovací zprávu na Discord/Telegram`** a potvrď.

Lokální testy:

```bash
python3 check_stock.py --dry-run
python3 -m unittest -v test_check_stock.py
```

## Poznámky

- **Veřejný repozitář:** Při intervalu každých 10 minut má veřejný repozitář GitHub Actions zdarma bez limitu (soukromý má limit 2 000 min/měsíc). Webhooky a tokeny jsou uložené šifrovaně v GitHub Actions Secrets.
- **Zpoždění plánovače (cron):** GitHub Actions může mít ve špičce odchylku pár minut (typicky 10–25 min).
- **Pauza po 60 dnech:** Po 60 dnech bez commitu GitHub plánovač pozastaví a pošle e-mail (pak stačí v záložce **Actions** kliknout na **Enable workflow**).
