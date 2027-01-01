#!/usr/bin/env python3
"""Génère les pages du site (index.html, stade.html, horsstade.html, records.html + data.js) et la couche GOLD.

Entrées :
  - le SILVER (out/silver/SILVER_performances.csv) : performances SI-FFA et athle.fr, avec LICENCE et PROVENANCE
  - le classeur des records du club (acl_records_club_*.xlsx, feuille « Records »)
  - la saisie manuelle et le fichier d'exclusions par licence (facultatifs, jamais publiés)

La lecture, le rattachement aux épreuves, les records, les relais, la saisie manuelle et les exclusions RGPD
sont fournis par le package `athletics-performance` ; ce script assemble le jeu de données (data.js)
et le met dans les pages. Il écrit aussi le GOLD des records et complète le silver des « records historiques ».
Normalement lancé par build/pipeline.py ; seul : python build/build_site.py --silver out/silver/SILVER_performances.csv --records … 

Le script s'arrête (code 1) sans rien écrire si un contrôle échoue ; --force pour passer outre.
"""
import argparse, collections, csv, datetime, hashlib, json, os, re, sys, urllib.request

import gold, silver
from records_masters import completer_masters, regrouper_m0
from noms_affichage import noms_relais, prenom_nom

from athletics_performance.club_records import (
    analyze_relays, read_records_workbook, unverified_records_report,
)
from athletics_performance.diagnostics import Diagnostics
from athletics_performance.formatting import format_result, int_to_date_fr
from athletics_performance.manual_entries import read_manual_entries
from athletics_performance.privacy import Exclusions
from athletics_performance.rules import is_wind_legal, siffa_masters_bracket
from athletics_performance.outdoor import build_outdoor_results
from athletics_performance.siffa import build_club_results

from acl_settings import ACL_PERIODES, CATEGORIES_REGROUPEES, ETIQUETTES   # réglages propres à l'ACL (la bibliothèque est générique)

SEX_IDX = {"M": 0, "F": 1, "X": 2}   # codes harmonisés du package → indices du JSON du dashboard

HERE = os.path.dirname(os.path.abspath(__file__))
DIAG = Diagnostics()


def tk(x):
    """clé de comparaison de noms : mots triés, tirets = espaces (Prénom NOM = NOM Prénom)"""
    return ' '.join(sorted(re.sub(r'-', ' ', x.lower()).split()))


