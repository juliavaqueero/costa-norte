#!/usr/bin/env python3
"""
Aparcamientos de cada playa para Costa Norte, sacados de OpenStreetMap.

Para cada playa busca los aparcamientos públicos (amenity=parking) y mide lo que se
tarda andando desde cada uno hasta la arena por las calles y caminos de OpenStreetMap,
no en línea recta: así no sale un aparcamiento que está al otro lado de una ría.

Necesita osmium-tool (apt install osmium-tool) y los paquetes de Python osmium y
shapely (pip install osmium shapely).

Uso:
  python3 aparcamientos.py playas.json aparcamientos.js extracto.osm.pbf [extracto.osm.pbf ...]

  playas.json  las playas: [{"id": "rodiles", "n": "Rodiles", "lat": 43.53, "lon": -5.38}, ...]
               (está al lado de este archivo)
  salida       aparcamientos.js, con var PARK={...},PKPT={...}; que carga index.html
  extractos    de https://download.openstreetmap.fr/extracts/europe/spain/ (galicia, asturias,
               cantabria, euskadi) o de https://download.geofabrik.de/europe/spain.html

Datos © colaboradores de OpenStreetMap, licencia ODbL: hay que citarlos donde se enseñen.
"""
import datetime
import heapq
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from array import array
from collections import defaultdict

import numpy as np
import osmium
import shapely
from shapely import wkb
from shapely.geometry import Point, Polygon, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree

LEER = 4000         # metros alrededor de cada playa que se leen de los extractos
RADIO = 1800        # metros en línea recta desde el punto de la playa para mirar un aparcamiento
MAX_ANDANDO = 1500  # metros andando como máximo hasta la arena (unos 20 minutos)
ARENA = 1200        # metros de arena alrededor del punto que cuentan como «esta playa»
CUANTOS = 5

# vías por las que se puede ir andando
PIE = {"footway", "path", "pedestrian", "steps", "track", "residential", "service", "unclassified",
       "living_street", "tertiary", "tertiary_link", "secondary", "secondary_link", "primary",
       "primary_link", "trunk", "trunk_link", "cycleway", "bridleway", "road", "corridor"}
NO_ACCESO = {"private", "no", "customers", "permit", "delivery", "agricultural", "forestry",
             "military", "emergency", "residents", "employees", "staff"}
# nombres de calles que valen para llamar a un aparcamiento sin nombre («Aparcamiento en ...»)
CALLE = PIE - {"path", "track", "steps", "bridleway", "cycleway", "corridor"}
# aparcamientos que por el nombre son de un negocio o para autobuses
NEGOCIO = re.compile(r"\b(bus|autob[uú]s|autocares?|restaurante|hotel|hostal|camping|clientes|privad[oa]|residentes|vecinos|"
                     r"supermercado|mercadona|eroski|lidl|gadis|froiz|alimerka|carrefour|alcampo|consum|empleados|personal|taxis?)\b", re.I)
TIERRA = {"unpaved", "dirt", "gravel", "fine_gravel", "ground", "compacted", "earth", "sand",
          "pebblestone", "mud", "rock", "shells"}
KY = 110574.0


def kx(lat):
    return 111320.0 * math.cos(math.radians(lat))


def metros(a, b):
    return math.hypot((b[0] - a[0]) * kx((a[1] + b[1]) / 2), (b[1] - a[1]) * KY)


