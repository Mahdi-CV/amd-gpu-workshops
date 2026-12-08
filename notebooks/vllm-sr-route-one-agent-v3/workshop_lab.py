"""Helpers for the "From Rules to Reasoning" vLLM Semantic Router workshop.

The notebook imports everything from here so that each participant cell shows
only a routing recipe or a prompt. Every helper calls the real Router
management API; nothing here simulates routing.

    check_environment()          verify the task models, Router, Dashboard and D3 Lite
    start_fresh()                reset the Router to the starting recipe
    apply_recipe(recipe)         validate and hot-reload a recipe (YAML text or dict)
    preview_route(prompt)        show the signals, decision and model for one prompt
    route_table(prompts)         one line per prompt
    show_pii_spans(prompt)       ask Vela which text spans are personal data
    run_scorecard(cases)         check prompts against their expected models
    show_active_recipe()         print the recipe the Router is running
    export_router(cases)         write a runnable Router starter folder
"""

from __future__ import annotations

import copy
import os
import textwrap
import time
from pathlib import Path

import requests
import yaml

WORKSHOP_NAME = "From Rules to Reasoning"
NOTEBOOK_NAME = "route-one-agent-across-two-models-v3.ipynb"

ROUTER_API = os.getenv("ROUTER_API", "http://127.0.0.1:8898")
MANAGEMENT_API = os.getenv("ROUTER_MANAGEMENT_API", "http://127.0.0.1:8080")
DASHBOARD_URL = os.getenv("DASHBOARD_BROWSER_URL", "http://localhost:9000")
# Hosted labs may serve the Dashboard under a path prefix that answers nothing at /.
DASHBOARD_HEALTH_URL = os.getenv("DASHBOARD_HEALTH_URL", "http://127.0.0.1:9000")
ROUTINE_ENDPOINT = os.getenv("ROUTINE_ENDPOINT", "http://127.0.0.1:8002")
REASONING_ENDPOINT = os.getenv("REASONING_ENDPOINT", "http://127.0.0.1:8001")
ROUTED_MODEL = "vllm-sr/auto"
OUTPUT_DIR = Path(os.getenv("VLLM_SR_WORKSHOP_DIR", "/workspace/generated-config"))

# Short completions are sent through the Router so every preview also appears
# in Dashboard -> Insights. Set to 0 to skip them.
RECORD_IN_INSIGHTS = os.getenv("WORKSHOP_RECORD_IN_INSIGHTS", "1") == "1"

# Section 1 starts here: no signals, and every request goes to reasoning-model.
STARTER_RECIPE = {
    "signals": {},
    "decisions": [
        {
            "name": "default-route",
            "description": "Today every request uses the reasoning model.",
            "priority": 100,
            "rules": {"operator": "AND", "conditions": []},
            "modelRefs": [{"model": "reasoning-model"}],
            "algorithm": {"type": "static"},
        }
    ],
}

__all__ = [
    "ROUTED_MODEL",
    "Recipe",
    "apply_recipe",
    "check_environment",
    "export_router",
    "preview_route",
    "route_table",
    "run_scorecard",
    "show_active_recipe",
    "show_pii_spans",
    "start_fresh",
    "workshop_info",
]


def workshop_info() -> dict[str, str]:
    return {"name": WORKSHOP_NAME, "notebook": NOTEBOOK_NAME}


# --------------------------------------------------------------------------
# Router management API
# --------------------------------------------------------------------------

def _get_config() -> tuple[dict, str | None]:
    response = requests.get(f"{MANAGEMENT_API}/api/v1/config", timeout=30)
    response.raise_for_status()
    return response.json(), response.headers.get("ETag")


def _default_recipe(config: dict) -> dict | None:
    recipes = config.get("recipes", [])
    return next(
        (item for item in recipes if item.get("name") == "default"),
        recipes[0] if len(recipes) == 1 else None,
    )


def _catalog(config: dict) -> dict:
    return config.get("global", {}).get("model_catalog", {}) or {}


def _decision_deployment(config: dict) -> str:
    return (
        _catalog(config).get("system", {}).get("decision_model", {}).get("deployment")
        or "d3-lite"
    )


def _deployment_ready(deployment: str) -> bool:
    try:
        response = requests.get(
            f"{MANAGEMENT_API}/api/v1/diagnostics/models/systemone", timeout=10
        )
        response.raise_for_status()
    except requests.RequestException:
        return False
    return any(
        item.get("id") == deployment and item.get("ready")
        for item in response.json().get("deployments", [])
    )


