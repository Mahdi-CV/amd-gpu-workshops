#!/usr/bin/env python3
"""Run the notebook the way an attendee does: Dashboard for the UI steps, code for the rest.

Runs outside the workshop container (needs host networking to reach :8080 and
:9000) in an image with Playwright, for example:

    docker run --rm --network host -v $PWD:/out -w /out \
      mcr.microsoft.com/playwright/python:v1.49.1-noble \
      sh -c "pip install -q playwright==1.49.1 nbclient ipykernel nbformat requests pyyaml && \
             python verify-dashboard-flow.py"

Expects route-one-agent-across-two-models-v3.ipynb, workshop_lab.py and
router-config.yaml (the starter config) next to this script. Screenshots go to
./shots. The Router is reset to the starter recipe before and after the run.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import nbformat
import requests
import yaml
from nbclient import NotebookClient
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
MANAGEMENT_API = os.getenv("ROUTER_MANAGEMENT_API", "http://127.0.0.1:8080")
DASHBOARD = os.getenv("DASHBOARD_URL", "http://127.0.0.1:9000")
SHOTS = HERE / "shots"
SHOTS.mkdir(exist_ok=True)
os.environ.setdefault("VLLM_SR_WORKSHOP_DIR", str(HERE / "generated-config"))
os.environ.setdefault("WORKSHOP_RECORD_IN_INSIGHTS", "0")

CHALLENGE_SOLUTION = '''
recipe.edit_signal("private-marker",
    'keywords: ["[PRIVATE]", "CONFIDENTIAL", "INTERNAL ONLY", "[HR]"]')
recipe.add_signal("keywords", """
name: security-review-marker
operator: OR
keywords: ["[SECURITY-REVIEW]"]
case_sensitive: false
""")
recipe.add_decision("""
name: security-review
priority: 360
rules:
  conditions:
    - {type: keyword, name: security-review-marker}
modelRefs:
  - model: reasoning-model