class Lector(osmium.SimpleHandler):
    """Lee calles y caminos, aparcamientos, entradas de parking, arenales y campings."""

    def __init__(self):
        super().__init__()
        self.adj = defaultdict(list)    # nodo -> [(nodo, metros)] de las vías a pie
        self.su, self.sv, self.sc = array("q"), array("q"), array("d")   # tramos: nodos y coordenadas
        self.sn, self.nombres, self._ni = array("i"), [], {}              # tramos: nombre de la calle (-1 si no tiene)
        self.parkings = []
        self.entradas = []
        self.playas = []
        self.campings = []
        self.wkb = osmium.geom.WKBFactory()

    def node(self, n):
        a = n.tags.get("amenity")
        if a not in ("parking", "parking_entrance") or not n.location.valid():
            return
        if a == "parking":
            self._parking(Point(n.location.lon, n.location.lat), n.tags, "n%d" % n.id)
        elif n.tags.get("access") not in NO_ACCESO:
            self.entradas.append((n.location.lon, n.location.lat))

    def way(self, w):
        t = w.tags
        if t.get("highway") not in PIE:
            return
        foot, acc = t.get("foot"), t.get("access")
        if foot in ("no", "private", "use_sidepath") or (acc in ("no", "private") and foot not in ("yes", "designated", "permissive")):
            return
        nm = t.get("name") if t.get("highway") in CALLE else None
        ni = -1
        if nm:
            ni = self._ni.setdefault(nm, len(self.nombres))
            if ni == len(self.nombres):
                self.nombres.append(nm)
        prev = None
        for nd in w.nodes:
            if not nd.location.valid():
                prev = None
                continue
            p = (nd.location.lon, nd.location.lat)
            if prev is not None and prev[0] != nd.ref:
                d = metros(prev[1], p)
                self.adj[prev[0]].append((nd.ref, d))
                self.adj[nd.ref].append((prev[0], d))
                self.su.append(prev[0])
                self.sv.append(nd.ref)
                self.sc.extend((prev[1][0], prev[1][1], p[0], p[1]))
                self.sn.append(ni)
            prev = (nd.ref, p)

    def area(self, a):
        t = a.tags
        am, nat, tur = t.get("amenity"), t.get("natural"), t.get("tourism")
        if am != "parking" and nat != "beach" and tur not in ("camp_site", "caravan_site"):
            return
        try:
            g = wkb.loads(self.wkb.create_multipolygon(a), hex=True)
        except Exception:
            return
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty:
            return
        if am == "parking":
            self._parking(g, t, ("w%d" if a.from_way() else "r%d") % a.orig_id())
        elif nat == "beach":
            self.playas.append(g)
        else:
            self.campings.append(g)

    def _parking(self, g, t, oid):
        tags = {x.k: x.v for x in t}
        if tags.get("access") in NO_ACCESO or tags.get("parking") in ("garage_boxes", "carports", "garages"):
            return
        if tags.get("motorcar") in ("no", "private") or tags.get("motor_vehicle") in ("no", "private"):
            return
        # muy pequeños (suelen ser plazas reservadas) o casi todo plazas para personas con discapacidad
        cap, dis = plazas(tags), plazas({"capacity": tags.get("capacity:disabled", "")})
        if 0 < cap <= 4 or (cap and dis >= 0.7 * cap):
            return
        coche = tags.get("motorcar") in ("yes", "designated") or tags.get("motor_vehicle") in ("yes", "designated")
        if not coche and any(tags.get(k) == "designated" for k in ("bus", "coach", "hgv", "tourist_bus")):
            return
        if NEGOCIO.search(tags.get("name", "")) and tags.get("access") not in ("yes", "public", "permissive"):
            return
        self.parkings.append({"id": oid, "g": g, "t": tags})


def recortar(pbfs, playas, tmp):
    """Deja solo la costa (círculos de LEER m) y solo lo que hace falta, con osmium-tool.
    Cada región se queda en su archivo: los extractos pueden ser de días distintos y en las
    fronteras traer dos versiones del mismo objeto, que no se pueden juntar en uno."""
    circ = []
    for b in playas:
        k = kx(b["lat"])
        circ.append(Polygon([(b["lon"] + LEER * math.cos(i * math.pi / 24) / k, b["lat"] + LEER * math.sin(i * math.pi / 24) / KY) for i in range(48)]))
    zona = os.path.join(tmp, "zona.geojson")
    with open(zona, "w") as f:
        json.dump({"type": "Feature", "properties": {}, "geometry": mapping(unary_union(circ))}, f)
    salida = []
    for i, pbf in enumerate(pbfs):
        z, f = os.path.join(tmp, "z%d.osm.pbf" % i), os.path.join(tmp, "f%d.osm.pbf" % i)
        subprocess.run(["osmium", "extract", "-p", zona, "-s", "smart", "--overwrite", "-o", z, pbf], check=True)
        subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", f, z, "w/highway",
                        "nwr/amenity=parking,parking_entrance", "nwr/natural=beach",
                        "nwr/tourism=camp_site,caravan_site"], check=True)
        salida.append(f)
    return salida


