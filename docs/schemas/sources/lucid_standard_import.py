"""Génère le JSON Standard Import Lucid des schémas VOLTA (4 pages)."""
import json

BLUE, ORANGE, GREY, INK = "#257DE0", "#F47230", "#8A8F98", "#1A1A1A"
STY = {
    "data":  {"fill": {"type": "color", "color": "#EAF2FC"}, "stroke": {"color": BLUE, "width": 2, "style": "solid"}, "textColor": INK},
    "step":  {"fill": {"type": "color", "color": "#FFFFFF"}, "stroke": {"color": GREY, "width": 2, "style": "solid"}, "textColor": INK},
    "calc":  {"fill": {"type": "color", "color": "#FFF1E8"}, "stroke": {"color": ORANGE, "width": 2, "style": "solid"}, "textColor": INK},
    "entry": {"fill": {"type": "color", "color": "#1F2937"}, "stroke": {"color": "#1F2937", "width": 2, "style": "solid"}, "textColor": "#FFFFFF"},
    "user":  {"fill": {"type": "color", "color": ORANGE}, "stroke": {"color": ORANGE, "width": 2, "style": "solid"}, "textColor": "#FFFFFF"},
    "train": {"fill": {"type": "color", "color": "#BCD6F5"}, "stroke": {"color": BLUE, "width": 1, "style": "solid"}, "textColor": INK},
    "pred":  {"fill": {"type": "color", "color": ORANGE}, "stroke": {"color": ORANGE, "width": 1, "style": "solid"}, "textColor": "#FFFFFF"},
    "purge": {"fill": {"type": "color", "color": "#D9DCE1"}, "stroke": {"color": GREY, "width": 1, "style": "solid"}, "textColor": INK},
    "dev":   {"fill": {"type": "color", "color": "#EAF2FC"}, "stroke": {"color": BLUE, "width": 2, "style": "solid"}, "textColor": INK},
    "test":  {"fill": {"type": "color", "color": "#FFF1E8"}, "stroke": {"color": ORANGE, "width": 2, "style": "solid"}, "textColor": INK},
}


def label(title, body="", size=10, body_size=8, align="center"):
    t = f'<p style="font-size:{body_size}pt;text-align:{align}"><span style="font-size:{size}pt"><b>{title}</b></span>'
    return t + (f"<br>{body}</p>" if body else "</p>")


def box(i, kind, x, y, w, h, text, shape="rectangle", **extra):
    return {"id": i, "type": shape, "boundingBox": {"x": x, "y": y, "w": w, "h": h}, "text": text, "style": STY[kind], **extra}


def txt(i, x, y, w, h, html):
    return {"id": i, "type": "text", "boundingBox": {"x": x, "y": y, "w": w, "h": h}, "text": html}


def cont(i, x, y, w, h, title, color=GREY):
    return {"id": i, "type": "roundedRectangleContainer", "boundingBox": {"x": x, "y": y, "w": w, "h": h},
            "containerTitle": {"text": title},
            "style": {"fill": {"type": "color", "color": "#FAFAFA"}, "stroke": {"color": color, "width": 1, "style": "dashed"}}}


def line(i, a, b, pa, pb, label_=None, dashed=False, pos=0.5, side="top", both=False, color="#5B6270"):
    ln = {"id": i, "lineType": "straight",
          "endpoint1": {"type": "shapeEndpoint", "style": "arrow" if both else "none", "shapeId": a, "position": {"x": pa[0], "y": pa[1]}},
          "endpoint2": {"type": "shapeEndpoint", "style": "arrow", "shapeId": b, "position": {"x": pb[0], "y": pb[1]}},
          "stroke": {"color": color, "width": 2, "style": "dashed" if dashed else "solid"}}
    if label_:
        ln["text"] = [{"text": f'<span style="font-size:8pt">{label_}</span>', "position": pos, "side": side}]
    return ln


R, L, T, B = (1, 0.5), (0, 0.5), (0.5, 0), (0.5, 1)

# Page 1 : pipeline (serpentin)
W, H, GX = 300, 120, 70


def col(c: int) -> int:
    """Abscisse de la colonne c (0 à 4)."""
    return 140 + c * (W + GX)


p1 = []
y1, y1b = 240, 440                           # phase 1 : ligne principale, ligne secondaire
p1 += [cont("c1", 80, 170, col(4) + W + 60 - 80, 430, "Phase 1, data-research/ : trouver, récupérer, auditer", BLUE)]
p1 += [box("yahoo", "data", col(0), y1, W, H, label("API chart Yahoo", "ENR.DE, ^GDAXI, ^GDAXIP<br>sans clé, usage personnel"), "database"),
       box("dl", "step", col(1), y1, W, H, label("data_download.py", "relances, journalisation<br>(ou navigateur + gist)")),
       box("raw", "data", col(2), y1, W, H, label("raw/", "JSON exact + SHA-256<br>jamais écrasé"), "storedData"),
       box("audit", "step", col(3), y1, W, H, label("data_audit.py", "schéma, calendrier, OHLC<br>dividendes, anomalies")),
       box("val", "data", col(4), y1, W, H, label("validated/", "1 570 séances<br>CSV + Parquet, journal"), "storedData"),
       box("insp", "data", col(3), y1b, W, H, label("inspected/", "rapport qualité<br>147 signalements documentés"), "document")]
