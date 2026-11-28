# Krypto Monitor

Aplikacja do analizy kursów kryptowalut. Dane pobierane są z API CoinGecko, zapisywane
w bazie PostgreSQL i udostępniane przez REST API (FastAPI). Aplikacja (Streamlit + Plotly)
prezentuje kursy z ostatniego roku lub wybranego zakresu dat: wykres z trendem, statystyki,
porównanie i korelację walut oraz symulator inwestycji.
Wygląd aplikacji ustawiony jest w pliku `.streamlit/config.toml`.

## Wymagania

- Python 3.10+
- PostgreSQL z utworzoną bazą `krypto`

## Uruchomienie

```
pip install -r requirements.txt
```

W `baza.py` w `USTAWIENIA_BAZY` należy ustawić hasło do PostgreSQL.

Serwer API:
```
uvicorn api:app --reload
```

Aplikacja (w drugim terminalu, w folderze projektu, otworzy się w przeglądarce):
```
streamlit run aplikacja.py
```

Dokumentacja API: http://127.0.0.1:8000/docs