def pago(t):
    f, fc = t.get("fee", ""), t.get("fee:conditional", "")
    if re.search(r"summer|season|verano|temporada", f, re.I) or (fc and f in ("yes", "no")):
        return 2
    return 1 if f == "yes" else 0 if f == "no" else None


def plazas(t):
    m = re.fullmatch(r"\s*(\d{1,5})\s*", t.get("capacity", ""))
    return int(m.group(1)) if m and int(m.group(1)) > 0 else 0


def tipo(t):
    p = t.get("parking", "")
    return "u" if p == "underground" else "m" if p in ("multi-storey", "rooftop") else "s" if p in ("street_side", "lane", "layby", "on_kerb", "half_on_kerb") else ""


def firme(t):
    s = t.get("surface", "")
    return "h" if s == "grass" else "t" if s in TIERRA else ""


def altura(t):
    m = re.fullmatch(r"\s*(\d(?:[.,]\d{1,2})?)\s*m?\s*", t.get("maxheight", ""))
    if not m:
        return 0
    v = float(m.group(1).replace(",", "."))
    return v if 1.5 <= v <= 4.5 else 0


def nombre(t):
    n = (t.get("name") or t.get("name:es") or "").strip()
    return "" if n.lower() in ("parking", "aparcamiento", "aparcamientos", "aparcadoiro", "aparkalekua") else n[:60]


class Red:
    """Calles y caminos como tramos rectos, con un índice espacial para buscar los que pasan cerca."""

    def __init__(self, L):
        self.adj = L.adj
        self.u = np.array(L.su, dtype=np.int64)
        self.v = np.array(L.sv, dtype=np.int64)
        self.lineas = shapely.linestrings(np.array(L.sc, dtype=float).reshape(-1, 2, 2))
        self.arbol = STRtree(self.lineas)
        self.sn, self.nombres = np.array(L.sn, dtype=np.int32), L.nombres

    def calle(self, g_ll, g, k, f, lim=50):
        """Nombre de la calle con nombre más cercana a g (en metros locales), si está a menos de lim m."""
        idx = self.arbol.query(g_ll, predicate="dwithin", distance=lim / k * 1.05)
        idx = idx[self.sn[idx] >= 0] if len(idx) else idx
        if not len(idx):
            return ""
        d = shapely.distance(g, shapely.transform(self.lineas[idx], f))
        j = int(np.argmin(d))
        n = self.nombres[self.sn[idx[j]]][:50] if d[j] <= lim else ""
        return "" if re.fullmatch(r"(?i)\s*(aparcamientos?|aparkalekua|aparcadoiro|parking|parkina)\s*", n) else n

    def extremos(self, g_ll, radio, k, f, ref, lim):
        """Nodos de los tramos que pasan a menos de lim metros de ref y su distancia a ref.
        g_ll y radio (en metros) acotan la búsqueda en el índice; ref está en metros locales."""
        idx = self.arbol.query(g_ll, predicate="dwithin", distance=radio / k * 1.05)
        if not len(idx):
            return {}
        lin = shapely.transform(self.lineas[idx], f)
        sel = np.nonzero(shapely.distance(ref, lin) <= lim)[0]
        if not len(sel):
            return {}
        uv = shapely.get_coordinates(lin[sel])
        d = shapely.distance(ref, shapely.points(uv))
        ids = np.empty(2 * len(sel), dtype=np.int64)
        ids[0::2], ids[1::2] = self.u[idx[sel]], self.v[idx[sel]]
        out = {}
        for n, x in zip(ids.tolist(), d.tolist()):
            if x < out.get(n, 1e18):
                out[n] = x
        return out

    def dijkstra(self, origen, tope):
        dist, h, mejor = {}, [(d, n) for n, d in origen.items()], dict(origen)
        heapq.heapify(h)
        adj = self.adj
        while h:
            d, n = heapq.heappop(h)
            if n in dist:
                continue
            dist[n] = d
            if d > tope:
                break
            for m, w in adj.get(n, ()):
                nd = d + w
                if nd < mejor.get(m, 1e18):
                    mejor[m] = nd
                    heapq.heappush(h, (nd, m))
        return dist


