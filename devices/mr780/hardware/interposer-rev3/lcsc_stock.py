"""Checks fab/bom-jlc.csv against JLCPCB's parts library: every LCSC number exists, what it is, basic or extended,
and whether the stock covers the order.

  python3 -I lcsc_stock.py [boards]      boards assembled, default 5

A public catalogue lookup (the same search the JLCPCB parts page uses); nothing about the project is sent but the
LCSC numbers. Exit status 1 if a part is missing or short.
"""
import csv, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
boards = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def lookup(code):
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 10, "searchSource": "search"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    rows = (json.load(urllib.request.urlopen(req, timeout=40)).get("data") or {}).get("componentPageInfo") or {}
    return next((r for r in rows.get("list") or [] if r.get("componentCode") == code), None)


bad = 0
for line in csv.DictReader(open(os.path.join(HERE, "fab", "bom-jlc.csv"))):
    refs = line["Designator"].split(",")
    need = len(refs) * boards
    r = lookup(line["LCSC"])
    if r is None:
        print("%-9s NOT IN THE LIBRARY  %s (%s)" % (line["LCSC"], line["Comment"], line["Designator"])); bad += 1
        continue
    stock = r.get("stockCount") or 0
    short = stock < need
    bad += short
    print("%-9s %-8s stock %-9d need %-4d %s%-24s %-20s | %s" % (
        line["LCSC"], "basic" if r.get("componentLibraryType") == "base" else "extended", stock, need,
        "SHORT " if short else "", (r.get("componentModelEn") or "")[:24], (r.get("componentSpecificationEn") or "")[:20],
        line["Comment"]))
print("%d problems" % bad if bad else "OK: every line found and in stock for %d boards" % boards)
sys.exit(1 if bad else 0)
