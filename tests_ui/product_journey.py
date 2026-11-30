"""Click through every module of the product in a real browser and check its numbers against the study.

    pip install playwright && playwright install chromium
    python tests_ui/product_journey.py          # needs data/bpi2014
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.common import page, payload  # noqa: E402

HTML = Path(tempfile.mkdtemp()) / "product.html"
EXPECTED = {95: (0.0527, 24), 90: (0.0871, 57), 80: (0.2475, 461)}   # from scripts/run_real.py, rules, resolving team


async def wait(pg, ms):
    await pg.wait_for_timeout(ms)


async def main() -> int:
    HTML.write_text(page(payload()))
    out, errs = {}, []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(HTML.as_uri())
        await wait(pg, 800)

        await pg.click(".nav[data-v=automation]")
        for v in EXPECTED:
            js = f"(() => {{ const r = document.querySelector('#tg'); r.value = {v}; r.dispatchEvent(new Event('change')) }})()"
            await pg.evaluate(js)
            await wait(pg, 300)
            out[v] = await pg.evaluate("[OP.cov, OP.wrong]")

        await pg.fill("#q", "IM0047057")
        await wait(pg, 400)
        out["search"] = await pg.locator("tr.row").count()
        await pg.fill("#q", "")
        await pg.click("text=Needs dispatcher")
        await wait(pg, 300)
        out["auto_in_dispatch"] = await pg.locator("tr.row .pill.auto").count()

        await pg.click("tr.row >> nth=2")
        await wait(pg, 1500)
        await pg.click("#act .btn >> nth=1")
        await wait(pg, 800)
        out["log"] = await pg.locator(".tl .e").count()
        out["decisions"] = await pg.evaluate("Object.keys(S.decisions).length")
        await pg.keyboard.press("Escape")

        await pg.click(".nav[data-v=integrations]")
        await pg.click("text=Approve the three strongest")
        await wait(pg, 500)
        out["servicenow"] = len(json.loads(await pg.locator("pre.code").text_content()))
        await pg.click(".tabs b >> text=Zendesk")
        await wait(pg, 300)
        out["zendesk"] = len(json.loads(await pg.locator("pre.code").text_content()))

        await pg.click(".nav[data-v=map]")
        await wait(pg, 1400)
        await pg.locator(".lk").nth(3).dispatch_event("click")
        await wait(pg, 600)
        out["flow"] = await pg.locator("#flowlist h3").text_content()

        await pg.click(".nav[data-v=replay]")
        await pg.click("#rspeed b >> nth=2")
        await pg.click("#rgo")
        await wait(pg, 6000)
        out["replay"] = await pg.locator("#rfeed .it").count()
        await b.close()

    checks = {f"automation at {k}% matches the study": round(out[k][0], 4) == v[0] and out[k][1] == v[1] for k, v in EXPECTED.items()}
    checks |= {"search finds the ticket": out["search"] == 1,
               "needs-dispatcher filter shows no auto-routed tickets": out["auto_in_dispatch"] == 0,
               "routing a ticket reveals its real activity log": out["log"] > 0 and out["decisions"] == 1,
               "three approved rules exported to ServiceNow and Zendesk": out["servicenow"] == 3 and out["zendesk"] == 3,
               "clicking a flow lists its tickets": "→" in (out["flow"] or ""),
               "replay streams real tickets": out["replay"] > 20,
               "no page errors": not errs}
    for k, ok in checks.items():
        print(("PASS  " if ok else "FAIL  ") + k)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
