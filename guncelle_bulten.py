#!/usr/bin/env python3
"""
Günlük bahis bülteni güncelleyici (API-Football / api-sports.io -> bulten.json).
Hiçbir harici pip paketi gerektirmez (sadece Python standart kütüphanesi).

Kullanım (Önerilen - API-Football):
  API_FOOTBALL_KEY="ANAHTARINIZ" python3 guncelle_bulten.py

GitHub Actions için:
  Repo -> Settings -> Secrets and variables -> Actions
  New repository secret:
    Name:  API_FOOTBALL_KEY
    Value: api-sports.io panelinizdeki API anahtarı
"""
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

OUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bulten.json")
TZ_TR = datetime.timezone(datetime.timedelta(hours=3))

# API-Football öncelikli lig ID'leri (geniş kapsam için None da bırakılabilir)
PRIORITY_LEAGUES = {
    203,  # Süper Lig
    204,  # 1. Lig
    206,  # Türkiye Kupası
    39,   # İngiltere Premier Lig
    140,  # İspanya La Liga
    135,  # İtalya Serie A
    78,   # Almanya Bundesliga
    61,   # Fransa Ligue 1
    94,   # Portekiz Primeira Liga
    88,   # Hollanda Eredivisie
    2,    # UEFA Şampiyonlar Ligi
    3,    # UEFA Avrupa Ligi
    848,  # UEFA Konferans Ligi
    137,  # İtalya Kupası
    143,  # İspanya Kral Kupası
    547,  # İtalya Süper Kupası
}


def api_football_get(path: str, params: dict, api_key: str) -> dict:
    qs = urllib.parse.urlencode(params)
    url = f"https://v3.football.api-sports.io{path}?{qs}"
    req = urllib.request.Request(
        url,
        headers={
            "x-apisports-key": api_key,
            "User-Agent": "BahisLab-Updater/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_1x2_from_odds_item(item: dict):
    """API-Football /odds cevabından ortalama MS 1 / X / 2 oranlarını çıkarır."""
    h_vals, d_vals, a_vals = [], [], []
    for bm in item.get("bookmakers", []):
        for bet in bm.get("bets", []):
            name = (bet.get("name") or "").lower()
            if bet.get("id") != 1 and "match winner" not in name:
                continue
            for v in bet.get("values", []):
                val_name = str(v.get("value", "")).strip().lower()
                try:
                    odd = float(v.get("odd"))
                except (TypeError, ValueError):
                    continue
                if odd <= 1.0:
                    continue
                if val_name == "home":
                    h_vals.append(odd)
                elif val_name == "draw":
                    d_vals.append(odd)
                elif val_name == "away":
                    a_vals.append(odd)
    if not (h_vals and d_vals and a_vals):
        return None
    return (
        round(sum(h_vals) / len(h_vals), 2),
        round(sum(d_vals) / len(d_vals), 2),
        round(sum(a_vals) / len(a_vals), 2),
    )


def fetch_from_api_football(api_key: str):
    now_tr = datetime.datetime.now(TZ_TR)
    date_str = now_tr.strftime("%Y-%m-%d")

    # 1) Günün maçlarını tek istekte al
    fix_resp = api_football_get(
        "/fixtures",
        {"date": date_str, "timezone": "Europe/Istanbul"},
        api_key,
    )
    fixtures = fix_resp.get("response", [])
    if not fixtures:
        print(f"API-Football: {date_str} için maç bulunamadı.", file=sys.stderr)
        return []

    fix_map = {}
    for f in fixtures:
        fid = f.get("fixture", {}).get("id")
        if fid:
            fix_map[fid] = f

    # 2) Günün 1X2 oranlarını sayfalı çek (ücretsiz kotayı korumak için max 4 sayfa)
    odds_by_fixture = {}
    for page in range(1, 5):
        odds_resp = api_football_get(
            "/odds",
            {"date": date_str, "bet": 1, "page": page},
            api_key,
        )
        items = odds_resp.get("response", [])
        for it in items:
            fid = it.get("fixture", {}).get("id")
            if fid and fid in fix_map:
                res = extract_1x2_from_odds_item(it)
                if res:
                    odds_by_fixture[fid] = res
        total_pages = odds_resp.get("paging", {}).get("total", 1)
        if page >= total_pages:
            break

    matches = []
    idx = 1
    for fid, res in odds_by_fixture.items():
        f = fix_map[fid]
        ms1, msx, ms2 = res
        league_obj = f.get("league", {})
        league_id = league_obj.get("id")
        league_name = league_obj.get("name", "Futbol")
        home_team = f.get("teams", {}).get("home", {}).get("name", "Ev")
        away_team = f.get("teams", {}).get("away", {}).get("name", "Dep")
        iso_date = f.get("fixture", {}).get("date", "")
        try:
            dt_tr = datetime.datetime.fromisoformat(iso_date.replace("Z", "+00:00")).astimezone(TZ_TR)
            time_str = dt_tr.strftime("%H:%M")
        except Exception:
            time_str = "20:00"

        inv_sum = (1 / ms1) + (1 / msx) + (1 / ms2)
        p1, px, p2 = (1 / ms1) / inv_sum, (1 / msx) / inv_sum, (1 / ms2) / inv_sum
        best_pick, best_odd, best_prob = max(
            [("MS 1", ms1, p1), ("MS X", msx, px), ("MS 2", ms2, p2)],
            key=lambda x: x[2],
        )

        home_xg = round(max(0.5, min(3.0, 0.7 + p1 * 2.1)), 2)
        away_xg = round(max(0.5, min(3.0, 0.7 + p2 * 2.1)), 2)

        matches.append({
            "id": f"af_{fid}",
            "time": time_str,
            "league": league_name,
            "home": home_team,
            "away": away_team,
            "source": "API-Football",
            "featured": (league_id in PRIORITY_LEAGUES) or (best_prob >= 0.56),
            "pick": best_pick,
            "pickOdd": best_odd,
            "odds1X2": {"ms1": ms1, "msx": msx, "ms2": ms2},
            "xg": {"h": home_xg, "a": away_xg},
            "selected": False,
            "_priority": 0 if league_id in PRIORITY_LEAGUES else 1,
            "_prob": best_prob,
        })
        idx += 1

    # Öncelikli ligleri ve yüksek güvenli maçları öne al
    matches.sort(key=lambda m: (m["_priority"], -m["_prob"], m["time"]))
    matches = matches[:25]
    for i, m in enumerate(matches):
        m["selected"] = i < 6 and m["_prob"] >= 0.50
        m.pop("_priority", None)
        m.pop("_prob", None)

    return matches


def main():
    af_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not af_key:
        print(
            "UYARI: API_FOOTBALL_KEY tanımlı değil. Mevcut bulten.json korundu.",
            file=sys.stderr,
        )
        return 0

    now_tr = datetime.datetime.now(TZ_TR)
    matches = fetch_from_api_football(af_key)
    if not matches:
        print("Uygun oranlı maç bulunamadı; mevcut bulten.json korundu.")
        return 0

    payload = {
        "updated_at": now_tr.isoformat(timespec="seconds"),
        "label": now_tr.strftime("%d.%m.%Y"),
        "source_note": "API-Football (api-sports.io ortalama oranlar)",
        "matches": matches,
    }
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"OK: {len(matches)} maç bulten.json dosyasına yazıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
