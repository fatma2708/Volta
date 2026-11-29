"""Captures de chaque onglet du dashboard, plus une vue avec d'autres réglages.

Prérequis : pip install playwright, puis playwright install chromium.
Lancer l'application dans un autre terminal (streamlit run app/streamlit_app.py), puis :
    python docs/captures/prendre_captures.py
Les images sont écrites dans docs/captures/.
"""
import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent
URL = os.environ.get("VOLTA_URL", "http://localhost:8501")
TABS = [("Historique", "1_historique"), ("Est-ce anormal ?", "2_est_ce_anormal"), ("Comparaison DAX", "3_comparaison_dax"),
        ("Risque extrême", "4_risque_extreme"), ("Prévisions", "5_previsions"), ("Méthodologie et données", "6_methodologie")]


async def settle(pg, ms=3500):
    await pg.wait_for_load_state("networkidle")
    await pg.wait_for_timeout(ms)


async def shoot(pg, path):
    """Agrandit la fenêtre à la hauteur réelle du contenu (Streamlit défile dans un conteneur interne), puis capture."""
    h = await pg.evaluate("document.querySelector('[data-testid=stMainBlockContainer]').scrollHeight")
    await pg.set_viewport_size({"width": 1440, "height": int(h) + 40})
    await pg.wait_for_timeout(2500)
    await pg.screenshot(path=path)
    await pg.set_viewport_size({"width": 1440, "height": 900})


async def main():
    async with async_playwright() as p:
        chrome = os.environ.get("CHROME_PATH")        # facultatif : utiliser un Chrome déjà installé
        b = await p.chromium.launch(executable_path=chrome) if chrome else await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        await pg.goto(URL)
        await pg.wait_for_selector(".v-kpi", timeout=60000)
        await settle(pg, 5000)
        for label, name in TABS:
            await pg.get_by_role("tab", name=label).click()
            await settle(pg)
            await shoot(pg, f"{OUT}/{name}.png")
            print("ok", name)
        # Autres réglages : DAX prix, 1 an, fenêtre 63 j, onglet Historique
        await pg.get_by_role("tab", name="Historique").click()
        await settle(pg)
        sidebar = pg.locator('[data-testid="stSidebar"]')
        for text in ("DAX prix", "1 an", "63 j"):
            await sidebar.get_by_text(text, exact=True).click()
            await settle(pg, 2500)
        await pg.screenshot(path=f"{OUT}/7_reglages_1an_63j.png")   # vue d'ensemble, hauteur d'écran
        print("ok reglages")
        await b.close()

asyncio.run(main())