def _vela_deployment(config: dict | None = None) -> str | None:
    config = config or _get_config()[0]
    for name, deployment in (_catalog(config).get("deployments") or {}).items():
        if "vela3" in f"{name} {deployment.get('artifact', '')}".lower():
            return name
    return None


def _yaml(text) -> dict:
    return yaml.safe_load(textwrap.dedent(text)) if isinstance(text, str) else copy.deepcopy(text)


class Recipe:
    """A routing recipe: signals (what the Router observes) and decisions (what it does).

    Each change is written as a small YAML snippet:

        recipe.add_signal("keywords", "...")      add a signal of one type
        recipe.edit_signal("name", "...")         replace fields on a signal
        recipe.add_decision("...")                add a decision
        recipe.edit_decision("name", "...")       replace fields on a decision
        recipe.show()                             print the whole recipe as YAML
        recipe.save("file.yaml")                  write it for Dashboard import
    """

    def __init__(self, text=None):
        data = _yaml(text) if text else {}
        self.signals: dict = data.get("signals", {}) or {}
        self.decisions: list = []
        for decision in data.get("decisions", []) or []:
            self.add_decision(decision, quiet=True)

    @classmethod
    def from_router(cls) -> "Recipe":
        """Load the recipe the Router is running, including Dashboard edits."""
        active = _default_recipe(_get_config()[0]) or {}
        return cls({"signals": active.get("signals") or {}, "decisions": active.get("decisions") or []})

    def copy(self) -> "Recipe":
        return copy.deepcopy(self)

    def _find_signal(self, name: str) -> dict:
        for signals in self.signals.values():
            for signal in signals:
                if signal.get("name") == name:
                    return signal
        raise KeyError(f"No signal named {name!r}")

    def _find_decision(self, name: str) -> dict:
        for decision in self.decisions:
            if decision.get("name") == name:
                return decision
        raise KeyError(f"No decision named {name!r}")

    def add_signal(self, kind: str, text) -> "Recipe":
        # Replaces a signal with the same name, so re-running a cell is safe.
        signal = _yaml(text)
        signals = self.signals.setdefault(kind, [])
        signals[:] = [s for s in signals if s.get("name") != signal.get("name")]
        signals.append(signal)
        return self

    def edit_signal(self, name: str, text) -> "Recipe":
        self._find_signal(name).update(_yaml(text))
        return self

    def add_decision(self, text, quiet: bool = False) -> "Recipe":
        decision = _yaml(text)
        decision.setdefault("algorithm", {"type": "static"})
        decision.setdefault("rules", {"operator": "AND", "conditions": []})
        decision["rules"].setdefault("operator", "AND")
        # Replaces a decision with the same name, so re-running a cell is safe.
        self.decisions = [d for d in self.decisions if d.get("name") != decision.get("name")]
        self.decisions.append(decision)
        return self

    def edit_decision(self, name: str, text) -> "Recipe":
        self._find_decision(name).update(_yaml(text))
        return self

    def to_dict(self) -> dict:
        return {"signals": copy.deepcopy(self.signals), "decisions": copy.deepcopy(self.decisions)}

    def show(self) -> None:
        print(yaml.safe_dump(self.to_dict(), sort_keys=False))

    def save(self, filename: str) -> Path:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        path = OUTPUT_DIR / filename
        path.write_text(yaml.safe_dump(
            {"recipes": [{"name": "default", "strategy": "priority", **self.to_dict()}]},
            sort_keys=False,
        ))
        print("Saved. Import it in Dashboard → Routing → Config editor → Import:", path)
        return path


def _as_recipe(recipe) -> dict:
    if isinstance(recipe, Recipe):
        recipe = recipe.to_dict()
    if isinstance(recipe, str):
        recipe = yaml.safe_load(textwrap.dedent(recipe))
    recipe = copy.deepcopy(recipe)
    recipe.setdefault("signals", {})
    recipe.setdefault("decisions", [])
    _resolve_deployments(recipe)
    return recipe


def _resolve_deployments(recipe: dict) -> None:
    # Recipes may say `deployment: vela` and let the workshop find the catalog name.
    for signals in recipe.get("signals", {}).values():
        for signal in signals or []:
            if signal.get("deployment") == "vela":
                name = _vela_deployment()
                if name is None:
                    raise RuntimeError(
                        "No vela3 deployment in the Router model catalog. "
                        "Ask the presenter to check the image configuration."
                    )
                signal["deployment"] = name


