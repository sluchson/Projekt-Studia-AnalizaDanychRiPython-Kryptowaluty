import math
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

# ustawienia
ADRES_API = "http://127.0.0.1:8000"
OKRESY = {"7 dni": 7, "30 dni": 30, "90 dni": 90, "1 rok": 365, "Własny zakres": None}
INDYGO, POMARANCZOWY, SZARY, ZIELONY, CZERWONY = "#4f46e5", "#f59e0b", "#8a93a6", "#16a34a", "#dc2626"
KOLOR_RYZYKA = {"Niższe": "green", "Średnie": "orange", "Wysokie": "red"}


# zapytania do serwera
def api(metoda, sciezka, parametry=None, dane=None):
    odpowiedz = requests.request(metoda, ADRES_API + sciezka, params=parametry, json=dane, timeout=180)
    odpowiedz.raise_for_status()
    return odpowiedz.json()


# wyszukiwanie z zapamietywaniem wynikow
@st.cache_data(ttl=600, show_spinner="Szukam...")
def szukaj(fraza):
    return api("GET", "/szukaj", {"fraza": fraza})[:6]


# dodawanie waluty po kliknieciu
def dodaj(moneta):
    try:
        with st.spinner(f"Dodaję {moneta['nazwa']}..."):
            api("POST", "/waluty", dane={k: moneta[k] for k in ("id", "nazwa", "symbol")})
        st.session_state.waluta, st.session_state.fraza = moneta["id"], ""
    except requests.RequestException:
        st.toast(f"Nie udało się dodać: {moneta['nazwa']}. Spróbuj za minutę.")


# usuwanie waluty po kliknieciu
def usun(id_waluty):
    api("DELETE", f"/waluty/{id_waluty}")
    st.session_state.waluta = next((w for w in waluty if w != id_waluty), None)


# kwota w zlotowkach
def zl(liczba):
    if abs(liczba) >= 1000:
        miejsca = 0
    elif liczba == 0 or abs(liczba) >= 1:
        miejsca = 2
    else:
        miejsca = 2 - math.floor(math.log10(abs(liczba)))
    return f"{liczba:,.{miejsca}f}".replace(",", " ").replace(".", ",") + " zł"


# procent ze znakiem
def procent(liczba):
    return f"{liczba:+.2f}%".replace(".", ",")


# wspolne ustawienia wykresow
def pokaz_wykres(wykres, **opcje):
    wykres.update_layout(dragmode=False, separators=", ", legend_title_text="", margin=dict(t=30, b=10),
                         hoverlabel=dict(bgcolor="white"), **opcje)
    st.plotly_chart(wykres, config={"displayModeBar": False})


# tytul strony
st.set_page_config(page_title="Krypto Monitor", page_icon="📈", layout="wide")

# sprawdzenie czy serwer dziala
try:
    waluty = {w["id"]: w for w in api("GET", "/waluty")}
except requests.RequestException:
    st.error("Nie mogę połączyć się z API. Czy serwer jest uruchomiony? (uvicorn api:app --reload)")
    st.stop()

# panel boczny
with st.sidebar:
    st.title("📈 Krypto Monitor", anchor=False)
    st.caption("Kursy kryptowalut w PLN · :green[●] połączono z API")

    # wyszukiwarka
    fraza = st.text_input("Dodaj kryptowalutę", placeholder="Szukaj, np. doge", key="fraza").strip()
    if len(fraza) >= 2:
        try:
            wyniki = szukaj(fraza)
            st.caption("Wyniki wyszukiwania" if wyniki else "Nic nie znaleziono.")
        except requests.RequestException:
            wyniki = []
            st.warning("Nie udało się wyszukać. Spróbuj za chwilę.")
        for moneta in wyniki:
            dodana = moneta["id"] in waluty
            st.button(f"{'✓' if dodana else '+'} {moneta['nazwa']} · {moneta['symbol']}", key=moneta["id"],
                      disabled=dodana, width="stretch", on_click=dodaj, args=(moneta,))
    st.divider()

    # lista walut
    if waluty:
        id_waluty = st.radio("Twoje kryptowaluty", list(waluty), key="waluta",
                             format_func=lambda i: f"{waluty[i]['nazwa']} · {waluty[i]['symbol']}")

    # aktualizacja kursow
    if st.button("⟳ Pobierz najnowsze dane", width="stretch"):
        with st.spinner("Pobieram dane z internetu..."):
            wyniki = api("POST", "/aktualizuj")
        if bledy := [w for w, wynik in wyniki.items() if wynik != "ok"]:
            st.warning(f"Nie udało się pobrać: {', '.join(bledy)}. Spróbuj ponownie za minutę.")

# brak walut
if not waluty:
    st.title("Brak kryptowalut", anchor=False)
    st.info("Wyszukaj i dodaj pierwszą kryptowalutę w panelu po lewej.")
    st.stop()

# naglowek
waluta = waluty[id_waluty]
lewa, prawa = st.columns([5, 1], vertical_alignment="center")
lewa.title(f"{waluta['nazwa']} ({waluta['symbol']})", anchor=False)
with prawa.popover("Usuń z listy", width="stretch", key=f"usun_{id_waluty}"):
    st.write(f"Usunąć {waluta['nazwa']}? Jej kursy zostaną usunięte z bazy.")
    st.button("Tak, usuń", type="primary", on_click=usun, args=(id_waluty,))

# wybor okresu
dzis = date.today()
if dni := OKRESY[st.segmented_control("Okres", OKRESY, default="30 dni", required=True)]:
    od, do = dzis - timedelta(days=dni), dzis
