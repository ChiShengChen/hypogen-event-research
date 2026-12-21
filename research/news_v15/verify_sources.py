"""Cross-check 40 numeric release records against cached SEC exhibits.

Put each linked HTML in CACHE/<cik>_<date>ex.htm. No outcome files are used
by the native model sessions. Requires beautifulsoup4.
"""
import json
import re
import sys
from hashlib import sha256
from math import isclose
from pathlib import Path

from bs4 import BeautifulSoup

from .trial import read


def extract(cik, s):
    def numbers(pattern):
        a = re.search(pattern,s,re.I)
        if not a:
            raise ValueError(pattern)
        return [float(x.replace(",","").replace("(","-").replace(")","")) for x in a.groups()]

    if cik == "723125":
        sales, = numbers(r"Revenue \$ ([\d,]+) \$")
        mid, span = numbers(r"Revenue \$\s*([\d.]+) billion ± \$\s*([\d.]+) million")
        lo, hi = mid*1000-span, mid*1000+span
        a, = numbers(r"Inventories ([\d,]+)")
        b, = numbers(r"Gross margin (\(?[\d,]+\)?) ")
    elif cik == "1397187":
        sales, = numbers(r"Net revenue \$ ([\d,]+) \$")
        sales /= 1000
        lo, hi = numbers(r"net revenue to be in the range of \$([\d.]+) billion to \$([\d.]+) billion")
        lo, hi = lo*1000, hi*1000
        a, = numbers(r"Inventories ([\d,]+)")
        b, = numbers(r"Gross profit ([\d,]+) ")
        a, b = a/1000, b/1000
    elif cik == "796343":
        sales, = numbers(r"Total revenues? (?:\$ )?([\d,]+) [\d,]+ ")
        lo, hi = numbers(r"Total revenue \$([0-9]\.\d+) billion to \$([\d.]+) billion")
        lo, hi = lo*1000, hi*1000
        a, = numbers(r"Subscription \$ ([\d,]+)")
        b, = numbers(r"Remaining Performance Obligations.{0,36}?\$([\d.]+) billion")
        b *= 1000
    elif cik == "898293":
        sales, = numbers(r"Net revenue \$ ([\d,]+) \$")
        lo, hi = numbers(r"Net revenue:? \$([\d.]+) billion to \$([\d.]+) billion")
        lo, hi = lo*1000, hi*1000
        a, = numbers(r"Inventories, net ([\d,]+)")
        b, = numbers(r"Contract assets ([\d,]+)")
    else:
        raise ValueError(cik)
    return sales,lo,hi,a,b


def check(cache):
    out = {}
    for cik, rows in read("releases.json").items():
        for row in rows:
            f = cache / (cik+"_"+row["date"]+"ex.htm")
            raw = f.read_bytes()
            s = " ".join(BeautifulSoup(raw,"html.parser").get_text(" ").split())
            actual = extract(cik,s)
            expected = [row["sales"],row["lo"],row["hi"],*row["metrics"]]
            if not all(isclose(a,b) for a,b in zip(actual,expected,strict=True)):
                raise ValueError((f.name,actual,expected))
            out[f.name] = sha256(raw).hexdigest()
    return out


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