_CONDITION_KIND = {"keyword": "keywords"}


def _used_signals(decisions) -> set:
    """(signal kind, name) pairs that some decision's rule tree references."""
    found = set()

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") and node.get("name"):
                found.add((_CONDITION_KIND.get(node["type"], node["type"]), node["name"]))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for decision in decisions:
        walk(decision.get("rules", {}))
    return found


def apply_recipe(recipe, quiet: bool = False) -> dict:
    """Validate a recipe, hot-reload it into the Router, and wait until active."""
    recipe = _as_recipe(recipe)
    config, etag = _get_config()
    active = _default_recipe(config)
    if active is None:
        raise RuntimeError("The active configuration has no default recipe.")
    active["strategy"] = "priority"
    active["signals"] = copy.deepcopy(recipe["signals"])
    active["decisions"] = copy.deepcopy(recipe["decisions"])

    yaml_text = yaml.safe_dump(config, sort_keys=False)
    validation = requests.post(
        f"{MANAGEMENT_API}/api/v1/config/validate",
        json={"yaml": yaml_text},
        timeout=180,
    )
    if validation.status_code != 404 and not validation.ok:
        raise RuntimeError(f"Recipe rejected:\n{validation.text[:2000]}")

    update = requests.put(
        f"{MANAGEMENT_API}/api/v1/config",
        headers={"If-Match": etag} if etag else {},
        json={"yaml": yaml_text},
        timeout=180,
    )
    if not update.ok:
        raise RuntimeError(f"Recipe rejected:\n{update.text[:2000]}")

    expected = {d["name"] for d in recipe["decisions"]}
    # The Router starts a model only for signals that a decision reads, so wait
    # only for those; an unused signal would otherwise wait forever.
    used = _used_signals(recipe["decisions"])
    needed = {
        signal["deployment"]
        for kind, signals in recipe["signals"].items()
        for signal in signals or []
        if signal.get("deployment") and (kind, signal.get("name")) in used
    }
    if any(kind == "systemone" and not signal.get("deployment")
           for kind, signals in recipe["signals"].items()
           for signal in signals or [] if (kind, signal.get("name")) in used):
        needed.add(_decision_deployment(config))
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        observed = {
            d.get("name") for d in (_default_recipe(_get_config()[0]) or {}).get("decisions", [])
        }
        try:
            ready = requests.get(f"{MANAGEMENT_API}/ready", timeout=10).json().get("ready")
        except (requests.RequestException, ValueError):
            ready = False
        if observed == expected and ready is True and all(map(_deployment_ready, needed)):
            break
        time.sleep(1)
    else:
        raise RuntimeError("The Router did not activate the recipe in time.")

    if not quiet:
        print("✓ Recipe active")
        for decision in sorted(recipe["decisions"], key=lambda d: d.get("priority", 0), reverse=True):
            models = ", ".join(ref.get("model", "?") for ref in decision.get("modelRefs", []))
            print(f"  {decision.get('priority', 0):>4}  {decision['name']:<20} → {models}")
    return recipe


def start_fresh() -> None:
    """Reset the Router to the workshop's starting recipe."""
    apply_recipe(STARTER_RECIPE)


def show_active_recipe() -> None:
    recipe = _default_recipe(_get_config()[0]) or {}
    print(yaml.safe_dump(
        {"signals": recipe.get("signals", {}), "decisions": recipe.get("decisions", [])},
        sort_keys=False,
    ))


# --------------------------------------------------------------------------
# Environment check
# --------------------------------------------------------------------------

