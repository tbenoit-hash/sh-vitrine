#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génère data.json pour le site vitrine SH à partir de l'API Hostaway.
Tourné chaque jour par GitHub Actions : un logement ajouté sur Hostaway met
à jour automatiquement le compteur, les loyers du simulateur et la galerie.

Identifiants : variables d'env HOSTAWAY_ACCOUNT_ID / HOSTAWAY_API_KEY
(en local : lit le fichier ../.env s'il existe).
"""
import os, re, json, statistics, unicodedata, urllib.parse, urllib.request

API = "https://api.hostaway.com/v1"
SITE = "https://www.sh-developpement.fr"
# Pépites hors région (section « Évasion »)
EXTRA_IDS = [497952, 496304]
# Logements jamais affichés sur le site : le propriétaire veut être uniquement sur Airbnb
EXCLUDED_IDS = {
    591916,  # Le loft bourguignon (Saint-Rémy), demande du propriétaire du 23/12/2026
}

AMENITY_FR = {
    'Internet': 'Wifi', 'Wireless': 'Wifi', 'Wifi': 'Wifi', 'Pocket wifi': 'Wifi',
    'Kitchen': 'Cuisine équipée', 'Free parking on premises': 'Parking gratuit',
    'Free parking': 'Parking gratuit', 'Parking': 'Parking', 'Washer': 'Lave-linge',
    'Dryer': 'Sèche-linge', 'Dishwasher': 'Lave-vaisselle', 'Air conditioning': 'Climatisation',
    'Heating': 'Chauffage', 'TV': 'Télévision', 'Cable TV': 'Télévision', 'Hot tub': 'Jacuzzi',
    'Jacuzzi': 'Jacuzzi', 'Swimming pool': 'Piscine', 'Pool': 'Piscine', 'Sauna': 'Sauna',
    'Balcony': 'Balcon', 'Garden or backyard': 'Jardin', 'Patio or balcony': 'Terrasse',
    'Elevator': 'Ascenseur', 'Iron': 'Fer à repasser', 'Hair dryer': 'Sèche-cheveux',
    'Coffee maker': 'Cafetière', 'Microwave': 'Micro-ondes', 'Refrigerator': 'Réfrigérateur',
    'Oven': 'Four', 'BBQ grill': 'Barbecue', 'Fireplace': 'Cheminée', 'Gym': 'Salle de sport',
    'Pets allowed': 'Animaux acceptés', 'Essentials': 'Linge & nécessaire', 'Crib': 'Lit bébé',
    'Free street parking': 'Parking dans la rue', 'Private entrance': 'Entrée privée',
    'Long term stays allowed': 'Séjours longue durée', 'Self check-in': 'Arrivée autonome',
    # Noms exacts renvoyés par Hostaway (relevés sur le parc le 07/12/2026)
    'Hair Dryer': 'Sèche-cheveux', 'Coffee/tea maker': 'Cafetière', 'Washing Machine': 'Lave-linge',
    'Street parking': 'Parking dans la rue', 'Paid parking': 'Parking payant à proximité',
    'Paid parking on premises': 'Parking payant sur place', 'Linens': 'Linge de maison',
    'Kitchen utensils': 'Ustensiles de cuisine', 'Electric kettle': 'Bouilloire', 'Toaster': 'Grille-pain',
    'Freezer': 'Congélateur', 'Mini fridge': 'Réfrigérateur', 'Stove': 'Plaques de cuisson',
    'Dining table': 'Table à manger', 'Laptop Friendly workspace': 'Coin bureau',
    'Pack n play travel crib': 'Lit bébé', 'Baby crib': 'Lit bébé', 'High chair': 'Chaise haute',
    'Board games': 'Jeux de société', 'Books for kids': 'Livres et jouets pour enfants',
    'Toys': 'Livres et jouets pour enfants', 'Tub': 'Baignoire', 'Shower with bathtub': 'Baignoire',
    'Baby bath': 'Baignoire bébé', 'Changing table': 'Table à langer', 'Outdoor furniture': 'Salon de jardin',
    'Outdoor grill': 'Barbecue', 'Portable fans': 'Ventilateur', 'Ceiling fan': 'Ventilateur',
    'Room darkening shades': 'Rideaux occultants', 'Single level home': 'Logement de plain-pied',
    'Shower gel': 'Savon et shampoing', 'Shampoo': 'Savon et shampoing', 'Body soap': 'Savon et shampoing',
    'Hangers': 'Cintres et rangements', 'Clothing storage': 'Cintres et rangements',
    'Drying rack for clothing': 'Étendoir à linge', 'Electric vehicle charger': 'Borne de recharge',
    'Sound system': 'Enceinte', 'Pool table': 'Billard', 'Ping pong table': 'Ping-pong',
    'Waterfront': 'Au bord de l\'eau', 'Ski in out': 'Au pied des pistes', 'Video games': 'Jeux vidéo',
    'Laundromat': 'Laverie à proximité', 'Smoke detector': 'Détecteur de fumée',
    'Luggage dropoff allowed': 'Dépôt de bagages possible', 'Extra pillows and blankets': 'Oreillers et couvertures en plus',
}
PRIORITY_AM = ['Wifi', 'Cuisine équipée', 'Parking gratuit', 'Parking', 'Jacuzzi', 'Piscine',
               'Sauna', 'Climatisation', 'Lave-linge', 'Sèche-linge', 'Lave-vaisselle',
               'Télévision', 'Chauffage', 'Jardin', 'Balcon', 'Terrasse', 'Barbecue',
               'Cheminée', 'Ascenseur', 'Arrivée autonome', 'Entrée privée',
               'Animaux acceptés', 'Borne de recharge', 'Billard', 'Ping-pong', "Au bord de l'eau",
               'Au pied des pistes', 'Salle de sport', 'Linge de maison', 'Coin bureau', 'Lit bébé',
               'Chaise haute', 'Baignoire', 'Salon de jardin', 'Four', 'Micro-ondes', 'Cafetière',
               'Bouilloire', 'Grille-pain', 'Réfrigérateur', 'Congélateur', 'Sèche-cheveux',
               'Fer à repasser', 'Logement de plain-pied', 'Parking dans la rue',
               'Parking payant sur place', 'Parking payant à proximité']
# Équipements jamais affichés sur la fiche (doublon d'un autre, ou sans intérêt pour le voyageur)
HIDE_AM = {'Linge & nécessaire', 'Séjours longue durée'}

# Projection sur la carte illustrée de Bourgogne (carte-bourgogne.svg, viewBox 1500x1180)
MAP = dict(minlon=2.845190, maxlat=48.399390, kx=0.678446, scale=490.3163, offx=500.351, offy=40.0, W=1500.0, H=1180.0)
def map_pos(lat, lon):
    if lat is None or lon is None or not (45.8 <= lat <= 48.5 and 2.7 <= lon <= 5.7):
        return (None, None)
    x = MAP['offx'] + (lon - MAP['minlon']) * MAP['kx'] * MAP['scale']
    y = MAP['offy'] + (MAP['maxlat'] - lat) * MAP['scale']
    return (round(x / MAP['W'] * 100, 2), round(y / MAP['H'] * 100, 2))
SKI_CITIES = {"Les Belleville", "Demi-Quartier", "Megève"}
SEA_CITIES = {"La Londe-les-Maures"}


def load_env():
    for k in ("HOSTAWAY_ACCOUNT_ID", "HOSTAWAY_API_KEY"):
        if os.environ.get(k):
            continue
        envp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
        if os.path.exists(envp):
            for line in open(envp, encoding="utf-8"):
                line = line.strip()
                if line.startswith(k + "="):
                    os.environ[k] = line.split("=", 1)[1].strip().strip('"').strip("'")


def get_token():
    acc = os.environ["HOSTAWAY_ACCOUNT_ID"]; key = os.environ["HOSTAWAY_API_KEY"]
    data = urllib.parse.urlencode({
        "grant_type": "client_credentials", "client_id": acc,
        "client_secret": key, "scope": "general"}).encode()
    req = urllib.request.Request(API + "/accessTokens", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Cache-control": "no-cache"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]


def api_get(path, tok, params=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    return json.loads(urllib.request.urlopen(req, timeout=90).read())


def clean_name(s):
    s = (s or "").replace("\xa0", " ").strip().strip('"').strip("«»").strip().strip('"').strip()
    return re.sub(r"\s+", " ", s)


def cover_url(l):
    imgs = [i for i in (l.get("listingImages") or []) if i.get("url")]
    imgs.sort(key=lambda i: (i.get("sortOrder") or 0))
    return imgs[0]["url"] if imgs else (l.get("thumbnailUrl") or "")


def type_of(bedrooms):
    return {0: "Studio", 1: "T2", 2: "T3", 3: "T4", 4: "T5"}.get(bedrooms, "T6+")


def clean_desc(t, limit=4500):
    """Texte de l'annonce, retours à la ligne gardés (la fiche en fait des paragraphes et des listes).
    La mention de copyright et les phrases propres à Airbnb n'ont rien à faire sur notre site."""
    t = re.sub(r"[ \t]*Copyright\s*©[^\n]*?r[ée]serv[ée]s\.?(?:\s*Y\.B\.)?", "", (t or ""), flags=re.I)
    lines = []
    for x in t.replace("\r", "").split("\n"):
        x = re.sub(r"[ \t\xa0]+", " ", x).strip()
        if x and not re.search(r"\bairbnb\b", x, re.I):
            lines.append(x)
    t = "\n".join(lines)
    if len(t) > limit:
        cut = max(t.rfind(". ", 0, limit), t.rfind("\n", 0, limit))
        t = t[:cut + 1].rstrip() if cut > limit * .6 else t[:t.rfind(" ", 0, limit)].rstrip(",;:- ") + "…"
    return t


def prop_record(l):
    imgs = [i for i in (l.get("listingImages") or []) if i.get("url")]
    imgs.sort(key=lambda i: (i.get("sortOrder") or 0))
    photos = [i["url"] for i in imgs][:24]
    am_fr, seen = [], set()
    for a in (l.get("listingAmenities") or []):
        fr = AMENITY_FR.get(a.get("amenityName", ""))
        if fr and fr not in seen and fr not in HIDE_AM:
            seen.add(fr); am_fr.append(fr)
    am_fr.sort(key=lambda x: PRIORITY_AM.index(x) if x in PRIORITY_AM else 99)
    desc = clean_desc(l.get("description"))
    mx, my = map_pos(l.get("lat"), l.get("lng"))
    return {
        "id": l.get("id"),
        "name": clean_name(l.get("name") or l.get("internalListingName") or f"Logement {l.get('id')}"),
        "city": l.get("city") or "",
        "guests": l.get("personCapacity") or 0,
        "bedrooms": l.get("bedroomsNumber") or 0,
        "bathrooms": l.get("bathroomsNumber") or 0,
        "price": int(round(l.get("price") or 0)),
        "rating": l.get("averageReviewRating"),
        "cover": (photos[0] if photos else cover_url(l)),
        "photos": photos,
        # originaux des 5 premières photos (localize_images les remplace par des copies allégées) : plein écran
        "full": photos[:5],
        "description": desc,
        "amenities": am_fr[:36],
        "checkIn": l.get("checkInTimeStart"),
        "checkOut": l.get("checkOutTime"),
        "lat": l.get("lat"),
        "lng": l.get("lng"),
        "mapx": mx,
        "mapy": my,
        "type": type_of(l.get("bedroomsNumber") or 0),
        "cleaningFee": int(round(l.get("cleaningFee") or 0)),
        # Caution supprimée sur la réservation directe (décision Terence, 19/08/2026) :
        # on ne l'exporte plus vers le site, même si Hostaway en porte encore une.
        # Pour la rétablir un jour : remettre int(round(l.get("refundableDamageDeposit") or 0)).
        "deposit": 0,
        "markup": round(float(l.get("bookingEngineMarkup") or 1.0), 4),
        # majoration Airbnb (lecture seule) : sert au prix barré « sur Airbnb » côté site
        "amk": round(float(l.get("airbnbOfficialListingMarkup") or 1.0), 4),
        "minNights": int(l.get("minNights") or 1),
        "currency": l.get("currencyCode") or "EUR",
        "instant": 1 if l.get("instantBookable") else 0,
        # conditions d'annulation du moteur Hostaway (texte affiché par logement.html, table CXL)
        "cxl": l.get("cancellationPolicyId"),
    }


def clean_review(t):
    t = t or ""
    m = re.search(r"Positive\s*:\s*(.+?)(?:Negative\s*:|$)", t, re.S | re.I)
    if m:
        t = m.group(1)
    return re.sub(r"\s+", " ", t).strip().strip("-").strip()


def is_french(t):
    tl = " " + t.lower() + " "
    fr = sum(w in tl for w in (" le ", " la ", " les ", " très ", " est ", " et ", " avec ",
                               " logement", " séjour", " propre", " bien ", " nous ", " tout ", " sur "))
    es = sum(w in tl for w in (" muy ", " está ", " habitac", " apartamento", " bonito", " ubicaci",
                               " todo ", " buena", " grande ", " casa "))
    return fr >= 2 and fr > es


def first_name(n):
    n = (n or "").strip().split(" ")[0]
    return (n[:1].upper() + n[1:].lower()) if n else "Voyageur"


def fetch_all_reviews(tok, max_pages=12):
    """Récupère tous les avis (paginés, 500/page)."""
    out = []
    for p in range(max_pages):
        res = api_get("/reviews", tok, {"limit": 500, "offset": p * 500}).get("result", []) or []
        out.extend(res)
        if len(res) < 500:
            break
    return out


def aggregate_listing_reviews(all_reviews, per=6):
    """Par logement : nombre d'avis publiés + meilleurs commentaires FR (prénom + texte)."""
    counts, cands = {}, {}
    for r in all_reviews:
        if r.get("type") != "guest-to-host" or r.get("status") != "published":
            continue
        lid = r.get("listingMapId")
        if lid is None:
            continue
        counts[lid] = counts.get(lid, 0) + 1
        txt = clean_review(r.get("publicReview"))
        if 40 <= len(txt) <= 240 and "negative" not in txt.lower() and is_french(txt):
            cands.setdefault(lid, []).append({"rating": r.get("rating") or 0,
                                              "name": first_name(r.get("guestName")), "text": txt})
    out = {}
    for lid, c in counts.items():
        items = sorted(cands.get(lid, []), key=lambda x: (-(x["rating"] or 0), -len(x["text"])))
        seen, picked = set(), []
        for it in items:
            if it["name"] in seen:
                continue
            seen.add(it["name"]); picked.append({"name": it["name"], "text": it["text"], "rating": it["rating"] or None})
            if len(picked) >= per:
                break
        out[lid] = {"count": c, "reviews": picked}
    return out


def pick_reviews(res, byid, n=6):
    cands = []
    for r in res:
        if r.get("type") != "guest-to-host" or r.get("status") != "published":
            continue
        txt = clean_review(r.get("publicReview"))
        if first_name(r.get("guestName")) == "Voyageur":  # accueil : seulement des avis signés d'un prénom
            continue
        txt = txt[:1].upper() + txt[1:]
        if not (45 <= len(txt) <= 230) or "negative" in txt.lower() or not is_french(txt):
            continue
        listing = byid.get(r.get("listingMapId"))
        city = (listing.get("city") if listing else "") or ""
        cands.append({
            "rating": r.get("rating") or 9,
            "name": first_name(r.get("guestName")),
            "place": city or "Séjour vérifié",
            "text": txt,
        })
    cands.sort(key=lambda x: (-x["rating"], -len(x["text"])))
    seen, out = set(), []
    for c in cands:
        if c["name"] in seen:
            continue
        seen.add(c["name"]); out.append({k: c[k] for k in ("name", "place", "text", "rating")})
        if len(out) >= n:
            break
    return out


def family_key(name):
    """Clé de regroupement par « famille » de logement (évite d'afficher 4 fois le même château)."""
    n = (name or "").strip()
    n = re.split(r'\s+[-–—·]\s+', n)[0]   # avant un séparateur « - »
    n = re.sub(r'\s*\(\d+\)\s*$', '', n)  # « (2) » final
    n = re.sub(r'\s+\d+\s*$', '', n)       # numéro final
    return (n.strip() or (name or "")).lower()


def fetch_fees(tok, records):
    """Frais du canal « réservation en direct » (moteur Hostaway, channelId 0) par logement,
    exportés en compact dans chaque fiche : t=titre, a=montant, p=1 si pourcentage, r=1 si
    fondu dans le prix/nuit (displayInRent). Le site recalcule ainsi EXACTEMENT le total que
    le voyageur paiera sur le moteur (Frais de plateforme 5 %, Frais CB 2,62 %, caution 2 €)."""
    import time
    n = 0
    for r in records:
        try:
            res = api_get(f"/listingFeeSettings/{r['id']}", tok).get("result") or []
        except Exception as e:
            print(f"  frais {r['id']} échoués: {e}"); r["fees"] = []; continue
        r["fees"] = [{"t": f.get("feeTitle") or "Frais", "a": float(f.get("amount") or 0),
                      "p": 1 if f.get("amountType") == "percent" else 0, "r": 1 if f.get("displayInRent") else 0}
                     for f in res if f.get("channelId") == 0 and f.get("amount")
                     and "bookingEngine" in (f.get("appearsIn") or [])]
        n += 1
        time.sleep(0.08)
    print(f"frais direct : {n}/{len(records)} logements lus")


def fetch_availability(tok, records, days=400):
    """Pré-charge dispo + prix/nuit par logement via /listings/{id}/calendar.
    Écrit avail/{id}.json compact (jours dispo → prix de base). Le token reste
    côté CI : il n'est JAMAIS exposé au navigateur (site statique)."""
    import time, datetime
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(here, "avail")
    os.makedirs(out_dir, exist_ok=True)
    start = datetime.date.today()
    end = start + datetime.timedelta(days=days)
    ok = 0
    for r in records:
        lid = r["id"]
        try:
            cal = api_get(f"/listings/{lid}/calendar", tok,
                          {"startDate": start.isoformat(), "endDate": end.isoformat()})
            rows = cal.get("result", []) or []
        except Exception as e:
            print(f"  calendrier {lid} échoué: {e}")
            continue
        days_map, ms_map = {}, {}
        for row in rows:
            d = row.get("date")
            if not d:
                continue
            status = (row.get("status") or "").lower()
            if not row.get("isAvailable") or status in ("reserved", "blocked", "unavailable"):
                continue
            price = row.get("price")
            if price is None:
                continue
            days_map[d] = int(round(price))
            mstay = row.get("minimumStay") or 0
            if mstay and mstay > 1:
                ms_map[d] = int(mstay)
        payload = {
            "id": lid, "name": r.get("name"),
            "currency": r.get("currency") or "EUR",
            "cleaningFee": r.get("cleaningFee") or 0,
            "deposit": r.get("deposit") or 0,
            "markup": r.get("markup") or 1.0,
            "fees": r.get("fees") or [],
            "minNights": r.get("minNights") or 1,
            "instant": r.get("instant") or 0,
            "guests": r.get("guests") or 0,
            "updated": os.environ.get("BUILD_DATE", start.isoformat()),
            "days": days_map,
        }
        if ms_map:
            payload["minStay"] = ms_map
        with open(os.path.join(out_dir, f"{lid}.json"), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        ok += 1
        time.sleep(0.12)
    print(f"avail/ : {ok}/{len(records)} calendriers pré-chargés")
    return ok


def patch_static_counts(count):
    """Synchronise le nombre de logements codé en dur dans les métadonnées et
    compteurs statiques d'index.html / catalogue.html avec le compte réel."""
    here = os.path.dirname(os.path.abspath(__file__))
    for fn in ("index.html", "catalogue.html"):
        p = os.path.join(here, fn)
        s = open(p, encoding="utf-8").read()
        s2 = re.sub(r"\b\d{2,4}(?=\s(?:locations|logements) d['’]exception)", str(count), s)
        s2 = re.sub(r"(nos )\d{2,4}( locations)", rf"\g<1>{count}\g<2>", s2)
        s2 = re.sub(r'(id="(?:stat-count|cat-count|sim-count)"[^>]*>)\d{2,4}', rf"\g<1>{count}", s2)
        if s2 != s:
            with open(p, "w", encoding="utf-8") as f:
                f.write(s2)
            print(f"{fn} : compteur logements mis à jour → {count}")


def write_seo(records):
    """robots.txt + sitemap.xml (accueil, catalogue, propriétaires, légal + 1 URL/logement)."""
    import datetime
    here = os.path.dirname(os.path.abspath(__file__))
    today = os.environ.get("BUILD_DATE", datetime.date.today().isoformat())
    with open(os.path.join(here, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    urls = []
    def u(loc, prio, freq):
        urls.append(f"  <url><loc>{SITE}/{loc}</loc><lastmod>{today}</lastmod>"
                    f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>")
    u("", "1.0", "daily")
    u("catalogue.html", "0.9", "daily")
    u("sejourner.html", "0.9", "daily")
    u("entreprises.html", "0.9", "weekly")
    # Pages SEO propriétaires (générées par build_seo_pages.py)
    # conciergerie-chalon-sur-saone.html : canonique = accueil, hors plan du site (20/11/2026)
    for slug in ("conciergerie-macon.html",
                 "conciergerie-tournus.html",
                 "conciergerie-beaune-chagny.html",
                 "conciergerie-givry-cote-chalonnaise.html",
                 "conciergerie-grand-chalon.html"):
        u(slug, "0.9", "weekly")
    u("conseils-proprietaires.html", "0.7", "weekly")
    for slug in ("loi-le-meur-meuble-tourisme.html",
                 "classement-meuble-tourisme-etoiles.html",
                 "rentabilite-location-courte-duree-chalon.html",
                 "choisir-sa-conciergerie-airbnb.html"):
        u("conseils/" + slug, "0.7", "monthly")
    u("a-propos.html", "0.6", "monthly")
    u("guides.html", "0.6", "weekly")
    u("guide-week-end-vignobles.html", "0.5", "monthly")
    u("guide-saone-et-loire-en-famille.html", "0.5", "monthly")
    u("guide-cote-chalonnaise.html", "0.5", "monthly")
    u("mentions-legales.html", "0.2", "yearly")
    u("confidentialite.html", "0.2", "yearly")
    u("cgv.html", "0.2", "yearly")
    for r in records:
        u(f"bien/{r['id']}/", "0.7", "weekly")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(here, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    print(f"sitemap.xml : {len(urls)} URLs ; robots.txt écrit")


def build_dispo_index(days=400):
    """Consolide les dispos de tous les avail/{id}.json en UN seul dispo.json (bitmap compact)
    → recherche par dates sur le catalogue sans charger 122 fichiers côté navigateur."""
    import datetime, glob
    here = os.path.dirname(os.path.abspath(__file__))
    base = datetime.date.today()
    idx = {}
    for fp in glob.glob(os.path.join(here, "avail", "*.json")):
        try:
            data = json.load(open(fp, encoding="utf-8"))
        except Exception:
            continue
        lid = str(data.get("id") or os.path.splitext(os.path.basename(fp))[0])
        daymap = data.get("days") or {}
        # prix de base par nuit (0 = indisponible) → sert au filtre ET au calcul du prix du séjour
        idx[lid] = [int(daymap.get((base + datetime.timedelta(days=i)).isoformat()) or 0) for i in range(days)]
    with open(os.path.join(here, "dispo.json"), "w", encoding="utf-8") as f:
        json.dump({"base": base.isoformat(), "days": days, "listings": idx}, f,
                  ensure_ascii=False, separators=(",", ":"))
    print(f"dispo.json : {len(idx)} logements (fenêtre {days} j)")


CXL_DAYS = {530460: (14, 7), 530461: (30, 14)}   # mêmes règles que logement.html


def _from_price(here, r):
    """Prix « Dès » affiché par la fiche : la nuit libre la moins chère des 4 prochains mois,
    frais par carte compris (même calcul que fromPrice() dans logement.html)."""
    import datetime
    try:
        av = json.load(open(os.path.join(here, "avail", f"{r['id']}.json"), encoding="utf-8"))
    except Exception:
        return r.get("price")
    today = datetime.date.today()
    lo, hi = today.isoformat(), (today + datetime.timedelta(days=120)).isoformat()
    vals = [v for d, v in (av.get("days") or {}).items() if lo <= d < hi and v and v > 0]
    if not vals:
        return r.get("price")
    pct = sum(f["a"] for f in (av.get("fees") or []) if f.get("p") and f.get("r")) / 100
    return int(min(vals) * (av.get("markup") or 1) * (1 + pct) + 0.5)


def _desc_html(text, e):
    """Descriptif complet en HTML (même découpage que formatDesc() dans logement.html)."""
    out, ul = [], False
    for l in (x.strip() for x in str(text or "").split("\n")):
        if not l or re.match(r"copyright", l, re.I) or re.search(r"tous droits réservés", l, re.I):
            continue
        m = re.match(r"(?:[-\u2013\u2014•·→▪►✓✔*]|\d+[.)])\s*(.+)$", l)
        if m:
            if not ul:
                out.append("<ul>"); ul = True
            out.append(f"<li>{e(m.group(1))}</li>"); continue
        if ul:
            out.append("</ul>"); ul = False
        if len(l) < 80 and re.search(r"[:：]$", l):
            out.append("<h3>" + e(re.sub(r"\s*[:：]$", "", l)) + "</h3>")
        else:
            out.append(f"<p>{e(l)}</p>")
    return "".join(out) + ("</ul>" if ul else "")


def _static_listing(r, price, e):
    """Fiche complète écrite en clair dans la page. Google, Bing et ChatGPT lisent ce texte sans
    exécuter le JavaScript ; pour le voyageur, l'affichage interactif le remplace aussitôt."""
    name, city = r.get("name") or f"Logement {r['id']}", r.get("city") or "Bourgogne"
    pl = lambda n, w: f"{n} {w}" + ("s" if n > 1 else "")
    guests = int(r.get("guests") or 2)
    beds, baths = int(r.get("bedrooms") or 0), int(r.get("bathrooms") or 1)
    note = f"{float(r['rating']):.1f}".replace(".", ",") if r.get("rating") else ""
    nb = r.get("reviewCount")
    photo = ((r.get("photos") or [None])[0]) or r.get("cover")
    sub = (f"<span><b>{note}/10</b>" + (f" ({nb} avis)" if nb else "") + "</span>") if note else ""
    parts = [f'<nav class="rs-crumb" aria-label="Fil d\'Ariane"><a href="/catalogue.html">Nos logements</a>'
             f'<span aria-hidden="true">/</span><span>{e(city)}</span></nav>',
             f'<div class="rs-titlebar"><div><h1 class="rs-h1">{e(name)}</h1><p class="rs-sub">{sub}<span>{e(city)}</span></p></div></div>']
    if photo:
        parts.append(f'<div class="rs-galwrap"><div class="rs-gal n1"><img src="{e(photo)}" alt="{e(name)}, {e(city)}"></div></div>')
    info = [pl(guests, "voyageur"), pl(beds, "chambre") if beds else "studio",
            f"{baths} salle" + ("s" if baths > 1 else "") + " de bain"]
    lead = f"{name} accueille jusqu'à {pl(guests, 'voyageur')} à {city}, en Bourgogne ({', '.join(info[1:])})."
    if price:
        lead += f" En réservation directe, dès {price} € la nuit."
    parts.append(f'<section class="rs-sec"><p class="rs-lead">{e(lead)}</p></section>')
    desc = _desc_html(r.get("description"), e)
    if desc:
        parts.append(f'<section class="rs-sec"><h2 class="rs-h2">Le logement</h2><div class="rs-desc">{desc}</div></section>')
    if r.get("amenities"):
        parts.append('<section class="rs-sec"><h2 class="rs-h2">Les équipements</h2><p>' + e(", ".join(r["amenities"])) + ".</p></section>")
    revs = [v for v in (r.get("reviews") or []) if v.get("text")]
    if revs:
        parts.append('<section class="rs-sec"><h2 class="rs-h2">Les avis des voyageurs</h2>' + "".join(
            f'<figure class="rs-rev"><blockquote>{e(v["text"])}</blockquote><figcaption>{e(v.get("name") or "Voyageur")}</figcaption></figure>'
            for v in revs) + "</section>")
    know = []
    if r.get("checkIn"):
        know.append(f"Arrivée à partir de {int(r['checkIn'])} h.")
    if r.get("checkOut"):
        know.append(f"Départ avant {int(r['checkOut'])} h.")
    cx = CXL_DAYS.get(r.get("cxl"))
    if cx:
        know.append(f"Annulation gratuite jusqu'à {cx[0]} jours avant l'arrivée, puis remboursée à 50 % jusqu'à {cx[1]} jours avant.")
    parts.append('<section class="rs-sec"><h2 class="rs-h2">Bon à savoir</h2><p>' + e(" ".join(know)) +
                 ' Logement confié à SH Développement, conciergerie à Chalon-sur-Saône : <a href="tel:+33659327710">06 59 32 77 10</a>.</p>'
                 '<p><a href="/catalogue.html">Voir tous nos logements</a></p></section>')
    return "".join(parts)


def patch_catalogue_list(records):
    """Liste de tous les logements par ville, en vrais liens, au bas du catalogue : sans elle,
    les moteurs ne trouvent aucune fiche en lisant la page (grille construite en JavaScript)."""
    import html as _h
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "catalogue.html")
    s = open(p, encoding="utf-8").read()
    a, b = "<!-- LISTE-VILLES -->", "<!-- /LISTE-VILLES -->"
    if a not in s or b not in s:
        return
    towns = {}
    for r in records:
        towns.setdefault(r.get("city") or "Bourgogne", []).append(r)
    e = lambda t: _h.escape(str(t), quote=True)
    blocks = []
    for city, rs in sorted(towns.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        links = "".join(f'<li><a href="/bien/{r["id"]}/">{e(r.get("name") or r["id"])}</a> '
                        f'({int(r.get("guests") or 2)} pers.)</li>'
                        for r in sorted(rs, key=lambda x: str(x.get("name") or "").lower()))
        blocks.append(f'<div><h3>{e(city)}</h3><ul>{links}</ul></div>')
    s2 = s[:s.index(a) + len(a)] + "\n" + "\n".join(blocks) + "\n" + s[s.index(b):]
    if s2 != s:
        with open(p, "w", encoding="utf-8") as f:
            f.write(s2)
    print(f"catalogue.html : liste par ville ({len(records)} logements, {len(towns)} villes)")


def generate_listing_pages(records):
    """Génère bien/{id}/index.html à partir du gabarit logement.html : title/description
    uniques, Open Graph, JSON-LD LodgingBusiness, repli <noscript>. Chaque logement a ainsi
    une URL propre indexable (≠ logement.html?id= rendu 100 % en JavaScript)."""
    import html as _h
    here = os.path.dirname(os.path.abspath(__file__))
    tpl_path = os.path.join(here, "logement.html")
    if not os.path.exists(tpl_path):
        print("logement.html introuvable — pages logement non générées"); return
    tpl = open(tpl_path, encoding="utf-8").read()
    e = lambda s: _h.escape(str(s), quote=True)
    n = 0
    for r in records:
        lid = r["id"]
        name = r.get("name") or f"Logement {lid}"
        city = r.get("city") or "Bourgogne"
        typ = r.get("type") or ""
        url = f"{SITE}/bien/{lid}/"
        cover = r.get("cover") or ""
        cover_abs = cover if str(cover).startswith("http") else (SITE + cover if cover else "")
        photo0 = ((r.get("photos") or [None])[0]) or cover
        desc = re.sub(r"\s+", " ", (r.get("description") or "")).strip()
        if len(desc) > 158:
            desc = desc[:158].rsplit(" ", 1)[0] + "…"
        if not desc:
            desc = (f"{name} à {city} : jusqu'à {r.get('guests') or 2} voyageurs. Location de "
                    f"tourisme en Bourgogne, réservation en direct moins cher que sur Airbnb et Booking.")
        title = f"{name} · {city}" + (f" · {typ}" if typ else "") + " | SH Développement"
        price = _from_price(here, r)
        ld = {
            "@context": "https://schema.org", "@type": "LodgingBusiness",
            "name": name, "url": url, "image": ([cover_abs] if cover else []),
            "address": {"@type": "PostalAddress", "addressLocality": city,
                        "addressRegion": "Bourgogne-Franche-Comté", "addressCountry": "FR"},
            "priceRange": (f"À partir de {price} € / nuit" if price else "€€"),
            "telephone": "+33659327710",
        }
        ld["description"] = desc
        if r.get("checkIn"):
            ld["checkinTime"] = f"{int(r['checkIn']):02d}:00"
        if r.get("checkOut"):
            ld["checkoutTime"] = f"{int(r['checkOut']):02d}:00"
        if r.get("lat") and r.get("lng"):
            ld["geo"] = {"@type": "GeoCoordinates", "latitude": r["lat"], "longitude": r["lng"]}
        if r.get("rating"):
            ld["aggregateRating"] = {"@type": "AggregateRating",
                                     "ratingValue": round(float(r["rating"]), 1),
                                     "bestRating": 10, "worstRating": 0}
            if r.get("reviewCount"):
                ld["aggregateRating"]["reviewCount"] = r["reviewCount"]
        if r.get("amenities"):
            ld["amenityFeature"] = [{"@type": "LocationFeatureSpecification", "name": a}
                                    for a in r["amenities"][:12]]
        head = (
            f'<title>{e(title)}</title>\n'
            f'<meta name="description" content="{e(desc)}">\n'
            f'<link rel="canonical" href="{url}">\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:site_name" content="SH Développement">\n'
            '<meta property="og:locale" content="fr_FR">\n'
            f'<meta property="og:title" content="{e(title)}">\n'
            f'<meta property="og:description" content="{e(desc)}">\n'
            f'<meta property="og:url" content="{url}">\n'
            + (f'<meta property="og:image" content="{e(cover_abs)}">\n' if cover else '')
            + '<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{e(title)}">\n'
            f'<meta name="twitter:description" content="{e(desc)}">\n'
            + (f'<meta name="twitter:image" content="{e(cover_abs)}">\n' if cover else '')
            + (f'<link rel="preload" as="image" href="{e(photo0)}" fetchpriority="high">\n' if photo0 else '')
            + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>'
        )
        page = tpl.replace('<title>Logement | SH Développement</title>', head)
        emb = json.dumps(r, ensure_ascii=False).replace('</', '<\\/')
        page = page.replace(
            "const id = parseInt(new URLSearchParams(location.search).get('id'), 10);",
            f"window.__PREL = {emb};\nconst id = {lid};")
        # chemins absolus (la page vit dans /bien/{id}/)
        page = page.replace('src="img/', 'src="/img/').replace('href="index.html', 'href="/index.html')
        # fiche écrite en clair à la place de « Chargement du logement… »
        load = '<div id="loading" class="py-32 text-center text-muted">Chargement du logement…</div>'
        assert load in page, "gabarit logement.html : bloc #loading introuvable"
        page = page.replace(load, '<div id="loading">' + _static_listing(r, price, e) + '</div>')
        page = page.replace('<p class="font-display text-3xl">Logement introuvable</p>', '')
        out_dir = os.path.join(here, "bien", str(lid))
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        n += 1
    # Logements sortis du parc : leur page /bien/{id}/ ne doit plus présenter une offre
    # (prix, calendrier, bouton payer) → remplacée par une redirection vers le catalogue.
    keep = {str(r["id"]) for r in records}
    out_dir = os.path.join(here, "bien")
    gone = 0
    for d in sorted(os.listdir(out_dir)):
        if d in keep or not os.path.isdir(os.path.join(out_dir, d)):
            continue
        with open(os.path.join(out_dir, d, "index.html"), "w", encoding="utf-8") as f:
            f.write('<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>SH Développement</title>'
                    '<meta name="robots" content="noindex, follow"><link rel="canonical" href="/catalogue.html">'
                    '<meta http-equiv="refresh" content="0; url=/catalogue.html"><script>location.replace("/catalogue.html")</script>'
                    '</head><body><p>Ce logement n\'est plus proposé. <a href="/catalogue.html">Voir nos logements</a></p></body></html>\n')
        gone += 1
    print(f"bien/ : {n} pages logement statiques générées (SEO + Open Graph + JSON-LD) ; {gone} logements sortis → redirection catalogue")


def build_cities(records):
    """cities.json — villes + nb de logements, pour l'autocomplétion du champ Destination."""
    cnt = {}
    for r in records:
        c = (r.get("city") or "").strip()
        if c:
            cnt[c] = cnt.get(c, 0) + 1
    def _alpha(name):
        # tri alphabétique insensible aux accents (Mâcon entre L et N, pas après Z)
        return unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower()
    cities = [{"name": k, "n": v} for k, v in sorted(cnt.items(), key=lambda kv: _alpha(kv[0]))]
    with open("cities.json", "w", encoding="utf-8") as f:
        json.dump({"cities": cities}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"cities.json : {len(cities)} villes")




def localize_images(records):
    """Auto-héberge en WebP optimisé la couverture + les 5 premières photos de chaque logement
    (S3 Hostaway sert ~500 Ko/photo en HTTP/1.1 ; on sert ~60-120 Ko depuis notre domaine en HTTP/2).
    Les URLs des records sont réécrites vers /img/l/{id}-{k}.webp ; le reste de la galerie reste sur S3."""
    try:
        from PIL import Image
    except ImportError:
        print("Pillow absent : photos laissées sur S3"); return
    import io, urllib.request
    here = os.path.dirname(os.path.abspath(__file__))
    d = os.path.join(here, "img", "l")
    os.makedirs(d, exist_ok=True)
    # sources.json : adresse Hostaway d'où vient chaque image. Quand les photos d'une annonce sont
    # changées ou remises dans un autre ordre, l'adresse change : l'image est refaite.
    src_path = os.path.join(d, "sources.json")
    try:
        src = json.load(open(src_path, encoding="utf-8"))
    except Exception:
        src = {}
    def thumb(im):
        return list(im.convert("L").resize((12, 8), Image.BILINEAR).getdata())
    def refresh(job):
        """Télécharge une photo si elle est nouvelle ou a changé. Rend (nom, utilisable, refaite, échec)."""
        name, k, u, width = job
        out = os.path.join(d, name)
        have = os.path.exists(out)
        if have and src.get(name) == u:
            return name, True, False, False
        try:
            data = urllib.request.urlopen(u, timeout=30).read()
            im = Image.open(io.BytesIO(data)).convert("RGB")
            if have:  # même photo qu'avant (source inconnue jusqu'ici) : on garde le fichier
                a, b = thumb(im), thumb(Image.open(out))
                if sum(abs(x - y) for x, y in zip(a, b)) / len(a) < 6:
                    src[name] = u
                    return name, True, False, False
            if im.width > width:
                im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            im.save(out, "WEBP", quality=78, method=6)
            small = out.replace("-c.webp", "-c480.webp")
            if k == "c" and os.path.exists(small):
                os.remove(small)
            src[name] = u
            return name, True, True, False
        except Exception:
            return name, have, False, True

    from concurrent.futures import ThreadPoolExecutor
    todo = []
    for r in records:
        if str(r.get("cover") or "").startswith("http"):
            todo.append((f"{r['id']}-c.webp", "c", r["cover"], 800))
        for i, u in enumerate((r.get("photos") or [])[:5]):
            if str(u).startswith("http"):
                todo.append((f"{r['id']}-{i}.webp", str(i), u, 1200 if i == 0 else 700))
    with ThreadPoolExecutor(8) as ex:
        state = {x[0]: x for x in ex.map(refresh, todo)}
    done, fail = sum(x[2] for x in state.values()), sum(x[3] for x in state.values())

    wanted = set()
    for r in records:
        jobs = []
        if r.get("cover"):
            jobs.append(("c", r["cover"]))
        for i, u in enumerate((r.get("photos") or [])[:5]):
            jobs.append((str(i), u))
        for k, u in jobs:
            if not str(u).startswith("http"):
                wanted.add(os.path.basename(str(u))); continue
            name = f"{r['id']}-{k}.webp"
            out = os.path.join(d, name)
            if not state.get(name, (0, False))[1]:
                continue
            wanted.add(name)
            path = f"/img/l/{name}"
            if k == "c":
                small = out.replace("-c.webp", "-c480.webp")
                if not os.path.exists(small):
                    try:
                        im = Image.open(out)
                        if im.width > 480:
                            im = im.resize((480, round(im.height * 480 / im.width)), Image.LANCZOS)
                        im.save(small, "WEBP", quality=76, method=6)
                    except Exception:
                        pass
                if os.path.exists(small):
                    wanted.add(os.path.basename(small))
                r["cover"] = path
            else:
                r["photos"][int(k)] = path
        # nombre de photos hébergées chez nous : vignettes qui défilent dans le catalogue (/img/l/{id}-{k}.webp)
        r["np"] = sum(1 for u in (r.get("photos") or [])[:5] if str(u).startswith("/img/l/"))
    for fn in os.listdir(d):
        if fn.endswith(".webp") and fn not in wanted:
            os.remove(os.path.join(d, fn))
    with open(src_path, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in sorted(src.items()) if k in wanted}, f, ensure_ascii=False, indent=0)
    print(f"img/l : {done} nouvelles images optimisées, {fail} échecs, {len(wanted)} référencées")




def main():
    load_env()
    tok = get_token()
    listings = api_get("/listings", tok, {"limit": 500}).get("result", [])
    listings = [l for l in listings if l.get("price")]

    # Loyers médians par type (pour le simulateur)
    by_type = {}
    for l in listings:
        t = type_of(l.get("bedroomsNumber") or 0)
        by_type.setdefault(t, []).append(int(round(l["price"])))
    adr = {t: int(statistics.median(v)) for t, v in by_type.items() if v}
    # T5 / T6+ : trop peu de biens, et médianes tirées vers le haut par quelques villas
    # d'exception (250 et 350 €/nuit = ~3 000 et ~4 200 €/mois, incohérent face au T4).
    # On les dérive du T4 avec un palier de +200 €/mois net propriétaire par typologie.
    # Relatif et non figé : la médiane T4 bouge à chaque synchro, l'écart doit suivre.
    # Le simulateur affiche adr x 30,4 j x occupation x 72 % ; palier calé sur 55 %.
    STEP_ADR = 200 / (30.4 * 0.55 * 0.72)  # ~16,6 €/nuit = +200 €/mois
    if adr.get("T4"):
        adr["T5"] = round(adr["T4"] + STEP_ADR, 1)
        adr["T6+"] = round(adr["T4"] + 2 * STEP_ADR, 1)

    # Retirés ici : plus de fiche, de catalogue, de calendrier ni de sitemap pour ces logements
    listings = [l for l in listings if l.get("id") not in EXCLUDED_IDS]
    for i in EXCLUDED_IDS:
        try:
            os.remove(os.path.join(os.path.dirname(os.path.abspath(__file__)), "avail", f"{i}.json"))
        except FileNotFoundError:
            pass

    # Tous les enregistrements (réutilisés pour la galerie ET le catalogue)
    records = [prop_record(l) for l in listings]
    byrec = {r["id"]: r for r in records}
    fetch_fees(tok, records)
    localize_images(records)

    # Galerie « Du studio en centre-ville à la maison de campagne » : sélection choisie à la main,
    # MÉLANGE volontaire appartements / maisons (demande Terence 21/12/2026 : site moins haut de gamme,
    # une propriétaire pensait que son logement ne nous conviendrait pas). Affichée dans l'ordre de la
    # liste (alternance appartement / maison) ; complétée par les mieux notés si un id venait à manquer.
    FEATURED_PINNED = [
        630716,  # Le secret de Saint-Laurent (Chalon, T2)
        644209,  # La Longère Bressane (Saint-Martin-en-Bresse / MAUCHAMP)
        645840,  # Le fjord (Mâcon, T2)
        470939,  # Le Verger Secret (Saint-Loup-de-Varennes)
        581584,  # Boucicaut Yellow Studio (Chalon)
        570611,  # Le Chai des Écluses gîtes 4* (Saint-Léger-sur-Dheune / CHASSIGNEUX)
        580568,  # Le duplex de L'impasse (Chalon, T2)
        474343,  # Charmant gîte 3* (Givry / Russilly)
    ]
    featured = [byrec[i] for i in FEATURED_PINNED if i in byrec]
    if len(featured) < 8:  # filet de sécurité : compléter avec les mieux notés
        have = {r["id"] for r in featured} | set(EXTRA_IDS)
        fillers = sorted((r for r in records if r["id"] not in have and r.get("cover") and (r.get("price") or 0) > 0),
                         key=lambda r: -(r.get("rating") or 0))
        featured += fillers[:8 - len(featured)]
    extras = [byrec[i] for i in EXTRA_IDS if i in byrec]
    byid = {l.get("id"): l for l in listings}

    communes = sorted({(l.get("city") or "").strip() for l in listings if l.get("city")})
    try:
        all_reviews = fetch_all_reviews(tok)
        reviews = pick_reviews(all_reviews, byid)
        per_listing_reviews = aggregate_listing_reviews(all_reviews)
        for r in records:
            pr = per_listing_reviews.get(r["id"])
            if pr:
                r["reviewCount"] = pr["count"]
                r["reviews"] = pr["reviews"]
        print(f"avis : {len(all_reviews)} récupérés, {len(per_listing_reviews)} logements notés")
    except Exception as e:
        print("avis non récupérés:", e); reviews = []
    out = {
        "count": len(listings),
        "communes": len(communes),
        "adr": adr,
        "featured": featured,
        "extras": extras,
        "reviews": reviews,
    }
    if os.environ.get("BUILD_DATE"):
        out["updated"] = os.environ["BUILD_DATE"]

    # Catalogue complet (toutes les fiches, pour le site sans dépendance Hostaway)
    catalogue = list(records)
    catalogue.sort(key=lambda x: (-(x.get("rating") or 0), x.get("name") or ""))

    here = os.path.dirname(os.path.abspath(__file__))
    SLIM_OFF = ("description", "photos", "full", "reviews", "checkIn", "checkOut")
    out["featured"] = [{k: v for k, v in r.items() if k not in SLIM_OFF} for r in featured]
    out["extras"] = [{k: v for k, v in r.items() if k not in SLIM_OFF} for r in extras]
    with open(os.path.join(here, "data.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    # catalogue.json allégé : la page de recherche n'utilise ni description ni photos
    # (les pages /bien/ ont leur propre copie complète inlinée via __PREL)
    slim = [{k: v for k, v in r.items() if k not in SLIM_OFF} for r in catalogue]
    with open(os.path.join(here, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump({"count": len(slim), "listings": slim}, f, ensure_ascii=False)
    print(f"data.json écrit : {out['count']} logements, {out['communes']} communes, "
          f"types={adr}, {len(featured)} en vedette, {len(reviews)} avis réels ; "
          f"catalogue.json : {len(catalogue)} fiches complètes")

    # Réservation directe : pré-chargement dispo/prix (token côté CI) + socle SEO + pages statiques
    if os.environ.get("SKIP_AVAIL") != "1":
        try:
            fetch_availability(tok, records)
        except Exception as e:
            print("disponibilités échouées:", e)
    write_seo(records)
    build_dispo_index()
    build_cities(records)
    patch_static_counts(len(catalogue))
    patch_catalogue_list(catalogue)
    generate_listing_pages(records)


if __name__ == "__main__":
    main()
