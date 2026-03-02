# tg-sync

🚀 Telepítés más gépen:
git clone https://github.com/awexco/Forex.git
cd Forex
./install.sh
tg-sync setup
tg-sync web

Telegram csatornák szinkronizálása és osztályozása webes felületen keresztül.

## Funkciók

- ✅ Telegram üzenetek szinkronizálása (szöveg, idézett szöveg, média típus)
- ✅ Web UI csatornák osztályozásához (Új / Aktív / Archív)
- ✅ Előnézet: utolsó üzenetek megtekintése osztályozás előtt
- ✅ Részletes nézet: teljes üzenetek dátum szerint
- ✅ SQLite adatbázis WAL módban (több olvasó)
- ✅ Automatikus venv létrehozás
- ✅ Realtime polling (5 másodperces ellenőrzés)

## Telepítés

```bash
cd /root/.openclaw/workspace
./install.sh
```

## Használat

### 1. Bejelentkezés

```bash
tg-sync setup
```

Add meg a Telegram API ID-t és HASH-t (szerezd a [my.telegram.org](https://my.telegram.org)-on).

### 2. Szinkronizálás

```bash
# Összes csatorna (utolsó 7 nap)
tg-sync sync

# Konkrét csatorna
tg-sync sync --channel 123456789

# Teljes szinkronizálás (2024.01.01-től)
tg-sync sync --channel 123456789 --full
```

### 3. Web UI

```bash
tg-sync web
```

Nyisd meg: http://localhost:5000

### 4. Státusz

```bash
tg-sync status
```

## Web UI használat

1. **Csatornák listája** — Lásd az összes csatornát előnézettel
2. **Részletek** — Kattints egy csatornára a teljes üzenetekért
3. **Aktiválás** — Kattints az "Aktivál" gombra:
   - Elindul a szinkronizálás 2024.01.01-től
   - Progress bar mutatja az állapotot
   - Végén realtime módba kapcsol
4. **Archiválás** — Érdektelen csatornák kizárása

## Projekt struktúra

```
tg_sync/
├── __init__.py
├── cli.py           # CLI belépési pont
├── db.py            # SQLite adatbázis műveletek
├── sync.py          # Telegram szinkronizáció
├── config.json      # API hitelesítő adatok
├── db/              # Adatbázis fájlok
│   ├── tg.db
│   └── sync_status.json
└── web/
    ├── __init__.py
    └── app.py       # Flask web UI
```

## Követelmények

- Python ≥ 3.10
- Telethon (Telegram API)
- Flask

## Licenc

MIT