""")
'''


def reset_router() -> None:
    starter = yaml.safe_load((HERE / "router-config.yaml").read_text())
    etag = requests.get(f"{MANAGEMENT_API}/api/v1/config", timeout=30).headers.get("ETag")
    response = requests.put(
        f"{MANAGEMENT_API}/api/v1/config",
        headers={"If-Match": etag} if etag else {},
        json={"yaml": yaml.safe_dump(starter, sort_keys=False)},
        timeout=120,
    )
    response.raise_for_status()


def active_decisions() -> dict:
    config = requests.get(f"{MANAGEMENT_API}/api/v1/config", timeout=30).json()
    return {d["name"]: d for d in config["recipes"][0]["decisions"]}


async def login(browser):
    page = await browser.new_page(viewport={"width": 1600, "height": 1000})
    await page.goto(DASHBOARD + "/login")
    await page.fill("input[type=email]", "admin@workshop.local")
    await page.fill("input[type=password]", "workshop2026")
    await page.click("button:has-text('Continue')")
    await page.wait_for_url(DASHBOARD + "/")
    return page


async def topology_run(page, prompt: str, shot: str) -> str:
    await page.goto(DASHBOARD + "/routing/topology")
    await page.wait_for_timeout(3000)
    box = page.locator("input[placeholder*='Test a prompt']")
    await box.fill(prompt)
    await page.locator("button", has_text="Run").last.click()
    await page.wait_for_timeout(4000)
    await page.screenshot(path=str(SHOTS / shot))
    return await page.inner_text("main")


async def dashboard_act1(page) -> None:
    await page.goto(DASHBOARD + "/routing/signals")
    await page.wait_for_timeout(2500)
    await page.click("button:has-text('New signal')")
    await page.wait_for_timeout(800)
    await page.click("text=Keywords >> nth=-1")
    await page.wait_for_timeout(1500)
    dialog = page.locator("[role=dialog]")
    await dialog.locator("input[placeholder=my_signal]").fill("private-marker")
    await dialog.locator("[aria-label=Operator]").click()
    await page.locator("[role=option]", has_text="OR").first.click()
    keywords = dialog.locator("input[aria-label=Keywords]")
    for keyword in ["[PRIVATE]", "CONFIDENTIAL", "INTERNAL ONLY"]:
        await keywords.fill(keyword)
        await keywords.press("Enter")
    await page.screenshot(path=str(SHOTS / "act1-signal-form.png"))
    await dialog.locator("button", has_text="Create signal").click()
    await page.wait_for_timeout(3000)

    await page.goto(DASHBOARD + "/routing/decisions")
    await page.wait_for_timeout(2500)
    await page.click("button:has-text('New decision')")
    dialog = page.locator("[role=dialog]")
    await dialog.locator("input[placeholder=my_route]").fill("private-data")
    await dialog.locator("input[placeholder='0']").fill("200")
    await dialog.locator("[role=tab]", has_text="Rules").click()
    await dialog.locator("button", has_text="Add condition").click()
    await dialog.locator("[aria-label='Signal type']").click()
    await page.locator("[role=option]", has_text="Keywords").first.click()
    name = dialog.locator("input[aria-label='Signal name']")
    await name.fill("private")
    await page.locator("[role=option]", has_text="private-marker").first.click()
    await dialog.locator("[role=tab]", has_text="Models").click()
    await dialog.locator("button", has_text="Add candidate model").click()
    await dialog.locator("[aria-label=Model]").first.click()
    await page.locator("[role=option]", has_text="routine-model").first.click()
    await page.screenshot(path=str(SHOTS / "act1-decision-form.png"))
    await dialog.locator("button", has_text="Create decision").click()
    await page.wait_for_timeout(4000)

    decision = active_decisions().get("private-data") or {}
    assert decision.get("priority") == 200, decision
    assert [r["model"] for r in decision.get("modelRefs") or []] == ["routine-model"], decision

    text = await topology_run(page, "CONFIDENTIAL: summarize the Q3 launch retro notes", "act1-topology-private.png")
    assert "private-data" in text and "routine-model" in text
    await topology_run(page, "Summarize the public vLLM release notes in three bullets.", "act1-topology-public.png")
    print("PASS Dashboard act 1: signal and decision created, Topology runs")


async def dashboard_act3(page) -> None:
    await page.goto(DASHBOARD + "/routing/decisions")
    await page.wait_for_timeout(2500)
    await page.locator("text=private-data").first.click()
    dialog = page.locator("[role=dialog]")
    await page.wait_for_timeout(1500)
    priority = dialog.locator("input[placeholder='0']")
    await priority.fill("400")
    await page.screenshot(path=str(SHOTS / "act3-priority-form.png"))
    await dialog.locator("button", has_text="Save and apply").click()
    await page.wait_for_timeout(4000)
    assert active_decisions()["private-data"]["priority"] == 400
    await topology_run(
        page,
        "[PRIVATE] Compare three containment strategies for our leaked staging credentials and recommend a rollout.",
        "act3-topology-after-fix.png",
    )
    print("PASS Dashboard act 3: priority 400 saved and applied")


def output_text(cell) -> str:
    parts = []
    for output in cell.get("outputs", []):
        if output.get("output_type") == "error":
            raise RuntimeError(f"{output.get('ename')}: {output.get('evalue')}")
        if output.get("output_type") == "stream":
            parts.append(output.get("text", ""))
    return "".join(parts)


async def main() -> None:
    reset_router()
    notebook = nbformat.read(HERE / "route-one-agent-across-two-models-v3.ipynb", as_version=4)
    client = NotebookClient(notebook, timeout=900, kernel_name="python3",
                            resources={"metadata": {"path": str(HERE)}})
    checks = {
        "recipe = Recipe.from_router()\nrecipe.show()": ["MODEL     routine-model", "MODEL     routine-model", "MODEL     reasoning-model"],
        "# Same fix in code.": ["DECISION  private-data", "MODEL     routine-model"],
        "acceptance = {": ["4/6 passed"],
        "name: incident-marker": ["6/6 passed"],
        "challenge = {": ["4/6 passed"],
        "# Your edits.": ["6/6 passed"],
    }
    failures = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await login(browser)
        try:
            with client.setup_kernel():
                for index, cell in enumerate(notebook.cells):
                    if cell.cell_type != "code":
                        continue
                    if cell.source.startswith("apply_recipe('''"):
                        await dashboard_act1(page)
                        continue  # the attendee used the Dashboard instead
                    if cell.source.startswith("# Same fix in code."):
                        await dashboard_act3(page)
                    if cell.source.startswith("# Your edits."):
                        cell.source = cell.source.replace(
                            "\n\n\n\napply_recipe(recipe)", "\n" + CHALLENGE_SOLUTION + "\napply_recipe(recipe)")
                    client.execute_cell(cell, index)
                    text = output_text(cell)
                    for marker, needles in checks.items():
                        if cell.source.startswith(marker) or marker in cell.source:
                            position = 0
                            for needle in needles:
                                found = text.find(needle, position)
                                if found < 0:
                                    failures.append(f"cell {index} ({marker!r}) missing {needle!r}")
                                    print(text)
                                    break
                                position = found + len(needle)
                            else:
                                print(f"PASS cell {index}: {marker.splitlines()[0]}")
            await topology_run(page, "Draft a reply to Jane Doe (jane.doe@example.com, 415-555-0134) explaining why her refund was delayed, and compare two goodwill offers.", "act4-topology-pii.png")
        finally:
            await browser.close()
            nbformat.write(notebook, SHOTS / "dashboard-flow.executed.ipynb")
            reset_router()
            print("PASS router reset to starter recipe")
    if failures:
        raise SystemExit("FAIL\n  " + "\n  ".join(failures))
    print("PASS mixed Dashboard + notebook flow")


if __name__ == "__main__":
    asyncio.run(main())
