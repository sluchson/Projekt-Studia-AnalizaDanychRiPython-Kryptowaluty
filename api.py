from datetime import date, timedelta
from statistics import correlation, stdev

import requests
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

import baza
import pobieranie

# serwer
app = FastAPI(title="API kursów kryptowalut")
baza.utworz_tabele()
OKNO_TRENDU = 7


# dane nowej waluty
class NowaWaluta(BaseModel):
    id: str
    nazwa: str
    symbol: str


# kursy albo blad gdy ich nie ma
def kursy_lub_404(nazwa, od, do):
    if not (dane := baza.pobierz_kursy(nazwa, od, do)):
        raise HTTPException(404, f"Brak danych dla waluty '{nazwa}' w tym okresie")
    return dane


# zmiana ceny w procentach
def zmiana_proc(ceny):
    return round((ceny[-1] - ceny[0]) / ceny[0] * 100, 2)


# zmiany ceny dzien po dniu
def zmiany_dzienne(ceny):
    return [(b - a) / a * 100 for a, b in zip(ceny, ceny[1:])]


# lista walut
@app.get("/waluty")
def waluty():
    return baza.lista_walut()


# kursy z trendem
@app.get("/kursy/{nazwa}")
def kursy(nazwa: str, od: date, do: date):
    dane = kursy_lub_404(nazwa, od - timedelta(days=OKNO_TRENDU - 1), do)
    ceny = [cena for _, cena in dane]
    trend = [sum(ceny[i + 1 - OKNO_TRENDU:i + 1]) / OKNO_TRENDU if i + 1 >= OKNO_TRENDU else None
             for i in range(len(ceny))]
    return [{"data": d, "cena": c, "trend": t} for (d, c), t in zip(dane, trend) if d >= od.isoformat()]


# dane do kafelkow
@app.get("/statystyki/{nazwa}")
def statystyki(nazwa: str, od: date, do: date):
    dane = kursy_lub_404(nazwa, od, do)
    ceny = [cena for _, cena in dane]
    zmiany = zmiany_dzienne(ceny)
    zmiennosc = stdev(zmiany) if len(zmiany) >= 2 else 0.0
    ryzyko = "Niższe" if zmiennosc < 2.5 else "Średnie" if zmiennosc < 4 else "Wysokie"
    return {"od": dane[0][0], "do": dane[-1][0], "aktualny_kurs": ceny[-1], "min": min(ceny), "max": max(ceny),
            "srednia": sum(ceny) / len(ceny), "zmiana_proc": zmiana_proc(ceny),
            "zmiennosc": round(zmiennosc, 2), "ryzyko": ryzyko}


# porownanie walut
@app.get("/porownanie")
def porownanie(od: date, do: date):
    wynik = []
    for w in baza.lista_walut():
        if dane := baza.pobierz_kursy(w["id"], od, do):
            wynik.append({"id": w["id"], "nazwa": w["nazwa"], "zmiana_proc": zmiana_proc([c for _, c in dane])})
    return wynik


# powiazania z innymi walutami
@app.get("/korelacja/{nazwa}")
def korelacja(nazwa: str, od: date, do: date):
    wybrana = dict(kursy_lub_404(nazwa, od, do))
    wynik = []
    for w in baza.lista_walut():
        if w["id"] == nazwa:
            continue
        inna = dict(baza.pobierz_kursy(w["id"], od, do))
        daty = sorted(wybrana.keys() & inna.keys())
        if len(daty) >= 6:
            wspolczynnik = correlation(zmiany_dzienne([wybrana[d] for d in daty]),
                                       zmiany_dzienne([inna[d] for d in daty]))
            wynik.append({"id": w["id"], "nazwa": w["nazwa"], "korelacja": round(wspolczynnik, 2)})
    return sorted(wynik, key=lambda w: w["korelacja"], reverse=True)


# wyszukiwarka
@app.get("/szukaj")
def szukaj(fraza: str = Query(..., min_length=2)):
    try:
        return pobieranie.szukaj(fraza)
    except requests.RequestException:
        raise HTTPException(502, "Nie udało się połączyć z CoinGecko")


# dodawanie waluty
@app.post("/waluty")
def dodaj_walute(waluta: NowaWaluta):
    try:
        return {"dodano": waluta.id, "rekordy": pobieranie.dodaj(waluta.id, waluta.nazwa, waluta.symbol)}
    except requests.RequestException:
        raise HTTPException(502, "Nie udało się pobrać kursów z CoinGecko. Spróbuj za minutę.")


# aktualizacja kursow
@app.post("/aktualizuj")
def aktualizuj():
    return pobieranie.aktualizuj()


# usuwanie waluty
@app.delete("/waluty/{nazwa}")
def usun_walute(nazwa: str):
    if not baza.usun_walute(nazwa):
        raise HTTPException(404, f"Nie ma waluty '{nazwa}'")
    return {"usunieto": nazwa}