y2, y2b = 740, 940
p1 += [cont("c2", 80, 670, col(4) + W + 60 - 80, 430, "Phase 2, analytics/ : préparer et modéliser", GREY)]
p1 += [box("feat", "step", col(4), y2, W, H, label("build_features.py", "60 variables point-in-time<br>contrats pandera")),
       box("eval", "step", col(3), y2, W, H, label("run_forecast_eval.py", "walk-forward purgé<br>7 modèles, backtests VaR")),
       box("exp", "step", col(2), y2, W, H, label("export_dashboard_data.py", "précalcule tout<br>ce qu'affiche l'app", size=9)),
       box("diag", "step", col(4), y2b, W, H, label("run_diagnostics.py", "stationnarité, ARCH<br>queues de distribution")),
       box("rep", "data", col(3), y2b, W, H, label("reports/", "métriques, tests, figures<br>journal d'expériences"), "document")]
y3 = 1240
p1 += [cont("c3", 80, 1170, col(4) + W + 60 - 80, 240, "Phase 3, app/ : présenter", ORANGE)]
p1 += [box("adata", "data", col(2), y3, W, H, label("app/data/", "daily.parquet<br>snapshot.json"), "database"),
       box("app", "entry", col(1), y3, W, H, label("streamlit_app.py", "6 indicateurs, 6 onglets")),
       box("pm", "user", col(0), y3, W, H, label("Gérant de portefeuille", "verdict en moins d'une minute"), "terminator")]
l1 = [line("a1", "yahoo", "dl", R, L), line("a2", "dl", "raw", R, L), line("a3", "raw", "audit", R, L),
      line("a4", "audit", "val", R, L), line("a5", "audit", "insp", B, T),
      line("a6", "val", "feat", B, T, "Parquet validé + SHA-256", side="top", pos=0.75),
      line("a7", "feat", "eval", L, R), line("a8", "eval", "exp", L, R), line("a9", "feat", "diag", B, T), line("a10", "eval", "rep", B, T),
      line("a11", "exp", "adata", B, T, "fichiers précalculés", pos=0.5),
      line("a12", "adata", "app", L, R), line("a13", "app", "pm", L, R)]
leg_y = 1480
p1 += [txt("t1", 80, 20, 1700, 70, '<p style="font-size:16pt;text-align:left"><b>VOLTA : des données brutes au gérant</b></p>'),
       box("lg1", "data", 80, leg_y, 220, 60, label("Données", size=9)),
       box("lg2", "step", 340, leg_y, 220, 60, label("Script", size=9)),
       box("lg3", "entry", 600, leg_y, 220, 60, label("Application", size=9)),
       box("lg4", "user", 860, leg_y, 220, 60, label("Utilisateur", size=9), "terminator"),
       txt("t1b", 1090, leg_y - 10, 900, 90, '<p style="font-size:9pt;text-align:left">Chaque phase ne lit que la sortie <b>validée</b> de la précédente. L\'application ne calcule aucun modèle : elle lit des fichiers précalculés.</p>')]

# Page 2 : modules de l'app
p2 = [txt("t2", 80, 20, 1500, 70, '<p style="font-size:16pt;text-align:left"><b>Application Streamlit : organisation du code</b></p>')]
p2 += [box("daily", "data", 640, 120, 280, 110, label("daily.parquet", "1 570 séances × 70 colonnes"), "database"),
       box("snap", "data", 1000, 120, 280, 110, label("snapshot.json", "prévisions, backtests, modèles"), "database"),
       box("st", "entry", 760, 320, 400, 120, label("streamlit_app.py", "page, barre latérale, en-tête<br>6 indicateurs, onglets")),
       box("met", "calc", 100, 560, 320, 140, label("metrics.py", "volatilité, bêta, percentile<br>cône, chocs, verdict<br><b>build_context() : Context</b>"))]
p2 += [cont("csec", 520, 560, 1080, 400, "sections/ : un module par onglet, chacun avec render(ctx)", GREY)]
names = [("history.py", "Historique"), ("unusual.py", "Est-ce anormal ?"), ("benchmark.py", "Comparaison DAX"),
         ("tail_risk.py", "Risque extrême"), ("forecast.py", "Prévisions"), ("methodology.py", "Méthodologie")]
