# MP.cz MacBook Pro 14" M4 48GB/1TB Watcher

Automatický hlídač dostupnosti použitého **Apple MacBook Pro 14" 2024, M4 10-Core 48GB/1TB** na **Mobil Pohotovosti (MP.cz)**. Běží zdarma 24/7 na GitHub Actions bez jakýchkoliv externích knihoven (pouze standardní Python 3) a bez spotřeby AI kvóty.

## Co hlídá

Skript kontroluje **všech 6 variant** (a automaticky sleduje i případné nově přidané barvy):

- **Stříbrná**: stav A (38 090 Kč), stav B (36 990 Kč), stav C (31 390 Kč)
- **Vesmírně černá**: stav A (38 090 Kč), stav B (36 990 Kč), stav C (31 390 Kč)

Detekuje jak **online sklad (e-shop)**, tak kusy dostupné **pouze na prodejně** (včetně výpisu konkrétních poboček). Díky ukládání stavu do GitHub Actions cache neposílá duplicitní zprávy — upozorní jen když:

- se varianta **nově objeví skladem** (online nebo na prodejně),
- dojde ke **snížení ceny**,
- se kus dostupný jen na prodejně stane **dostupným i online**.

## Nastavení notifikací (Discord nebo Telegram)

Otevři na GitHubu **Settings → Secrets and variables → Actions → New repository secret**:

### Varianta A: Discord webhook (nejrychlejší)

1. V Discordu otevři nastavení kanálu → **Integrations → Webhooks → New Webhook**.
2. Zkopíruj **Webhook URL**.
3. Na GitHubu přidej secret:
   - Name: `DISCORD_WEBHOOK_URL`
   - Secret: zkopírovaná webhook URL

### Varianta B: Telegram bot

1. V Telegramu napiš `@BotFather` příkaz `/newbot` a zkopíruj vygenerovaný token.
2. Pošli svému novému botovi libovolnou zprávu a zjisti své `chat_id` (např. přes `@userinfobot` nebo `https://api.telegram.org/bot<TOKEN>/getUpdates`).
3. Na GitHubu přidej dva secrets:
   - `TELEGRAM_BOT_TOKEN`: token od BotFathera
   - `TELEGRAM_CHAT_ID`: tvé číselné `chat_id`

Můžeš nastavit i oba kanály najednou — zpráva přijde do obou.

## Test na jedno kliknutí

1. Přejdi do záložky **Actions → Check MP.cz MacBook Pro M4 Stock**.
2. Klikni na **Run workflow**.
3. Zaškrtni **`Poslat testovací zprávu na Discord/Telegram`** a potvrď **Run workflow**.

Lokálně lze skript spustit i přes:

```bash
python3 check_stock.py --dry-run
python3 check_stock.py --dry-run --simulate-seo apple-macbook-pro-14-2024-m4-10-core-16gb-512gb-stribrny-pouzity-kat-b-p-265303
python3 -m unittest -v test_check_stock.py
```

## Poznámky

- **Proč je repozitář veřejný:** Při intervalu každých 10 minut (~4 320 minut měsíčně) přesahuje soukromý repozitář bezplatný limit 2 000 minut/měsíc. Veřejný repozitář má GitHub Actions **zdarma bez limitu**. Všechny webhook URL a tokeny zůstávají šifrované v GitHub Actions Secrets a nejsou nikde v kódu.
- **Zpoždění plánovače (cron):** GitHub Actions může mít u `schedule` triggeru při špičce odchylku několik minut (typicky 10–25 min místo přesně 10 min).
- **Pauza po 60 dnech:** Pokud repozitář 60 dní nemá žádný commit, GitHub naplánované workflow automaticky pozastaví a pošle ti e-mail (pak stačí v záložce **Actions** kliknout na **Enable workflow**).