def check_environment() -> bool:
    all_ok = True
    for name, url in (("routine-model", ROUTINE_ENDPOINT), ("reasoning-model", REASONING_ENDPOINT)):
        try:
            response = requests.get(f"{url}/v1/models", timeout=5)
            ok = response.ok
            served = ", ".join(m.get("id", "?") for m in response.json().get("data", [])) if ok else ""
        except (requests.RequestException, ValueError):
            ok, served = False, ""
        all_ok &= ok
        print(f"{'✓' if ok else '✗'} {name}" + (f" ({served})" if served else ""))

    services = {
        "Semantic Router": f"{ROUTER_API}/v1/models",
        "Router management API": f"{MANAGEMENT_API}/health",
        "Dashboard": DASHBOARD_HEALTH_URL,
    }
    for name, url in services.items():
        try:
            ok = requests.get(url, timeout=5).ok
        except requests.RequestException:
            ok = False
        all_ok &= ok
        print(f"{'✓' if ok else '✗'} {name}")

    try:
        config = _get_config()[0]
        decision = _decision_deployment(config)
        vela = _vela_deployment(config)
    except requests.RequestException:
        config, decision, vela = {}, "d3-lite", None
    # D3 Lite runs as its own CPU service; the Router lists it only once a recipe uses it.
    endpoint = ((_catalog(config).get("deployments") or {}).get(decision) or {}).get("endpoint")
    try:
        decision_ok = bool(endpoint) and requests.get(f"{endpoint}/health", timeout=5).ok
    except requests.RequestException:
        decision_ok = False
    decision_ok = decision_ok or _deployment_ready(decision)
    if decision_ok:
        print(f"✓ Decision model ({decision})")
    else:
        # A Router-managed decision model starts when a recipe first uses it.
        print(f"• Decision model ({decision}) starts when a recipe uses it")
    print(f"{'✓' if vela else '✗'} PII model in catalog ({vela or 'missing'})")
    all_ok &= vela is not None

    try:
        from IPython.display import HTML, display

        display(HTML(
            f'<a href="{DASHBOARD_URL}" target="_blank" rel="noopener" '
            'style="display:inline-block;margin-top:10px;padding:9px 14px;'
            'border:1px solid #888;border-radius:7px;text-decoration:none">'
            "Open vLLM-SR Dashboard</a>"
        ))
    except ImportError:
        pass
    print("Dashboard login:", os.getenv("DASHBOARD_ADMIN_EMAIL", "admin@workshop.local"),
          "/", os.getenv("DASHBOARD_ADMIN_PASSWORD", "workshop2026"))
    if not all_ok:
        print("\nSomething is missing. Open a terminal and run: /opt/workshop/bin/start-platform.sh")
    return all_ok


# --------------------------------------------------------------------------
# Routing preview
# --------------------------------------------------------------------------

def _record_in_insights(prompt: str) -> None:
    if not RECORD_IN_INSIGHTS:
        return
    try:
        requests.post(
            f"{ROUTER_API}/v1/chat/completions",
            json={
                "model": ROUTED_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 16,
            },
            timeout=180,
        )
    except requests.RequestException:
        pass


def _route(prompt: str, record: bool = True) -> dict:
    response = requests.post(
        f"{MANAGEMENT_API}/api/v1/routing/preview?trace=true",
        json={"model": ROUTED_MODEL, "text": prompt},
        timeout=180,
    )
    response.raise_for_status()
    body = response.json()
    result = body.get("decision_result") or {}
    decision = (
        result.get("decision_name") or result.get("decision") or result.get("name")
        or body.get("selected_decision") or body.get("decision")
    )
    model = (
        result.get("model") or result.get("selected_model")
        or body.get("selected_model") or body.get("model")
    )
    if isinstance(decision, dict):
        decision = decision.get("name")
    if isinstance(model, dict):
        model = model.get("name")
    if record:
        _record_in_insights(prompt)
    return {
        "prompt": prompt,
        "decision": decision,
        "model": model,
        "signal_values": body.get("signal_values", {}) or {},
        "signal_errors": body.get("signal_errors", {}) or {},
        "matched_signals": result.get("matched_signals", {}) or {},
        "runner_up": (body.get("decision_ranking") or {}).get("runner_up"),
        "raw": body,
    }


def _signal_lines(result: dict) -> list[str]:
    lines = []
    for name, value in result["signal_values"].items():
        if name.count(":") >= 2 and not value:
            continue  # per-label PII scores that did not fire
        if isinstance(value, float):
            value = f"{value:.2f}"
        lines.append(f"{name} = {value}")
    if not lines:
        for kind, names in result["matched_signals"].items():
            lines.extend(f"{kind}:{name} matched" for name in names)
    return lines or ["none matched"]


def preview_route(prompt: str) -> dict:
    """Show which signals fired, which decision won, and which model answers."""
    result = _route(prompt)
    print(textwrap.fill(prompt, 88, initial_indent="PROMPT    ", subsequent_indent=" " * 10))
    for i, line in enumerate(_signal_lines(result)):
        print(("SIGNALS   " if i == 0 else " " * 10) + line)
    for name, error in result["signal_errors"].items():
        print(f"ERROR     {name}: {error} (counted as no match)")
    beat = f"  (beat {result['runner_up']})" if result["runner_up"] else ""
    print(f"DECISION  {result['decision']}{beat}")
    print(f"MODEL     {result['model']}")
    print()
    return result


