import psycopg

# dane do polaczenia z baza
USTAWIENIA_BAZY = dict(host="localhost", port=5432, dbname="krypto", user="postgres", password="haslo")


# wysylanie zapytan do bazy
def wykonaj(sql, parametry=None):
    with psycopg.connect(**USTAWIENIA_BAZY) as conn:
        kursor = conn.execute(sql, parametry)
        return kursor.fetchall() if kursor.description else kursor.rowcount


# tworzenie tabel
def utworz_tabele():
    wykonaj("""
        CREATE TABLE IF NOT EXISTS waluty (
            id TEXT PRIMARY KEY, nazwa TEXT NOT NULL, symbol TEXT NOT NULL, nr SERIAL);
        CREATE TABLE IF NOT EXISTS kursy (
            waluta TEXT NOT NULL REFERENCES waluty(id) ON DELETE CASCADE,
            data DATE NOT NULL, cena DOUBLE PRECISION NOT NULL, PRIMARY KEY (waluta, data))""")


# dodawanie waluty
def dodaj_walute(id_waluty, nazwa, symbol):
    wykonaj("""INSERT INTO waluty (id, nazwa, symbol) VALUES (%s, %s, %s)
               ON CONFLICT (id) DO UPDATE SET nazwa = EXCLUDED.nazwa, symbol = EXCLUDED.symbol""",
            (id_waluty, nazwa, symbol.upper()))


# usuwanie waluty
def usun_walute(id_waluty):
    return wykonaj("DELETE FROM waluty WHERE id = %s", (id_waluty,)) > 0


# data ostatniego kursu waluty
def ostatnia_data(id_waluty):
    data = wykonaj("SELECT MAX(data) FROM kursy WHERE waluta = %s", (id_waluty,))[0][0]
    return data.isoformat() if data else None


# zapis kursow do bazy
def zapisz_kursy(waluta, kursy):
    with psycopg.connect(**USTAWIENIA_BAZY) as conn:
        conn.cursor().executemany("""INSERT INTO kursy (waluta, data, cena) VALUES (%s, %s, %s)
                                     ON CONFLICT (waluta, data) DO UPDATE SET cena = EXCLUDED.cena""",
                                  [(waluta, data, cena) for data, cena in kursy])


# kursy waluty z wybranego okresu
def pobierz_kursy(waluta, od, do):
    wynik = wykonaj("SELECT data, cena FROM kursy WHERE waluta = %s AND data BETWEEN %s AND %s ORDER BY data",
                    (waluta, od, do))
    return [(data.isoformat(), cena) for data, cena in wynik]


# lista wszystkich walut
def lista_walut():
    wynik = wykonaj("SELECT id, nazwa, symbol FROM waluty ORDER BY nr")
    return [{"id": i, "nazwa": n, "symbol": s} for i, n, s in wynik]