else:
    zakres = st.date_input("Zakres dat", (dzis - timedelta(days=30), dzis), dzis - timedelta(days=365), dzis,
                           format="DD.MM.YYYY", width=300)
    if len(zakres) < 2:
        st.info("Wybierz w kalendarzu datę końcową.")
        st.stop()
    od, do = zakres
okres = {"od": od, "do": do}

# dane z serwera
try:
    stat = api("GET", f"/statystyki/{id_waluty}", okres)
except requests.HTTPError:
    st.warning("Brak kursów tej waluty w wybranym okresie.")
    st.stop()
kursy = pd.DataFrame(api("GET", f"/kursy/{id_waluty}", okres))
kursy["data"] = pd.to_datetime(kursy["data"])
kursy["dzien"] = kursy["data"].dt.strftime("%d.%m.%Y")
porownanie = pd.DataFrame(api("GET", "/porownanie", okres))
powiazania = pd.DataFrame(api("GET", f"/korelacja/{id_waluty}", okres))

# kafelki
zmiana, ryzyko = stat["zmiana_proc"], stat["ryzyko"]
kafelki = st.columns(5)
for kafelek, tytul, wartosc, opis in [
        (kafelki[0], "Ostatni kurs", zl(stat["aktualny_kurs"]),
         f"{kursy['dzien'].iloc[-1]} · za 1 {waluta['symbol']}"),
        (kafelki[1], "Najniższa cena", zl(stat["min"]), kursy["dzien"][kursy["cena"].idxmin()]),
        (kafelki[2], "Najwyższa cena", zl(stat["max"]), kursy["dzien"][kursy["cena"].idxmax()]),
        (kafelki[3], "Zmiana ceny", f":{'green' if zmiana >= 0 else 'red'}[{'▲' if zmiana >= 0 else '▼'} "
                                    f"{procent(zmiana)}]", f"od {kursy['dzien'].iloc[0]}"),
        (kafelki[4], "Ryzyko", f":{KOLOR_RYZYKA[ryzyko]}[● {ryzyko}]",
         f"±{stat['zmiennosc']:.1f}% dziennie".replace(".", ","))]:
    kafelek.metric(tytul, wartosc, opis, delta_color="off", delta_arrow="off", border=True)

# wykres kursu
with st.container(border=True):
    st.subheader("Kurs w czasie", anchor=False)
    wykres = px.line(kursy.rename(columns={"cena": "Kurs", "trend": "Trend (średnia z 7 dni)"}), x="data",
                     y=["Kurs", "Trend (średnia z 7 dni)"], color_discrete_sequence=[INDYGO, POMARANCZOWY],
                     labels={"data": "", "value": "zł"})
    wykres.add_hline(stat["srednia"], line_dash="dash", line_color=SZARY, annotation_text="średnia z okresu")
    wykres.update_traces(hovertemplate="%{y:,.2f} zł")
    wykres.update_xaxes(tickformat="%d.%m", hoverformat="%d.%m.%Y")
    pokaz_wykres(wykres, hovermode="x unified", legend=dict(orientation="h", y=1.1))

lewa, prawa = st.columns(2)

# symulator
with lewa.container(border=True, height="stretch"):
    st.subheader("Symulator inwestycji", anchor=False)
    pole_kwoty, pole_daty = st.columns(2)
    kwota = pole_kwoty.number_input("Kwota (zł)", min_value=1, value=1000, step=100)
    data_zakupu = pole_daty.date_input("Dzień zakupu", kursy["data"].iloc[0], kursy["data"].iloc[0],
                                       kursy["data"].iloc[-1], format="DD.MM.YYYY")
    cena_zakupu = kursy[kursy["data"] <= pd.Timestamp(data_zakupu)]["cena"].iloc[-1]
    monety = kwota / cena_zakupu
    wartosc = monety * stat["aktualny_kurs"]
    st.metric(f"Wartość na {kursy['dzien'].iloc[-1]}", zl(wartosc), zl(wartosc - kwota),
              delta_description="zysk" if wartosc >= kwota else "strata")
    st.caption(f"Kupiłbyś {monety:.6g} {waluta['symbol']} po {zl(cena_zakupu)}".replace(".", ","))

# porownanie walut
with prawa.container(border=True, height="stretch"):
    st.subheader("Porównanie walut", anchor=False)
    zmiany = porownanie["zmiana_proc"]
    wykres = px.bar(porownanie, x="zmiana_proc", y="nazwa", orientation="h", height=260,
                    text=[procent(z) for z in zmiany], labels={"zmiana_proc": "zmiana ceny (%)", "nazwa": ""})
    wykres.update_traces(marker_color=[ZIELONY if z >= 0 else CZERWONY for z in zmiany],
                         marker_opacity=[1 if i == id_waluty else 0.4 for i in porownanie["id"]])
    pokaz_wykres(wykres, hovermode=False)

# powiazania
with st.container(border=True):
    st.subheader("Powiązania z innymi walutami", anchor=False)
    if powiazania.empty:
        st.info("Dodaj co najmniej dwie waluty i wybierz okres dłuższy niż tydzień.")
    else:
        st.caption(f"Korelacja dziennych zmian ceny {waluta['nazwa']} z innymi walutami: 1 - ceny zmieniają się "
                   f"razem, 0 - brak związku, -1 - zmieniają się przeciwnie.")
        wykres = px.bar(powiazania, x="korelacja", y="nazwa", orientation="h", range_x=[-1, 1], text_auto=".2f",
                        color="korelacja", range_color=[-1, 1], color_continuous_scale=[CZERWONY, SZARY, INDYGO],
                        labels={"korelacja": "współczynnik korelacji", "nazwa": ""}, height=90 + 45 * len(powiazania))
        pokaz_wykres(wykres, hovermode=False, coloraxis_showscale=False, yaxis_autorange="reversed")