def route_table(prompts) -> list[dict]:
    """Route several prompts and print one line each."""
    results = []
    for prompt in prompts:
        result = _route(prompt)
        results.append(result)
        short = prompt if len(prompt) <= 60 else prompt[:57] + "..."
        print(f"{result['model'] or '?':<16} {result['decision'] or '?':<20} {short}")
    return results


# --------------------------------------------------------------------------
# PII spans
# --------------------------------------------------------------------------

def show_pii_spans(prompt: str) -> list[dict]:
    """Ask the Vela model directly which spans in the prompt are personal data."""
    vela = _vela_deployment()
    if vela is None:
        raise RuntimeError("No vela3 deployment in the Router model catalog.")
    deadline = time.monotonic() + 600
    while not _deployment_ready(vela):
        if time.monotonic() > deadline:
            raise RuntimeError(f"{vela} did not become ready.")
        time.sleep(2)
    response = requests.post(
        f"{MANAGEMENT_API}/api/v1/diagnostics/models/systemone",
        json={
            "deployment": vela,
            "request": {
                "state": prompt,
                "questions": {
                    "personal_data_spans": {
                        "type": "span",
                        "instructions": "Which spans are personal information?",
                        "criteria": ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER"],
                    }
                },
                "options": {"return_meta": True},
            },
        },
        timeout=120,
    )
    response.raise_for_status()
    spans = response.json().get("spans", {}).get("personal_data_spans", [])
    print(f"Vela ({vela}) found {len(spans)} span(s):")
    for span in spans:
        print(f"  {span['label']:<14} {span['text']!r:<28} score={span['probability']:.2f}")
    return spans


# --------------------------------------------------------------------------
# Scorecard and export
# --------------------------------------------------------------------------

def run_scorecard(cases: dict) -> int:
    """cases: {name: (prompt, expected_model)}. Returns the number passed."""
    passed = 0
    for name, (prompt, expected) in cases.items():
        result = _route(prompt)
        ok = result["model"] == expected
        passed += ok
        got = "" if ok else f"   expected {expected}"
        if result["signal_errors"]:
            got += "   signal errors: " + ", ".join(f"{k}={v}" for k, v in result["signal_errors"].items())
        print(f"{'✓' if ok else '✗'} {name:<20} {result['decision'] or '?':<20} → {result['model']}{got}")
    print(f"\n{passed}/{len(cases)} passed")
    return passed


def export_router(cases: dict, folder: str = "my-semantic-router") -> Path:
    """Write the active Router config, acceptance prompts and a start script."""
    export_dir = OUTPUT_DIR / folder
    export_dir.mkdir(parents=True, exist_ok=True)
    config = _get_config()[0]
    catalog = config.setdefault("global", {}).setdefault("model_catalog", {})
    deployments = {
        "d3-lite": {
            "provider": "model_runtime",
            "artifact": "vllm-sr/d3-lite",
            "device": "auto",
            "public_name": "d3-lite",
        }
    }
    vela = _vela_deployment(config)
    if vela:
        deployments[vela] = {
            "provider": "model_runtime",
            "artifact": "vllm-sr/vela3-fast",
            "device": "auto",
            "public_name": vela,
        }
    catalog["deployments"] = deployments
    catalog["system"] = {"decision_model": {"deployment": "d3-lite"}}

    (export_dir / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False))
    (export_dir / "routing-tests.yaml").write_text(yaml.safe_dump({
        "model": ROUTED_MODEL,
        "cases": [
            {"name": name, "prompt": prompt, "expected_model": expected}
            for name, (prompt, expected) in cases.items()
        ],
    }, sort_keys=False))
    start = export_dir / "start.sh"
    start.write_text(
        "#!/usr/bin/env bash\nset -euo pipefail\n"
        "vllm-sr config validate --config config.yaml\n"
        "vllm-sr serve --config config.yaml\n"
    )
    start.chmod(0o755)
    (export_dir / "README.md").write_text(
        "# My Semantic Router\n\n"
        "Run on a machine with Docker or Podman and the vllm-sr CLI.\n\n"
        "1. Set the two task-model endpoints in config.yaml "
        "(provider_model_id, backend_refs[].endpoint).\n"
        "2. Run ./start.sh.\n"
        "3. Check the prompts in routing-tests.yaml.\n"
    )
    print("Exported:", export_dir)
    for path in sorted(export_dir.iterdir()):
        print("  ", path.name)
    return export_dir