for k, (f, t) in enumerate(names):
    x = 600 + (k % 3) * 320
    y = 640 + (k // 3) * 160
    p2.append(box(f"s{k}", "step", x, y, 280, 100, label(f, t, size=9, body_size=8)))
p2 += [box("charts", "step", 640, 1050, 300, 110, label("charts.py", "figures Plotly, en cache")),
       box("comp", "step", 1180, 1050, 300, 110, label("components.py", "CSS, cartes, bandeau, tableaux")),
       box("set", "calc", 100, 1050, 320, 110, label("settings.py", "réglages, seuils, couleurs, libellés")),
       box("fmt", "calc", 910, 1260, 300, 110, label("formatting.py", "78,6 %, 1 570, 25 nov. 2026"))]
l2 = [line("b1", "daily", "st", B, (0.2, 0)), line("b2", "snap", "st", B, (0.8, 0)),
      line("b3", "st", "met", (0, 0.6), (0.75, 0), "réglages, puis Context", both=True, pos=0.3, side="top"),
      line("b4", "st", "csec", (0.75, 1), (0.6, 0)),
      line("b5", "csec", "charts", (0.185, 1), T), line("b6", "csec", "comp", (0.685, 1), T),
      line("b7", "met", "set", B, T), line("b8", "charts", "set", L, R, dashed=True),
      line("b9", "charts", "fmt", B, (0.2, 0)), line("b10", "comp", "fmt", B, (0.8, 0))]
p2 += [box("lc", "calc", 100, 1300, 260, 60, label("Calcul pur, testable", size=9)),
       box("ld", "step", 100, 1400, 260, 60, label("Affichage", size=9)),
       txt("t2b", 1300, 300, 420, 160, '<p style="font-size:9pt;text-align:left">Quand le gérant change un réglage, Streamlit relance le script. Le contexte de ces réglages est calculé une seule fois (<b>context_for</b>), puis seul l’onglet ouvert est dessiné avec <b>render(ctx)</b>.</p>')]

# Page 3 : protocole walk-forward
YEAR = 300
x0 = 200
def X(y, m=1, d=1):
    return x0 + ((y + (m - 1) / 12 + (d - 1) / 365) - (2020 + 8 / 12 + 28 / 365)) * YEAR
dev_end, purge_end, test_end = X(2024, 11, 26), X(2025, 1, 1), X(2026, 11, 25)
p3 = [txt("t3", 80, 20, 1700, 70, '<p style="font-size:16pt;text-align:left"><b>Protocole d\'évaluation : walk-forward en fenêtre croissante, avec purge</b></p>')]
p3 += [box("dev", "dev", x0, 160, dev_end - x0, 90, label("Développement, du 29/09/2020 au 26/11/2024", "choix des hyperparamètres et du calibrage, 1 065 séances")),
       box("pg", "purge", dev_end, 160, purge_end - dev_end, 90, ""),
       box("tst", "test", purge_end, 160, test_end - purge_end, 90, label("Test, du 02/01/2025 au 25/11/2026", "utilisé une seule fois, 484 séances"))]
for yr in range(2021, 2027):
    p3.append(txt(f"y{yr}", X(yr) - 40, 260, 80, 36, f'<p style="font-size:8pt;text-align:center">{yr}</p>'))
p3.append(txt("pgl", dev_end - 230, 300, 300, 60, '<p style="font-size:8pt;text-align:right">Purge : 21 séances écartées,<br>leur cible chevauche 2025</p>'))
folds = [X(2022, 4), X(2022, 11), X(2023, 6), X(2024, 1), X(2025, 1, 2), X(2025, 9), X(2026, 5)]
step = 0.0833 * YEAR
for k, xo in enumerate(folds):
    y = 430 + k * 70
    p3.append(box(f"tr{k}", "train", x0, y, xo - x0, 44, '<p style="font-size:8pt;text-align:right">entraînement (cibles déjà connues)&nbsp;&nbsp;</p>' if k == 0 else ""))
    p3.append(box(f"pr{k}", "pred", xo, y, step, 44, ""))
p3.append(txt("dots", x0, 430 + len(folds) * 70 + 4, 800, 40, '<p style="font-size:9pt;text-align:left">… et ainsi de suite jusqu\'à la dernière séance</p>'))
ly = 430 + len(folds) * 70 + 60
p3 += [box("lt", "train", x0, ly, 60, 34, ""), txt("ltt", x0 + 70, ly - 4, 600, 44, '<p style="font-size:9pt;text-align:left">Fenêtre d\'entraînement : grandit à chaque réestimation</p>'),
       box("lp", "pred", x0 + 720, ly, 60, 34, ""), txt("lpt", x0 + 790, ly - 4, 600, 44, '<p style="font-size:9pt;text-align:left">21 séances prédites avec des paramètres figés</p>'),
       txt("t3b", x0, ly + 70, 1700, 80, '<p style="font-size:9pt;text-align:left">Une ligne n\'entre dans l\'entraînement que si sa cible (volatilité des h séances suivantes) est déjà observée à la date de prévision. Les mêmes règles servent sur le développement et sur le test ; seuls les choix faits sur le développement sont appliqués au test.</p>')]

doc = {"version": 1, "pages": [
    {"id": "p1", "title": "1. Pipeline", "shapes": p1, "lines": l1},
    {"id": "p2", "title": "2. Modules de l'app", "shapes": p2, "lines": l2},
    {"id": "p3", "title": "3. Walk-forward", "shapes": p3, "lines": []},
]}
json.dump(doc, open("volta_lucid.json", "w"), ensure_ascii=False)
print(len(json.dumps(doc)))