def calcular(b, L, red, t_playas, t_park, t_camp):
    lat0, lon0 = b["lat"], b["lon"]
    k = kx(lat0)
    f = lambda c: (c - [lon0, lat0]) * [k, KY]
    a_local = lambda g: shapely.transform(g, f)
    o, P0 = Point(0, 0), Point(lon0, lat0)

    # la arena de esta playa: el arenal donde cae el punto (o a menos de 200 m) y los que lo tocan
    cerca = [a_local(L.playas[i]) for i in t_playas.query(Point(lon0, lat0).buffer(ARENA / KY * 1.6))]
    arena, modo = None, "arena"
    if cerca:
        d = [g.distance(o) for g in cerca]
        i = int(np.argmin(d))
        if d[i] <= 200:
            prin = cerca[i]
            arena = unary_union([g for g in cerca if g.distance(prin) <= 60]).intersection(o.buffer(ARENA, 32))
            if arena.is_empty:
                arena = None
    if arena is None:
        modo = "punto"

    # de dónde se sale andando: las calles y caminos que llegan a la arena (o al punto)
    ref = arena if arena is not None else o
    origen = {}
    for lim in ((40, 100, 250) if arena is not None else (150, 400)):
        origen = red.extremos(P0, (ARENA if arena is not None else 0) + lim, k, f, ref, lim)
        if len(origen) >= 3:
            break
    if not origen:
        return [], modo
    dist = red.dijkstra(origen, MAX_ANDANDO + 200)

    res = []
    for i in t_park.query(Point(lon0, lat0).buffer(RADIO / k)):
        p = L.parkings[i]
        g = a_local(p["g"])
        dpt = g.distance(o)
        if dpt > RADIO:
            continue
        rep = p["g"].representative_point() if p["g"].geom_type != "Point" else p["g"]
        if t_camp is not None and p["t"].get("access") not in ("yes", "public", "permissive"):
            if any(L.campings[j].contains(rep) for j in t_camp.query(rep)):
                continue
        dsand = g.distance(arena) if arena is not None else dpt
        # las calles y caminos que pasan junto al aparcamiento
        walk = None
        lim = 60 if p["g"].geom_type == "Point" else 30
        for n, dn in red.extremos(p["g"], lim, k, f, g, lim).items():
            if n in dist and (walk is None or dist[n] + dn < walk):
                walk = dist[n] + dn
        if walk is None:
            if dsand > 120:
                continue
            walk = dsand * 1.3 + 20
        walk = max(walk, dsand)
        if walk > MAX_ANDANDO:
            continue
        t = p["t"]
        nav = rep
        kind = tipo(t)
        if L.entradas and kind in ("u", "m"):
            # en los subterráneos la ruta va a la entrada de coches si está marcada
            best = None
            for (elon, elat) in L.entradas:
                if abs(elon - rep.x) < 0.003 and abs(elat - rep.y) < 0.003:
                    de = p["g"].distance(Point(elon, elat)) * k
                    if de <= 40 and (best is None or de < best[0]):
                        best = (de, Point(elon, elat))
            if best:
                nav = best[1]
        cap = plazas(t)
        score = walk + 0.2 * max(0, dpt - 500) + (120 if 0 < cap < 10 else 0) + (80 if kind == "s" and not cap else 0) - (40 if cap >= 80 else 0)
        res.append({"score": score, "walk": walk, "g": g, "gll": p["g"], "name": nombre(t), "nav": nav, "fee": pago(t), "cap": cap,
                    "kind": kind, "surf": firme(t), "maxh": altura(t), "id": p["id"], "t": t, "dpt": dpt})

    res.sort(key=lambda x: x["score"])
    elegidos = []
    for x in res:
        dup = False
        for y in elegidos:
            if x["name"] and x["name"].lower() == y["name"].lower() and x["g"].distance(y["g"]) < 1200:
                dup = True
            elif x["g"].distance(y["g"]) <= 5:
                dup = True
            if dup:
                if not y["cap"] and x["cap"]:
                    y["cap"] = x["cap"]
                if not y["name"] and x["name"]:
                    y["name"] = x["name"]
                if y["fee"] is None and x["fee"] is not None:
                    y["fee"] = x["fee"]
                break
        if not dup:
            elegidos.append(x)
        if len(elegidos) == CUANTOS:
            break

    out = []
    for x in list(elegidos):
        # a los que no tienen nombre se les pone la calle donde están; si la calle dice que es para residentes, fuera
        calle = "" if x["name"] else red.calle(x["gll"], x["g"], k, f)
        if NEGOCIO.search(calle) or re.search(r"(?i)residentes|privad|vecinos", calle):
            elegidos.remove(x)
            continue
        e = [x["name"], round(x["nav"].y, 5), round(x["nav"].x, 5), max(10, int(round(x["walk"] / 10.0)) * 10),
             x["fee"], x["cap"], x["kind"], x["surf"], x["maxh"], calle]
        while len(e) > 4 and e[-1] in (None, 0, ""):
            e.pop()
        out.append(e)
    if INFORME is not None:
        INFORME[b["id"]] = [{"id": x["id"], "walk": round(x["walk"]), "dpt": round(x["dpt"]), "t": x["t"], "e": e} for x, e in zip(elegidos, out)]
    return out, modo


