import time
from datetime import date, datetime, timedelta

import requests

import baza

# adres api coingecko
ADRES_COINGECKO = "https://api.coingecko.com/api/v3"


# zapytanie do coingecko z ponawianiem przy limicie
def zapytaj_coingecko(sciezka, **parametry):
    for proba in range(3):
        odpowiedz = requests.get(ADRES_COINGECKO + sciezka, params=parametry, timeout=15)
        if odpowiedz.status_code != 429 or proba == 2:
            odpowiedz.raise_for_status()
            return odpowiedz.json()
        time.sleep(20)


# kursy z ostatniego roku
def pobierz_historie(waluta):
    ceny = zapytaj_coingecko(f"/coins/{waluta}/market_chart", vs_currency="pln", days=365, interval="daily")
    return [(datetime.fromtimestamp(czas / 1000).strftime("%Y-%m-%d"), cena) for czas, cena in ceny["prices"]]


# wyszukiwanie kryptowalut
def szukaj(fraza):
    return [{"id": m["id"], "nazwa": m["name"], "symbol": m["symbol"].upper(), "ranking": m.get("market_cap_rank")}
            for m in zapytaj_coingecko("/search", query=fraza)["coins"][:10]]


# dodawanie nowej waluty razem z kursami
def dodaj(id_waluty, nazwa, symbol):
    kursy = pobierz_historie(id_waluty)
    baza.dodaj_walute(id_waluty, nazwa, symbol)
    baza.zapisz_kursy(id_waluty, kursy)
    return len(kursy)


# pobieranie najnowszych kursow
def aktualizuj():
    baza.utworz_tabele()
    wczoraj = (date.today() - timedelta(days=1)).isoformat()
    waluty = [w["id"] for w in baza.lista_walut()]

    # waluty ktorym brakuje tylko dzisiejszej ceny
    aktualne = [w for w in waluty if (baza.ostatnia_data(w) or "") >= wczoraj]
    wyniki = {}

    # dzisiejsze ceny jednym zapytaniem
    try:
        ceny = zapytaj_coingecko("/simple/price", ids=",".join(aktualne), vs_currencies="pln") if aktualne else {}
    except requests.RequestException as blad:
        ceny, wyniki = {}, {w: f"błąd: {blad}" for w in aktualne}
    for waluta in aktualne:
        if waluta in ceny:
            baza.zapisz_kursy(waluta, [(date.today().isoformat(), ceny[waluta]["pln"])])
        wyniki.setdefault(waluta, "ok" if waluta in ceny else "błąd: brak ceny")

    # cala historia dla dawno nieaktualizowanych walut
    for waluta in [w for w in waluty if w not in aktualne]:
        try:
            baza.zapisz_kursy(waluta, pobierz_historie(waluta))
            wyniki[waluta] = "ok"
        except requests.RequestException as blad:
            wyniki[waluta] = f"błąd: {blad}"
        time.sleep(2)
    return wyniki


# aktualizacja z terminala
if __name__ == "__main__":
    for waluta, wynik in aktualizuj().items():
        print(f"{waluta}: {wynik}")
