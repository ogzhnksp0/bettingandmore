#!/usr/bin/env python3
"""
Günlük bahis bülteni güncelleyici (The Odds API -> bulten.json).
Hiçbir harici pip paketi gerektirmez (sadece Python standart kütüphanesi).

Kullanım:
  ODDS_API_KEY="ANAHTARINIZ" python3 guncelle_bulten.py

GitHub Actions'ta çalıştırmak için Repo -> Settings -> Secrets -> Actions
bölümüne ODDS_API_KEY eklemeniz yeterlidir.
"""
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

OUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bulten.json")

# İzlenecek ligler (The Odds API sport keys)
SPORTS = [
    ("soccer_turkey_super_league", "Süper Lig"),
    ("soccer_epl", "İngiltere Premier"),
    ("soccer_spain_la_liga", "İspanya La Liga"),
    ("soccer_italy_serie_a", "İtalya Serie A"),
    ("soccer_germany_bundesliga", "Almanya Bundesliga"),
    ("soccer_france_ligue_one", "Fransa Ligue 1"),
    ("soccer_portugal_primeira_liga", "Portekiz Primeira"),
    ("soccer_uefa_champs_league", "Şampiyonlar Ligi"),
    ("soccer_uefa_europa_league", "Avrupa Ligi"),
]

def fetch_sport(sport_key: str, api_key: str):
    params = urllib.parse.urlencode({
        "apiKey": api_key,
        "regions": "eu",
        "markets": "h2h",
        "oddsFormat": "decimal",
    })
    url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "BahisLab-Updater/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def avg_h2h_odds(event: dict):
    home = event["home_team"]
    away = event["away_team"]
    h_vals, d_vals, a_vals = [], [], []
    for bm in event.get("bookmakers", []):
        for market in bm.get("markets", []):
            if market.get("key") != "h2h":
                continue
            for out in market.get("outcomes", []):
                name = out.get("name")
                price = out.get("price")
                if not isinstance(price, (int, float)) or price <= 1.0:
                    continue
                if name == home:
                    h_vals.append(price)
                elif name == away:
                    a_vals.append(price)
                elif name == "Draw":
                    d_vals.append(price)
    if not (h_vals and d_vals and a_vals):
        return None
    return (
        round(sum(h_vals) / len(h_vals), 2),
        round(sum(d_vals) / len(d_vals), 2),
        round(sum(a_vals) / len(a_vals), 2),
    )

def to_istanbul_time(iso_utc: str):
    dt_utc = datetime.datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    tz_tr = datetime.timezone(datetime.timedelta(hours=3))
    dt_tr = dt_utc.astimezone(tz_tr)
    return dt_tr

def main():
    api_key = os.environ.get("ODDS_API_KEY", "").strip()
    if not api_key:
        print("UYARI: ODDS_API_KEY tanımlı değil. Mevcut bulten.json korundu.", file=sys.stderr)
        return 0

    tz_tr = datetime.timezone(datetime.timedelta(hours=3))
    now_tr = datetime.datetime.now(tz_tr)
    today_date = now_tr.date()
    end_date = today_date + datetime.timedelta(days=1)

    matches = []
    idx = 1
    for sport_key, league_label in SPORTS:
        try:
            events = fetch_sport(sport_key, api_key)
        except Exception as exc:
            print(f"{sport_key} alınamadı: {exc}", file=sys.stderr)
            continue

        for ev in events:
            dt_tr = to_istanbul_time(ev["commence_time"])
            if not (today_date <= dt_tr.date() <= end_date):
                continue
            odds = avg_h2h_odds(ev)
            if not odds:
                continue
            ms1, msx, ms2 = odds
            # Normalize implied probabilities
            inv_sum = (1 / ms1) + (1 / msx) + (1 / ms2)
            p1, px, p2 = (1 / ms1) / inv_sum, (1 / msx) / inv_sum, (1 / ms2) / inv_sum
            candidates = [("MS 1", ms1, p1), ("MS X", msx, px), ("MS 2", ms2, p2)]
            best_pick, best_odd, best_prob = max(candidates, key=lambda x: x[2])

            # Simple approximate xG from implied probabilities
            home_xg = round(max(0.5, min(3.0, 0.7 + p1 * 2.1)), 2)
            away_xg = round(max(0.5, min(3.0, 0.7 + p2 * 2.1)), 2)

            matches.append({
                "id": f"auto_{idx}",
                "time": dt_tr.strftime("%H:%M"),
                "league": league_label,
                "home": ev["home_team"],
                "away": ev["away_team"],
                "source": "Global Ort.",
                "featured": best_prob >= 0.52,
                "pick": best_pick,
                "pickOdd": best_odd,
                "odds1X2": {"ms1": ms1, "msx": msx, "ms2": ms2},
                "xg": {"h": home_xg, "a": away_xg},
                "selected": best_prob >= 0.55 and idx <= 8,
            })
            idx += 1

    if not matches:
        print("Bugün için uygun maç bulunamadı; mevcut bulten.json korundu.")
        return 0

    matches.sort(key=lambda m: m["time"])
    payload = {
        "updated_at": now_tr.isoformat(timespec="seconds"),
        "label": now_tr.strftime("%d.%m.%Y"),
        "source_note": "The Odds API (küresel ortalama oranlar)",
        "matches": matches[:25],
    }
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"OK: {len(payload['matches'])} maç bulten.json dosyasına yazıldı.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
