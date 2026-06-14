#!/usr/bin/env python3
"""Seed known major world ports into the ports table.

Run from project root:
    PYTHONPATH=. python scripts/seed_ports.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg2
from src.config import settings

# (name, country, locode, min_lat, max_lat, min_lon, max_lon)
PORTS = [
    ("Rotterdam",      "NLD", "NLRTM", 51.85, 52.05,  4.00,   4.55),
    ("Singapore",      "SGP", "SGSIN",  1.14,  1.46, 103.60, 104.10),
    ("Shanghai",       "CHN", "CNSHA", 30.60, 31.80, 121.30, 122.10),
    ("Los Angeles",    "USA", "USLAX", 33.60, 33.85,-118.35,-117.85),
    ("Antwerp",        "BEL", "BEANR", 51.15, 51.35,   4.20,   4.50),
    ("Hamburg",        "DEU", "DEHAM", 53.40, 53.70,   9.70,  10.10),
    ("Jebel Ali",      "ARE", "AEJEA", 24.90, 25.10,  55.00,  55.20),
    ("Hong Kong",      "HKG", "HKHKG", 22.15, 22.45, 114.00, 114.35),
    ("Busan",          "KOR", "KRPUS", 34.95, 35.20, 128.85, 129.20),
    ("New York",       "USA", "USNYC", 40.50, 40.80, -74.20, -73.85),
    ("Guangzhou",      "CHN", "CNGUA", 22.60, 22.90, 113.30, 113.70),
    ("Qingdao",        "CHN", "CNTAO", 35.90, 36.20, 120.15, 120.55),
    ("Ningbo",         "CHN", "CNNBO", 29.80, 30.10, 121.50, 122.00),
    ("Tianjin",        "CHN", "CNTXG", 38.80, 39.20, 117.60, 118.00),
    ("Felixstowe",     "GBR", "GBFXT", 51.90, 52.00,   1.30,   1.40),
    ("Le Havre",       "FRA", "FRLEH", 49.40, 49.55,   0.00,   0.40),
    ("Valencia",       "ESP", "ESVLC", 39.40, 39.55,  -0.40,  -0.25),
    ("Piraeus",        "GRC", "GRPIR", 37.90, 38.00,  23.55,  23.70),
    ("Laem Chabang",   "THA", "THLCH", 13.00, 13.20, 100.80, 101.00),
    ("Colombo",        "LKA", "LKCMB",  6.88,  7.00,  79.82,  79.90),
    ("Santos",         "BRA", "BRSSZ", -24.00,-23.80, -46.45, -46.20),
    ("Durban",         "ZAF", "ZADUR", -30.00,-29.80,  30.95,  31.10),
    ("Algeciras",      "ESP", "ESALG",  36.05, 36.20,  -5.55,  -5.40),
    ("Tanjung Pelepas","MYS", "MYKVL",   1.20,  1.35, 103.52, 103.65),
    ("Kaohsiung",      "TWN", "TWKHH",  22.50, 22.70, 120.20, 120.40),
]


def make_polygon(min_lat: float, max_lat: float, min_lon: float, max_lon: float) -> str:
    return (
        f"POLYGON(({min_lon} {min_lat}, {max_lon} {min_lat}, "
        f"{max_lon} {max_lat}, {min_lon} {max_lat}, {min_lon} {min_lat}))"
    )


def main() -> None:
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE ports RESTART IDENTITY")
            for name, country, locode, min_lat, max_lat, min_lon, max_lon in PORTS:
                wkt = make_polygon(min_lat, max_lat, min_lon, max_lon)
                cur.execute(
                    "INSERT INTO ports (name, country, locode, boundary) "
                    "VALUES (%s, %s, %s, ST_GeogFromText(%s))",
                    (name, country, locode, wkt),
                )
                print(f"  {locode}  {name}")
        conn.commit()
        print(f"\nSeeded {len(PORTS)} ports.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