# ───────────────────────── jeu de données de la page ─────────────────────────
def construire_donnees(H, RECS, EX, relais_patches=None, relais_events=(), relais_confirm=None):
    relais_confirm = relais_confirm or {}
    relais_patches = relais_patches or {}
    grp = {}; unit = {}; mn = {}
    for r in RECS:
        if r.group: grp.setdefault(r.event, r.group)
        if r.unit: unit.setdefault(r.event, r.unit)
        if r.better_is: mn.setdefault(r.event, r.better_is == 'min')
    CLUBS = list(ETIQUETTES)      # étiquette discrète « club d'origine » (colonne LICENCE des exports)
    NIV = ['IA', 'IB', 'N1', 'N2', 'N3', 'N4', 'IR1', 'IR2', 'IR3', 'IR4'] + [f'R{i}' for i in range(1, 7)] + [f'D{i}' for i in range(1, 9)]   # niveaux de performance SI-FFA, du plus haut au plus bas
    SKIP = {'Ekiden', '24 Heures'}      # « Heure Piste » est conservée (déjà présente dans la page)
    evs = collections.OrderedDict(); aths = {}; places = {}; rows = []; births = {}; textes = []
    for h in H:
        if h.is_relay or not h.sex or h.event in SKIP or h.event not in unit: continue
        if h.value <= 0: continue
        if EX.mode(h.licence) == 'supprime': EX.supprimes += 1; continue
        wv = 0.0
        if not is_wind_legal(h.event, h.indoor, h.wind):
            try: wv = round(float(h.wind.replace(',', '.')), 1)
            except ValueError: wv = 0.0
        c = h.category_override or h.category
        if c in ('BE', 'MI', 'CA', 'JU', 'ES', 'SE', 'EA', 'PO'): cat = c
        elif h.category_override: cat = c
        else:
            k = siffa_masters_bracket(h.category, h.birth_year, h.date)
            if k is None: continue
            cat = 'M%d' % k
        cat = CATEGORIES_REGROUPEES.get(cat, cat)      # M0 → SE
        di = h.date_int
        ev = h.event
        if ev not in evs: evs[ev] = len(evs)
        key = h.athlete_key
        anon = EX.mode(h.licence) == 'anonyme'
        try:
            by_ = int(h.birth_year)
            if not anon and 1900 < by_ < 2030: births.setdefault(key, collections.Counter())[by_] += 1
        except (ValueError, TypeError): pass
        nm = EX.label(h.licence) if anon else (h.first_name.title() + ' ' + h.last_name.upper()).strip()
        if key not in aths: aths[key] = [len(aths), nm]
        pl = h.city.title()
        if pl not in places: places[pl] = len(places)
        ci = CLUBS.index(h.origin_club) if h.origin_club in CLUBS else 0
        pt = int(h.points) if h.points.isdigit() and 0 < int(h.points) <= 1500 else 0
        if unit.get(h.event) == 'pts': pt = 0      # total de points d'une épreuve combinée : pas de cotation POINT      # POINT : cotation ; valeurs aberrantes (> 1500, non entières) ignorées
        nv = NIV.index(h.level) + 1 if h.level in NIV else 0
        attente = 1 if h.source == silver.BASE else 0      # lue sur athle.fr, pas encore confirmée par SI-FFA (*)
        rows.append([evs[ev], SEX_IDX[h.sex], cat, round(h.value, 2), di, aths[key][0], places[pl], wv, ci, pt, nv, attente])
        textes.append(h.perf_text)
    # M0 regroupés avec les seniors : records du classeur aussi (année de naissance de l'athlète, retrouvée par son nom ; homonymes écartés)
    nes = collections.defaultdict(set)
    for key, (_, nm) in aths.items():
        if key in births: nes[tk(nm)].add(births[key].most_common(1)[0][0])
    def naissance_de(nom):
        s = nes.get(tk(nom or ''), ())
        return next(iter(s)) if len(s) == 1 else None
    RECS, n_se, n_ve_m0 = regrouper_m0(list(RECS), naissance_de, mn)
    construire_donnees.m0 = (n_se, n_ve_m0)
    # Masters : records de tranche (M1…M7) absents du classeur, calculés depuis les données ; « Masters » (VE) = meilleur des tranches
    RECS, n_tranches, n_masters = completer_masters(RECS, rows, textes, evs, aths, places, mn)
    construire_donnees.masters = (n_tranches, n_masters)
    # noms des records (classeur : « Nom Prénom », casse variable) → « Prénom NOM » : d'abord l'écriture exacte d'un athlète connu des données
    # (mêmes mots, quel que soit l'ordre), à défaut la règle de noms_affichage.prenom_nom
    canon = {tk(nm): nm for _, nm in aths.values()}
    nom_ath = lambda s: canon.get(tk(s or '')) or prenom_nom(s)
    equipe = lambda t: noms_relais(t, detail=True, nom_complet=nom_ath) if t else t
    rec = {}
    for r in RECS:
        if r.exists and r.is_individual and r.sex in ('M', 'F') and r.event in evs:
            cat = r.category; cat = 'M' + cat[3:] if cat.startswith('VEM') else cat
            v = r.value_effective
            if v in (None, ''): continue
            rec[f"{evs[r.event]}|{SEX_IDX[r.sex]}|{cat}"] = [r.performance, EX.text(nom_ath(r.athlete)), r.date_record, r.place or '', round(float(v), 2)]
    athname = {i: nm for i, nm in aths.values()}
    byk = collections.defaultdict(list)
    for r in rows:
        if not r[7]: byk[(r[0], r[1])].append(r)
    exact = {}
    for k, v in list(rec.items()):
        e, sx, cat = k.split('|'); e = int(e); sx = int(sx)
        y = int(v[2][:4]); m = int(v[2][5:7]) if len(v[2]) >= 7 else 6      # année seule : milieu d'année
        mid = datetime.date(y, m, 15); best = None
        for r in byk[(e, sx)]:
            if abs(r[3] - v[4]) > 1e-6: continue
            if tk(athname[r[5]]) != tk(v[1]): continue
            d = r[4]; dd = datetime.date(d // 10000, d // 100 % 100, d % 100)
            gap = abs((dd - mid).days)
            if gap <= 75 and (best is None or gap < best[0]): best = (gap, d)
        v.append(best[1] if best else 0); exact[k] = best[1] if best else 0
    bl = [0] * len(aths)
    for key, (i, nm) in aths.items():
        if key in births: bl[i] = births[key].most_common(1)[0][0]
    data = {'clubs': CLUBS, 'niveaux': NIV, 'births': bl, 'events': [[n, grp.get(n, 'Autres'), unit[n], 1 if mn.get(n, True) else 0] for n in evs],
            'athletes': [a[1] for a in sorted(aths.values())], 'places': list(places), 'rows': rows, 'records': rec,
            'last': max(r[4] for r in rows) if rows else 0}
    # table « records du classeur » (page Records)
    # club d'un record individuel : celui de la performance retrouvée dans les données (même épreuve, sexe, valeur, athlète)
    evn = {i: n for n, i in evs.items()}
    clubrec = {}; pendrec = {}
    for r_ in rows:
        k_ = (evn[r_[0]], r_[1], round(r_[3], 2), tk(athname[r_[5]]))
        if r_[8]: clubrec.setdefault(k_, r_[8])
        pendrec[k_] = min(pendrec.get(k_, 1), r_[11])      # SI-FFA prioritaire : * seulement si aucune ligne SI-FFA ne porte ce résultat
    # à défaut de performance retrouvée, club le plus fréquent de l'athlète dans les données (même nom)
    clubnom = collections.defaultdict(collections.Counter)
    for r_ in rows:
        if r_[8]: clubnom[tk(athname[r_[5]])][r_[8]] += 1
    out = []
    for d in RECS:
        if not d.exists: continue
        rel = 1 if d.is_relay else 0
        v = d.verification or ''
        st = 'n' if v == 'NON RETROUVE' else ('v' if v else 'p')
        cat = d.category; cat = 'M' + cat[3:] if cat.startswith('VEM') else cat
        ath = d.athlete or ''
        ath = EX.text(equipe(ath) if rel else nom_ath(ath))      # « Prénom NOM » partout
        ex = d.exact_date or ''
        if isinstance(ex, (datetime.date, datetime.datetime)): ex = ex.strftime('%d/%m/%Y')
        v_ = d.value_effective
        row = [d.group, d.event, SEX_IDX.get(d.sex, 2), cat, d.performance, ath,
               d.date_record or '', d.place or '', st, ex, rel, d.mixed, v_, 1 if d.unit == 's' else 0, 0, 0]   # [14] club, [15] 1 = lu sur athle.fr seulement (*)
        if not rel and v_ not in (None, ''):
            row[14] = clubrec.get((d.event, row[2], round(float(v_), 2), tk(ath)), 0)
            if not row[14] and clubnom.get(tk(ath)): row[14] = clubnom[tk(ath)].most_common(1)[0][0]
            row[15] = pendrec.get((d.event, row[2], round(float(v_), 2), tk(ath)), 0)
        kr = d.relay_key if rel and d.sex in SEX_IDX else None
        pt = relais_patches.get(kr) if kr else None
        if kr and not pt and not row[9] and kr in relais_confirm: row[9] = int_to_date_fr(relais_confirm[kr])
        if kr and not pt and not v:          # relais : retrouvé dans SI-FFA (même temps, même mois) → « SI-FFA » ; sinon → « PDF seul »
            row[8] = 'v' if kr in relais_confirm else 'n'
        if pt:      # relais plus rapide que le record du classeur : le record effectif devient ce relais (pastille « Nouveau »)
            dd = int_to_date_fr(pt.date)
            row[4] = format_result(pt.value, d.unit); row[5] = EX.text(equipe(pt.detail)); row[6] = f"{dd[6:]}-{dd[3:5]}"; row[7] = pt.place or ''; row[8] = 'd'; row[9] = dd; row[12] = round(pt.value, 2); row[14] = CLUBS.index(pt.club) if pt.club in CLUBS else 0
        out.append(row)
    data['recall'] = out
    construire_donnees.textes = textes; construire_donnees.recs = [d for d in RECS if d.exists]      # pour la mémoire des records
    data['relaisrec'] = [[e.event, SEX_IDX[e.sex], e.category, format_result(e.value), EX.text(equipe(e.detail)), e.date, e.place or '', e.previous, EX.text(equipe(e.previous_holder)), CLUBS.index(e.club) if e.club in CLUBS else 0] for e in relais_events]
    return data



# ───────────────────────── hors stade : cross, route, trail ─────────────────────────
DISC = {'cross': 0, 'route': 1, 'trail': 2}

def construire_hors_stade(rows, H, EX, CLUBS=ETIQUETTES):
    """Bloc JSON « hs » : cross, courses sur route et trails (place, temps, allure, faits marquants).

    Tableaux indexés : ``athletes`` [nom, sexe], ``courses`` (nom d'affichage, éditions regroupées),
    ``lieux``, ``epreuves``.  Une ligne de ``rows`` :
    [discipline, date AAAAMMJJ, athlète, épreuve, course, lieu, place, temps (s), km, catégorie, sexe, drapeaux, club]
    Drapeaux : 1 TOP 3 · 2 TOP 10 · 32 TOP 25 · 8 PB · 4 meilleure place sur le parcours · 16 déjà au classeur de records.
    """
    oh = build_outdoor_results(rows, H, DIAG)
    idx = {k: {} for k in ('a', 'c', 'l', 'e')}
    def ix(kind, v, store=None):
        d = idx[kind]
        if v not in d: d[v] = len(d)
        return d[v]
    out = []
    for r in oh.results:
        cat = CATEGORIES_REGROUPEES.get(r.category) or ('SE' if siffa_masters_bracket(r.category, r.birth_year, r.date) == 0 else r.category)      # M0 → SE, anciens libellés (VE, MA…) compris
        mode = EX.mode(r.licence)
        if mode == 'supprime': continue
        nm = EX.label(r.licence) if mode == 'anonyme' else (r.first_name.title() + ' ' + r.last_name.upper()).strip()
        sx = {'M': 0, 'F': 1}.get(r.sex, 2)
        a = ix('a', (r.athlete_key, nm, sx))
        out.append([DISC[r.discipline], r.date_int, a, ix('e', r.event[:40]), ix('c', r.course_name), ix('l', r.city.title()),
                    r.place or 0, round(r.value, 1) if r.value else 0, round(r.distance_km, 2) if r.distance_km else 0,
                    cat, sx, r.flags, CLUBS.index(r.origin_club) if r.origin_club in CLUBS else 0])
    return {'athletes': [[k[1], k[2]] for k in idx['a']], 'courses': list(idx['c']), 'lieux': list(idx['l']),
            'epreuves': list(idx['e']), 'rows': out}

# ───────────────────────── rapport des records non vérifiés ─────────────────────────
def ecrire_rapport(rows, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f, delimiter=';'); w.writerow(['statut', 'epreuve', 'sexe', 'categorie', 'performance', 'athlete', 'date_record', 'lieu', 'periode', 'commentaire', 'note_perf', 'source_pdf'])
        w.writerows(rows)
    c = collections.Counter(x[0] for x in rows); p = collections.Counter(x[8] for x in rows if x[0] == 'NON RETROUVE')
    print(f"  rapport : {path} — " + ', '.join(f'{k} : {v}' for k, v in sorted(c.items())) + (' (non retrouvés : ' + ', '.join(f'{k} {v}' for k, v in sorted(p.items())) + ')' if p else ''))


# ───────────────────────── contrôles ─────────────────────────
def lire_meta(src):
    """lit <meta name="acl-build" content="rows=…;last=…;events=…"> dans la page précédente (URL ou fichier)"""
    try:
        t = urllib.request.urlopen(src, timeout=30).read().decode('utf-8', 'replace') if re.match(r'https?://', src) else open(src, encoding='utf-8').read()
    except Exception as e:
        DIAG.warn(f'page précédente illisible ({e}) : comparaison ignorée'); return None
    m = re.search(r'<meta name="acl-build" content="([^"]+)"', t)
    if not m: DIAG.warn('page précédente sans balise acl-build : comparaison ignorée'); return None
    return {k: (int(v) if v.isdigit() else v) for k, v in (x.split('=') for x in m.group(1).split(';'))}

def controles(data, prec, non_reconnus, H, RECS, supprimes=0):
    rows = data['rows']
    print(f"  {len(rows)} performances individuelles · {len(data['athletes'])} athlètes · {len(data['events'])} épreuves · {len(data['records'])} records individuels · dernière date {data['last']}")
    if len(rows) < 20000: DIAG.error(f'seulement {len(rows)} performances : des CSV manquent ?')
    annees = sorted({r[4] // 10000 for r in rows})
    trous = [a for a in range(annees[0], annees[-1]) if a not in annees] if annees else []
    if trous: DIAG.warn('années sans aucune performance : ' + ', '.join(map(str, trous)))
    if prec:
        if len(rows) + supprimes < 0.98 * prec['rows']: DIAG.error(f"nombre de performances en baisse : {len(rows)} contre {prec['rows']} dans la page en ligne (> 2 %)")
        if data['last'] < prec['last']: DIAG.error(f"dernière date antérieure à celle de la page en ligne ({data['last']} < {prec['last']})")
        if len(data['events']) < prec['events']: DIAG.warn(f"moins d'épreuves ({len(data['events'])} contre {prec['events']})")
        print(f"  page en ligne : {prec['rows']} perfs, dernière date {prec['last']}  →  +{len(rows) - prec['rows']} perfs")
    if non_reconnus:
        top = ', '.join(f'{n} ({c})' for n, c in non_reconnus.most_common(8))
        print(f"  i {sum(non_reconnus.values())} lignes d'épreuves absentes du classeur de records, ignorées : {top}")
    cats = collections.Counter(r[2] for r in rows)
    if cats.get('SE', 0) == 0: DIAG.error('aucune performance en catégorie SE : colonne CATEG_ATHLETE incohérente ?')
    sansnaiss = sum(1 for b in data['births'] if not b)
    if sansnaiss > 0.05 * max(1, len(data['births'])): DIAG.warn(f"{sansnaiss} athlètes sans année de naissance ({100 * sansnaiss // len(data['births'])} %)")


# ───────────────────────── génération ─────────────────────────
PAGES = {'index': 'Cette semaine', 'stade': 'Stade', 'horsstade': 'Hors stade', 'records': 'Records du club'}
REDIRECTIONS = {'semaine.html': 'index.html#semaine', 'epreuve.html': 'stade.html#epreuve', 'athlete.html': 'stade.html#athlete'}


def ecrire_pages(modele, data, dossier, inputs_hash='', noindex=True):
    """data.js (jeu de données commun, mis en cache par le navigateur) et une page HTML par rubrique."""
    os.makedirs(dossier, exist_ok=True)
    js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    version = hashlib.sha256(js.encode()).hexdigest()[:10]
    open(os.path.join(dossier, 'data.js'), 'w', encoding='utf-8').write('window.ACL_DATA=' + js + ';\n')
    meta = f'<meta name="acl-build" content="rows={len(data["rows"])};last={data["last"]};events={len(data["events"])}' + (f';inputs={inputs_hash}' if inputs_hash else '') + '">\n' + (f'<meta name="acl-version" content="{data["siteVersion"]}">\n' if data.get('siteVersion') else '')
    if noindex: meta = '<meta name="robots" content="noindex, nofollow">\n' + meta
    for page, titre in PAGES.items():
        html = modele.replace('__PAGE__', page).replace('__TITRE__', titre).replace('__V__', version)
        html = html.replace('<meta name="viewport"', meta + '<meta name="viewport"', 1)
        open(os.path.join(dossier, f'{page}.html'), 'w', encoding='utf-8').write(html)
    for ancien, cible in REDIRECTIONS.items():      # anciens liens : athlete.html?n=… → stade.html#athlete?n=…
        h, _, ancre = cible.partition('#')
        open(os.path.join(dossier, ancien), 'w', encoding='utf-8').write(
            f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow"><title>ACL</title>\n'
            f"<script>location.replace('{h}#{ancre}'+(location.search?'?'+location.search.slice(1):''))</script></head>\n"
            f'<body><a href="{h}#{ancre}">Ouvrir le tableau de bord ACL</a></body></html>\n')
    return version


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--memoire', help='CSV de la mémoire des records (GOLD_records_club_ACL.csv) à écrire')
    ap.add_argument('--silver', required=True, help='SILVER_performances.csv (SI-FFA + athle.fr, avec LICENCE et PROVENANCE)')
    ap.add_argument('--records', required=True, help='classeur acl_records_club*.xlsx')
    ap.add_argument('--exclusions', help="fichier d'exclusions par licence")
    ap.add_argument('--previous', help='page en ligne (URL) ou fichier index.html précédent, pour les contrôles')
    ap.add_argument('--template', default=os.path.join(HERE, 'template.html'))
    ap.add_argument('--site', default=os.path.join(HERE, '..', 'site'), help='dossier des pages générées')
    ap.add_argument('--gold', help='écrit la couche GOLD des records (xlsx)')
    ap.add_argument('--manuel', help='fichier CSV des performances saisies à la main (individuelles et relais)')
    ap.add_argument('--rapport', help='écrit la liste des records non retrouvés / non vérifiables (CSV)')
    ap.add_argument('--data-json', help='écrit aussi le jeu de données brut (débogage)')
    ap.add_argument('--no-noindex', action='store_true', help='ne pas ajouter la balise noindex')
    ap.add_argument('--force', action='store_true', help='écrire les pages malgré les contrôles en échec')
    ap.add_argument('--inputs-hash', default='', help="empreinte des entrées (écrite dans les pages, sert à détecter « rien de nouveau »)")
    ap.add_argument('--site-version', default='', help="version du site affichée dans les pages (tag git)")
    ap.add_argument('--built', help="date de génération AAAA-MM-JJ (défaut : aujourd'hui)")
    a = ap.parse_args(argv)
    print('1/5 lecture du silver'); tout = silver.lire(a.silver)
    rows = [r for r in tout if r[silver.SRC] != silver.HISTORIQUE]      # les « records historiques » ne comptent pas dans les statistiques
    print(f'     {len(rows)} lignes : ' + ', '.join(f'{k} {v}' for k, v in silver.resume(rows).items()))
    print('2/5 lecture du classeur de records'); RECS = read_records_workbook(a.records, DIAG)
    if DIAG.errors and not a.force: return fin(a)
    epreuves = list(dict.fromkeys(r.event for r in RECS))      # ordre du classeur (en cas de noms ne différant que par la casse, le dernier l'emporte)
    print('3/5 rattachement aux épreuves'); hist = build_club_results(rows, epreuves, DIAG)
    H, non_reconnus, relais_nr = hist.results, hist.unrecognized, hist.unrecognized_relays
    unit_ = {r.event: r.unit for r in RECS if r.unit}
    manuel = read_manual_entries(a.manuel, epreuves, unit_, H, DIAG)
    H = H + manuel.results
    EX = Exclusions(a.exclusions, H)
    print(f'     exclusions : {EX.summary()}')
    if EX.absents:   # en CI (journaux potentiellement visibles), on ne montre jamais les numéros de licence
        DIAG.warn(f"{len(EX.absents)} licence(s) du fichier d'exclusions introuvable(s) dans les données" + ('' if os.environ.get('GITHUB_ACTIONS') else ' : ' + ', '.join(EX.absents)))
    rel = analyze_relays(H, RECS, manuel.relays, EX)
    if relais_nr: print(f"  i {sum(relais_nr.values())} lignes de relais non rattachées à une épreuve du classeur : " + ', '.join(f'{n} ({c})' for n, c in relais_nr.most_common(6)))
    print(f"     relais : {len(rel.events)} record(s) battu(s) détecté(s), {len(rel.confirmed)} record(s) du classeur retrouvé(s) dans les données")
    print('4/5 construction des données'); data = construire_donnees(H, RECS, EX, rel.patches, rel.events, rel.confirmed)
    print(f"     Masters : {construire_donnees.masters[0]} record(s) de tranche ajouté(s) depuis les données, {construire_donnees.masters[1]} record(s) « Masters » (toutes tranches) relevé(s) ou créé(s)")
    import memoire_records
    corriges = memoire_records.verifier_en_direct(data, construire_donnees.recs, tk)      # `verification` du classeur recalculée avec les données du jour
    if corriges:
        print(f"     vérification des records : {corriges} statut(s) mis à jour d'après les données (SI-FFA / athle.fr)")
        data = construire_donnees(H, RECS, EX, rel.patches, rel.events, rel.confirmed)
    m = re.search(r'(\d{8})', os.path.basename(a.records))
    data['recdate'] = (f'{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}' if m else
                       datetime.date.fromtimestamp(os.path.getmtime(a.records)).isoformat())
    data['built'] = a.built or datetime.date.today().isoformat()
    data['siteVersion'] = a.site_version
    data['hs'] = construire_hors_stade(rows, H, EX)
    if data['hs']['rows']: data['last'] = max(data['last'], max(r[1] for r in data['hs']['rows']))   # dernier jour accessible, hors stade compris
    print(f"     hors stade : {len(data['hs']['rows'])} résultats cross / route / trail")
    if a.rapport: ecrire_rapport(unverified_records_report(RECS, EX, rel.report, set(rel.confirmed) | set(rel.patches), periods=ACL_PERIODES), a.rapport)
    prec = lire_meta(a.previous) if a.previous else None
    print('5/5 contrôles'); controles(data, prec, non_reconnus, H, RECS, EX.supprimes)
    if DIAG.errors and not a.force: return fin(a)
    t = open(a.template, encoding='utf-8').read()
    assert '__PAGE__' in t and '__V__' in t, 'modèle sans marqueurs __PAGE__ / __V__'
    import pdf_records
    pdfs = pdf_records.ecrire_tous(data, os.path.join(a.site, 'pdf'))
    data['pdfs'] = [[f"PDF {pdf_records.SEXES[s][0].lower()}", f"pdf/{pdf_records.FICHIERS[s]}"] for s in pdf_records.SEXES if pdf_records.FICHIERS[s] in pdfs]
    ecrire_pages(t, data, a.site, a.inputs_hash, noindex=not a.no_noindex)
    print(f"✓ pages écrites dans {a.site} : " + ', '.join(f'{p}.html' for p in PAGES) + ' + data.js')
    # ancienne version du jeu de données, pour comparaison éventuelle
    if a.data_json: open(a.data_json, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    if a.memoire:
        n = memoire_records.mettre_a_jour(a.records, data, construire_donnees.recs, construire_donnees.textes, tk, a.memoire)
        print(f"✓ mémoire des records : {n} lignes → {a.memoire}")
    # SILVER : on y ajoute les records historiques (sans performance retrouvée) ; GOLD : records
    histo = silver.lignes_historiques(data['recall'], ETIQUETTES)
    silver.ecrire(rows + histo, a.silver)
    print(f"     silver : {len(rows)} performances + {len(histo)} records historiques")
    if a.gold: gold.ecrire(gold.construire(data), a.gold); print(f'     gold : {a.gold}')
    return fin(a)

def fin(a):
    if DIAG.errors and a.force: print(f'\n! {len(DIAG.errors)} contrôle(s) en échec ignoré(s) (--force).')
    elif DIAG.errors: print(f'\n✗ {len(DIAG.errors)} contrôle(s) en échec, page NON écrite. Relancer avec --force pour passer outre.'); return 1
    if DIAG.warnings: print(f'\n{len(DIAG.warnings)} avertissement(s) ci-dessus.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