INFORME = {} if os.environ.get("APARCAMIENTOS_INFORME") else None


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(1)
    playas = json.load(open(sys.argv[1], encoding="utf-8"))
    salida, fuentes = sys.argv[2], sys.argv[3:]
    fecha = ""
    try:
        fecha = osmium.io.Reader(fuentes[0], osmium.osm.osm_entity_bits.NOTHING).header().get("osmosis_replication_timestamp")[:10]
    except Exception:
        pass
    fecha = fecha or datetime.date.today().isoformat()
    cache = os.environ.get("APARCAMIENTOS_CACHE")   # carpeta para guardar los recortes y no rehacerlos
    with tempfile.TemporaryDirectory() as tmp:
        if cache and all(os.path.exists(os.path.join(cache, "f%d.osm.pbf" % i)) for i in range(len(fuentes))):
            datos = [os.path.join(cache, "f%d.osm.pbf" % i) for i in range(len(fuentes))]
        elif all(f.endswith(".pbf") for f in fuentes):
            datos = recortar(fuentes, playas, cache or tmp)
        else:
            datos = fuentes
        L = Lector()
        for f in datos:   # lo repetido en las fronteras se queda una vez al elegir (mismo sitio)
            L.apply_file(f, locations=True, idx="flex_mem")
    print("leído: %d tramos de calles y caminos, %d aparcamientos, %d arenales, %d campings" % (len(L.su), len(L.parkings), len(L.playas), len(L.campings)), file=sys.stderr)
    red = Red(L)
    t_playas = STRtree(L.playas)
    t_park = STRtree([p["g"] for p in L.parkings])
    t_camp = STRtree(L.campings) if L.campings else None
    PARK, PKPT = {}, {}
    for b in playas:
        r, modo = calcular(b, L, red, t_playas, t_park, t_camp)
        PARK[b["id"]] = r
        if modo == "punto":
            PKPT[b["id"]] = 1
        print("%-12s %-6s %s" % (b["id"], modo, " | ".join("%s %dm%s%s" % (e[0] or ("en " + e[9] if len(e) > 9 and e[9] else "(sin nombre)"), e[3], " pago" if len(e) > 4 and e[4] == 1 else " gratis" if len(e) > 4 and e[4] == 0 else "", " %dpl" % e[5] if len(e) > 5 and e[5] else "") for e in r) or "—"), file=sys.stderr)
    js = ("/* Aparcamientos de cada playa, de OpenStreetMap (© sus colaboradores, licencia ODbL), datos del %s.\n"
          "   PARK[playa] = [[nombre, lat, lon, metros andando hasta la arena, pago, plazas, tipo, firme, altura máxima, calle], ...]\n"
          "   Sale de herramientas/aparcamientos.py: no lo cambies a mano, vuelve a pasar la herramienta. */\n"
          "var PARK=%s,PKPT=%s;\n") % (fecha, json.dumps(PARK, ensure_ascii=False, separators=(",", ":")), json.dumps(PKPT, separators=(",", ":")))
    with open(salida, "w", encoding="utf-8") as f:
        f.write(js)
    if INFORME is not None:
        json.dump(INFORME, open(os.environ["APARCAMIENTOS_INFORME"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("escrito %s (%d bytes, %d playas, %d sin arenal)" % (salida, len(js.encode()), len(PARK), len(PKPT)), file=sys.stderr)


if __name__ == "__main__":
    main()
