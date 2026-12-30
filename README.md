# MP.cz MacBook Pro M4 Watcher (16" priorita + 14")

Automatický hlídač dostupnosti **všech MacBook Pro M4 (16" i 14")** na **Mobil Pohotovosti (MP.cz)**. Běží zdarma 24/7 na GitHub Actions bez externích knihoven (pouze standardní Python 3) a bez spotřeby AI kvóty.

## Co hlídá

Skript každých ~15 minut prohledává celou kategorii **MacBook Pro M4** na MP.cz (všechny konfigurace M4 / M4 Pro / M4 Max, všechny kapacity RAM/SSD, všechny barvy i stavy A/B/C, včetně nově přidaných kusů):

- **⭐ PRIORITA 16"** — všechny 16" MacBook Pro M4 Pro / M4 Max (v notifikacích se řadí na první místo a jsou zvýrazněny štítkem `⭐ PRIORITA 16"`).
- **💻 14"** — všechny 14" MacBook Pro M4 / M4 Pro / M4 Max.
- **💻 Air 13"** — **Apple MacBook Air 13" 2025, M4 10-Core 32GB/1TB** (všechny 4 barvy × stavy A/B/C = 12 variant: stříbrná, hvězdně bílá, temně inkoustová, nebesky modrá).

**Notifikační filtr:** upozornění chodí **pouze pro konfigurace s ≥ 32 GB RAM** (32 / 36 / 48 / 64 GB), aby tě nerušily běžné 16 GB a 24 GB kusy. Lze změnit přes parametr `--min-ram-gb` (`0` = vypnout filtr).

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

## Přesné spouštění každých 15 minut (`cron-job.org`)

GitHub Actions u veřejných repozitářů občas plánovač (`schedule`) zpožďuje nebo přeskakuje (místo 15 minut může běžet až za několik hodin). Pokud chceš **spolehlivou kontrolu každých 15 minut**, můžeš zdarma použít [cron-job.org](https://cron-job.org/), který přes GitHub API okamžitě spustí `workflow_dispatch`:

1. **Vytvoř omezený GitHub token (Fine-grained PAT):**
   - Otevři **GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
   - **Token name:** `mp-watcher-cron`
   - **Repository access:** vyber *Only select repositories* → `ItxFilas/mp-macbook-m4-watcher`.
   - **Permissions → Repository permissions → Actions:** nastav na **`Read and write`** (nic jiného nepotřebuje).
   - Klikni **Generate token** a zkopíruj ho.
2. **Nastav úlohu na [cron-job.org](https://cron-job.org/):**
   - **Title:** `MP.cz MacBook Pro M4 Watcher`
   - **URL:** `https://api.github.com/repos/ItxFilas/mp-macbook-m4-watcher/actions/workflows/check-stock.yml/dispatches`
   - **Execution schedule:** každých **15 minut** (`Every 15 minutes`).
   - **Advanced → Request method:** **`POST`**
   - **Headers:**
     - `Accept`: `application/vnd.github+json`
     - `Authorization`: `Bearer <TVUJ_GITHUB_TOKEN>`
     - `X-GitHub-Api-Version`: `2022-11-28`
     - `User-Agent`: `cron-job-org`
   - **Request body:**
     ```json
     {"ref":"main"}
     ```
   - Klikni **Create** (očekávaná odpověď při testu je `HTTP 204 No Content`).

Vestavěný GitHub `schedule` (`*/15 * * * *`) zůstává v repozitáři jako záloha.

## Poznámky

- **Veřejný repozitář:** Při intervalu každých 15 minut má veřejný repozitář GitHub Actions zdarma bez limitu (soukromý má limit 2 000 min/měsíc). Webhooky a tokeny jsou uložené šifrovaně v GitHub Actions Secrets.
- **Pauza po 60 dnech:** Po 60 dnech bez commitu GitHub vestavěný plánovač pozastaví a pošle e-mail (externí `cron-job.org` volání přes `workflow_dispatch` ale běží dál, nebo stačí v záložce **Actions** kliknout na **Enable workflow**).
