#!/usr/bin/env python3
"""Router: turn one request in plain words into a decision about the repository, the goal and the tools.

A program decides, no model does. It reads what the request asks (an order, a question, a review, a setup,
a publication), asks scripts/repo_fingerprint.py what the folder is, picks a recipe of settings/recipes.yml
and, for every capability of that recipe, the first provider this client and this machine really have.
The decision names the evidence of each choice, what leaves the machine, the permission the request needs
and how the result is verified. It never edits a file and never starts a tool.

A work order opens one task. A follow-up updates that task instead of opening another. The task has a key
and a state in ~/.standards/router/tasks, so a new session finds the work an old one left.

Usage: python scripts/router.py route "REQUEST" [--cwd DIR] [--client claude|opencode|coordinator|antigravity] [--json]
       python scripts/router.py tasks [--cwd DIR]
       python scripts/router.py done KEY
       python scripts/router.py check
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import repo_fingerprint  # noqa: E402

SCHEMA = "standards/route-decision/v1"
CLIENTS = ("claude", "opencode", "coordinator", "antigravity")
INTENTS = ("work", "query", "review", "setup", "publish", "control", "message", "other")
DEFAULTS = {
    "owner": "session",
    "auto_parallel": True,
    "auto_local_ai": True,
    "ask_before_orchestrate": False,
    "task_ttl_h": 12,
    "max_context_chars": 2400,
}
# Words that open a question. A request that starts with one asks for an answer, whatever verb follows.
QUESTION = re.compile(r"^(qué|que|por qué|porque|cómo|como|cuál|cual|cuáles|cuándo|dónde|quién|what|why|how|which|when|where|who|"
                      r"is|are|does|do|should|would|will|es|son|hay|debería|conviene)\b")
ASK = re.compile(r"^(explica\w*|explíca\w*|explain|describe\w*|cuéntame|dime|tell me|muéstrame|show me|resume|resúme\w*|summari[sz]e|"
                 r"analiza\w*|analy[sz]e|compara\w*|compare|lista\w*|list)\b")
POLITE = re.compile(r"^(por favor,?|please,?|puedes|podrías|podrias|can you|could you|necesito que|quiero que|i need you to|"
                    r"i want you to|ahora|now|ok,?|vale,?|bien,?)\s+")
RESUME = re.compile(r"^(continúa|continua|continuar|continúe|continue|sigue|seguir|siga|retoma|retóma|retomar|retome|keep going)\b")
CLITICS = "(lo|la|los|las|le|les|me|nos)?"


def verbs(spanish: str, english: str) -> re.Pattern:
    """A pattern for orders. Each Spanish verb is given as `imperative/accented/infinitive/formal`, so a noun
    that shares its stem, such as "cambios", never reads as an order. An English verb counts only as the first
    word, because "build", "change" or "release" are nouns everywhere else."""
    forms = []
    for entry in spanish.split():
        plain, accented, infinitive, formal = entry.split("/")
        forms += [plain + CLITICS, accented + CLITICS, infinitive + CLITICS, formal + "s?" + CLITICS]
    return re.compile(r"\b(" + "|".join(forms) + r")\b|^(" + "|".join(english.split()) + r")\b")


CHANGE = verbs(
    "corrige/corríge/corregir/corrija arregla/arrégla/arreglar/arregle mejora/mejóra/mejorar/mejore "
    "agrega/agréga/agregar/agregue añade/añáde/añadir/añada implementa/impleménta/implementar/implemente "
    "crea/créa/crear/cree cambia/cámbia/cambiar/cambie modifica/modifíca/modificar/modifique "
    "actualiza/actualíza/actualizar/actualice refactoriza/refactoríza/refactorizar/refactorice "
    "elimina/elimína/eliminar/elimine borra/bórra/borrar/borre quita/quíta/quitar/quite "
    "optimiza/optimíza/optimizar/optimice reescribe/reescríbe/reescribir/reescriba migra/mígra/migrar/migre "
    "convierte/conviérte/convertir/convierta termina/termína/terminar/termine completa/compléta/completar/complete "
    "integra/intégra/integrar/integre renombra/renómbra/renombrar/renombre mueve/muéve/mover/mueva "
    "traduce/tradúce/traducir/traduzca haz/haz/hacer/haga pon/pon/poner/ponga ajusta/ajústa/ajustar/ajuste "
    "simplifica/simplifíca/simplificar/simplifique repara/repára/reparar/repare "
    "soluciona/solucióna/solucionar/solucione resuelve/resuélve/resolver/resuelva escribe/escríbe/escribir/escriba "
    "limpia/límpia/limpiar/limpie ordena/ordéna/ordenar/ordene busca/búsca/buscar/busque encuentra/encuéntra/encontrar/encuentre "
    "genera/génera/generar/genere dibuja/dibúja/dibujar/dibuje diseña/diséña/diseñar/diseñe ilustra/ilústra/ilustrar/ilustre "
    "documenta/documénta/documentar/documente redacta/redácta/redactar/redacte graba/grába/grabar/grabe anima/ánima/animar/anime "
    "incluye/inclúye/incluir/incluya adjunta/adjúnta/adjuntar/adjunte sustituye/sustitúye/sustituir/sustituya "
    "guarda/guárda/guardar/guarde continua/continúa/continuar/continúe sigue/sigue/seguir/siga retoma/retóma/retomar/retome "
    "reemplaza/reempláza/reemplazar/reemplace acelera/aceléra/acelerar/acelere reduce/redúce/reducir/reduzca "
    "ejecuta/ejecúta/ejecutar/ejecute perfila/perfíla/perfilar/perfile prepara/prepára/preparar/prepare extrae/extráe/extraer/extraiga",
    "fix add improve implement create change update refactor remove delete optimi[sz]e rewrite migrate convert make "
    "build write rename move translate finish integrate simplify repair solve clean find search draw design generate "
    "illustrate document include attach replace reduce speed run use execute port profile prepare extract upscale")
PUBLISH = verbs("sube/súbe/subir/suba publica/publíca/publicar/publique despliega/despliéga/desplegar/despliegue "
                "fusiona/fusióna/fusionar/fusione lanza/lánza/lanzar/lance", "push deploy merge release publish ship")
REVIEW = verbs("revisa/revísa/revisar/revise audita/audíta/auditar/audite critica/critíca/criticar/critique", "review audit critique")
SETUP = verbs("incorpora/incorpóra/incorporar/incorpore adopta/adópta/adoptar/adopte organiza/organíza/organizar/organice "
              "reorganiza/reorganíza/reorganizar/reorganice estructura/estructúra/estructurar/estructure "
              "inicializa/inicialíza/inicializar/inicialice", r"onboard setup set\sup scaffold")
SETUP_OBJECT = re.compile(r"\b(repositorio|repo|repository|estándar|estandar|standard|proyecto|project|carpetas|folders)\b")
CONTROL_VERB = re.compile(r"^(pausa\w*|pausar|pause|detén|detente|detener|para|parar|stop|cancela\w*|cancel|aborta\w*|abort|"
                          r"reanuda\w*|resume)\b")
CONTROL_OBJECT = re.compile(r"\b(plan|trabajo|ejecución|ejecucion|todo|autopilot|autopiloto|tarea|tareas|coordinador|run|work|everything)\b")
WHY_STOPPED = re.compile(r"^(por qué|porque|por que|why)\b.*\b(no puedes|no pudiste|no puede|se detuvo|se paró|se paro|bloquead\w*|"
                         r"bloqueo\w*|can't you|cannot you|couldn't you|did it stop|is it blocked|blocked)\b")
STATUS = re.compile(r"\b(estado|status|avance|progreso|progress)\b")
READY = re.compile(r"\b(listo|lista|listos|listas|preparado|preparada|ready|mergeable|se puede fusionar|puedo fusionar|"
                   r"podemos fusionar|can i merge|can we merge|safe to merge)\b")
CHANGE_OBJECT = re.compile(r"\b(pr|prs|pull request|merge request|cambio|cambios|change|rama|branch)\b")
# A verb of speech is a message by itself. A verb of sending needs the word message, so "manda esta tarea a OpenCode"
# stays a work order.
SPEECH_VERB = re.compile(r"^(avisa|avísale|avisale|dile|díselo|escríbele|escribele|pregúntale|preguntale|tell(?! me\b)|notify|ping)\b")
SEND_VERB = re.compile(r"^(manda|mándale|mandale|mandar|envía|envia|envíale|enviale|enviar|send|message)\b")
MESSAGE_NOUN = re.compile(r"\b(mensaje|mensajes|message|messages|aviso|nota|note)\b")
SESSION_OBJECT = re.compile(r"\b(sesión|sesion|sesiones|session|sessions|peer|peers|peerbox|opencode|agente|agentes|agent|agents)\b")
# A wish names the thing and not the action: "quiero una web", "que la barra de arriba se quede fija". Wishing for an
# explanation is still a question.
WISH = re.compile(r"^(quiero|quisiera|necesito|me gustaría|i want|i need|i would like|i'd like)\s+"
                  r"(un|una|unos|unas|el|la|los|las|otro|otra|más|mas|an?|the|some|another|more)\s+(\w+)")
WISH_ANSWER = re.compile(r"^(resumen|explicaci[oó]n|respuesta|opini[oó]n|ejemplos?|consejos?|ayuda|ideas?|informaci[oó]n|recomendaci[oó]n|"
                         r"lista|comparaci[oó]n|an[aá]lisis|summary|explanation|answer|opinion|examples?|advice|help|information|"
                         r"recommendation|list|comparison|analysis)$")
WISH_STATE = re.compile(r"^que\s+(el|la|los|las|mi|mis|cada)\s+\w+.*\b(quede|queden|sea|sean|esté|estén|aparezca|aparezcan|salga|salgan|"
                        r"abra|abran|cierre|cierren|mueva|muevan|vea|vean|tenga|tengan|cargue|carguen|funcione|funcionen)\b")
CONTINUE = re.compile(r"^(también|tambien|además|ademas|y |pero |mejor |en vez|no,|sí,|si,|also|and |but |instead|actually|wait)\b")
THIRD_PARTY = ("remote",)
# A request that names who should do the work, such as "con Colibri". The router then says which model that executor
# serves, the bench evidence it has and whether it may do the task, and never offers another executor in its place.
EXECUTOR_NAME = re.compile(r"\b(?:con|usando|using|with|via|en|in|por|by)\s+(colibri|ollama|opencode)\b", re.IGNORECASE)
PRIVATE_HOST_RE = re.compile(
    r"(?:file://|\b(?:localhost|127\.\d{1,3}\.\d{1,3}\.\d{1,3}|0\.0\.0\.0|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"[a-z0-9-]+\.local)\b|\[::1\]|(?<![\w:])::1(?![\w:]))",
    re.IGNORECASE,
)
RUST_HOTPATH_TERMS = (
    "hotpath", "hotpaths", "hotspot", "hotspots", "bottleneck", "bottlenecks",
    "cuello de botella", "cuellos de botella", "port", "portar", "rewrite", "reescribir",
    "perfilar", "profiling", "benchmark",
)
COMPOSABLE_ORDER = (
    "sdd-feature",
    "media-asset-prep",
    "scene-3d-blender",
    "scene-3d-web",
    "technical-explainer",
    "repo-launch-video",
    "video-explainer",
    "web-motion-upgrade",
)


def home() -> Path:
    return repo_fingerprint.home()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def first_sentence(prompt: str) -> str:
    text = re.sub(r"\s+", " ", str(prompt or "")).strip().lower().lstrip("¿¡ ")
    return re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0]


def classify(prompt: str) -> tuple[str, str]:
    """(intent, why). An order starts with what to do. A question starts with a question word or asks to explain."""
    text = first_sentence(prompt)
    if not text or text.startswith("/"):
        return "other", "no request text, or a command of the client"
    polite = False
    while True:
        found = POLITE.match(text)
        if not found:
            break
        text, polite = text[found.end():], True
    words = text.rstrip(".!?").split()
    control = CONTROL_VERB.match(text)
    if control and (len(words) <= 3 or CONTROL_OBJECT.search(text)):
        return "control", f"asks to '{control.group(0)}' the running work"
    if WHY_STOPPED.match(text):
        return "control", "asks why the work stopped"
    if len(words) <= 8 and STATUS.search(text) and re.match(r"^(muéstrame|muestrame|dime|show|cuál|cual|cómo|como|qué|que|what|how|estado|status)\b", text):
        return "control", "asks for the status of the running work"
    if SESSION_OBJECT.search(text) and (SPEECH_VERB.match(text) or (SEND_VERB.match(text) and MESSAGE_NOUN.search(text))):
        return "message", "asks to send a message to another session"
    if READY.search(text) and CHANGE_OBJECT.search(text):
        return "review", "asks whether a change is ready to merge"
    if WISH_STATE.match(re.sub(r"^(quiero|necesito)\s+", "", first_sentence(prompt))) and not text.endswith("?"):
        return "work", "says how something must end up"
    if not polite and QUESTION.match(text):
        return "query", f"starts with the question word '{QUESTION.match(text).group(1)}'"
    if ASK.match(text):
        return "query", f"asks to '{ASK.match(text).group(1)}'"
    lead = " ".join(text.split()[:5])
    if SETUP.search(lead) and SETUP_OBJECT.search(text):
        return "setup", f"asks to '{SETUP.search(lead).group(0)}' a repository"
    change = CHANGE.search(lead)
    if change:
        return "work", f"starts with the verb '{change.group(0)}'"
    # An order after a description: "la ventana tarda en cargar, mejora el rendimiento".
    for clause in re.split(r"[,;:]\s+|\s+(?:y|and|pero|but|entonces|so)\s+", text)[1:]:
        found = CHANGE.match(clause.strip()) or CHANGE.search(" ".join(clause.split()[:2]))
        if found and not QUESTION.match(clause.strip()):
            return "work", f"a clause starts with the verb '{found.group(0)}'"
    # Without a change verb, the first of the two decides: "review it before pushing" is a review.
    found = sorted((m.start(), name, m.group(0)) for name, m in (("publish", PUBLISH.search(lead)), ("review", REVIEW.search(lead))) if m)
    if found:
        return found[0][1], f"asks to '{found[0][2]}'"
    wish = WISH.match(text)
    if wish and re.match(r"(revisi[oó]n|auditor[ií]a|review|audit)$", wish.group(3)):
        return "review", f"asks for a review: '{wish.group(0)}'"
    if wish and not WISH_ANSWER.match(wish.group(3)) and not text.endswith("?"):
        return "work", f"asks for a result: '{wish.group(0)}'"
    if text.endswith("?"):
        return "query", "ends with a question mark"
    return "other", "no order, question or review was recognized"


def resumes(prompt: str) -> bool:
    """True when the request asks to go on with work already started: continúa, sigue or retoma. A question is not one."""
    text = first_sentence(prompt)
    if not text or prompt.strip().startswith("¿") or text.endswith("?"):
        return False
    while True:
        found = POLITE.match(text)
        if not found:
            break
        text = text[found.end():]
    return bool(RESUME.match(text))


def load_yaml(path: Path) -> dict:
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def parallel_limit() -> int:
    return load_yaml(ROOT / "settings" / "orchestration.yml")["concurrency"]["max_parallel"]


def load_recipes(path: Path | None = None) -> dict:
    return load_yaml(path or ROOT / "settings" / "recipes.yml")


def statuses() -> dict:
    """Status of every tool the radar and the MCP catalog know, by name."""
    found: dict[str, str] = {}
    try:
        for entry in load_yaml(ROOT / "radar" / "radar.yml").get("entries") or []:
            found["radar:" + str(entry.get("name"))] = entry.get("status")
        for server in load_yaml(ROOT / "settings" / "mcp" / "catalog.yml").get("servers") or []:
            found["mcp:" + str(server.get("name"))] = server.get("status")
    except Exception:  # noqa: BLE001 (a bundle without the radar still routes, with the status written in the recipe)
        pass
    return found


def provider_status(provider: dict, known: dict) -> str:
    return (known.get("radar:" + str(provider.get("radar"))) or known.get("mcp:" + str(provider.get("mcp")))
            or provider.get("status") or "assess")


def owner_limits(root: Path) -> dict:
    """What the owner's policy says about this folder: local only or not, and who runs a work order."""
    out = {**DEFAULTS, "local_only": True, "privacy": "unknown", "cost_mode": "unknown",
           "why_local": "the owner's policy could not be read, so nothing is sent to a third party"}
    try:
        import orchestrate
        conf, local = orchestrate.policy(), orchestrate.local_config()
        mode = orchestrate.cost_mode(conf, local)[0]
        cls = orchestrate.privacy_class(root, conf, local)[0]
        strict = conf["privacy"]["classes"][cls].get("remote_free") == "deny"
        chosen = {**(conf.get("routing") or {}), **(local.get("router") or {})}
        # With nothing set the coordinator owns a work order, so the owner never types a switch. An explicit `session` stays.
        out.update({"owner": "coordinator", **chosen})
        out.update(privacy=cls, cost_mode=mode, local_only=mode == "local-only" or strict,
                   why_local=f"cost mode {mode}" if mode == "local-only" else f"a {cls} folder" if strict else "")
    except Exception:  # noqa: BLE001 (fail closed: keep the task local)
        pass
    return out


def mcp_servers(root: Path, folder: str) -> set[str]:
    """Names of the MCP servers the project already configures, for any supported client."""
    names: set[str] = set()
    candidates = []
    for base in {root, root / folder}:
        for name, key in ((".mcp.json", "mcpServers"), ("opencode.json", "mcp"), (".agents/mcp_config.json", "mcpServers")):
            candidates.append((base / name, key))
    ag_global = Path(os.environ["ANTIGRAVITY_MCP_CONFIG"]) if os.environ.get("ANTIGRAVITY_MCP_CONFIG") else (
        Path.home() / ".gemini" / "antigravity" / "mcp_config.json"
    )
    candidates.append((ag_global, "mcpServers"))
    for path, key in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            names |= set((data.get(key) or {}).keys())
        except (OSError, ValueError, AttributeError):
            continue
    return names


def skill_present(name: str) -> bool:
    places = [ROOT / "skills" / name, HERE.parents[2] / name if len(HERE.parents) > 2 else ROOT]
    for env_key in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT"):
        plugin = os.environ.get(env_key)
        if plugin:
            places.append(Path(plugin) / "skills" / name)
    return any((place / "SKILL.md").is_file() for place in places)


def is_available(provider: dict, signals: set[str], servers: set[str]) -> bool | None:
    """True when the provider is seen, False when it is not there, None when it cannot be seen from here."""
    detect = provider.get("detect")
    if detect == "always":
        return True
    if not isinstance(detect, dict):
        return None
    if "signal" in detect:
        return detect["signal"] in signals
    if "which" in detect:
        return any(shutil.which(program) for program in detect["which"])
    if "mcp" in detect:
        return detect["mcp"] in servers
    if "skill" in detect:
        return skill_present(detect["skill"])
    if "platform" in detect:
        return (os.name == "nt") == (detect["platform"] == "windows")
    return None


def choose_provider(name: str, capability: dict, client: str, signals: set[str], servers: set[str], limits: dict,
                    known: dict) -> dict:
    """The first provider of a capability that this client and machine have. The rest are named with the reason."""
    seen, missing, passed = [], [], []
    for provider in capability.get("providers") or []:
        status = provider_status(provider, known)
        row = {"provider": provider["id"], "status": status, "runs": provider.get("runs"),
               "leaves_machine": provider.get("leaves_machine", "nothing")}
        if status == "hold":
            passed.append({**row, "why_not": "on hold in the radar"})
        elif client not in (provider.get("clients") or CLIENTS):
            passed.append({**row, "why_not": f"not offered in {client}"})
        elif provider.get("needs_signal") and provider["needs_signal"] not in signals:
            passed.append({**row, "why_not": f"the folder has no {provider['needs_signal']} files"})
        elif provider.get("runs") in THIRD_PARTY and limits["local_only"]:
            passed.append({**row, "why_not": f"it sends data out and {limits['why_local']} keeps the task on this machine"})
        else:
            available = is_available(provider, signals, servers)
            (seen if available else missing if available is False else seen).append({**row, "available": available})
    ready = [r for r in seen if r["available"]] or [r for r in seen if r["available"] is None]
    if ready:
        chosen = ready[0]
        others = [{"provider": r["provider"], "why_not": "a provider earlier in the list is available"}
                  for r in seen + missing if r is not chosen]
        why = ("seen in the project or on this machine" if chosen["available"] else "cannot be seen from here, so not checked")
        note = "" if chosen["status"] in ("adopt", "trial") else ". In assessment: not proven in this standard yet"
        return {"capability": name, **chosen, "why": why + note, "requirement": None,
                "alternatives": others + [{"provider": p["provider"], "why_not": p["why_not"]} for p in passed]}
    first = missing[0] if missing else None
    need = None
    if first:
        spec = next(p for p in capability["providers"] if p["id"] == first["provider"])
        detect = spec.get("detect") if isinstance(spec.get("detect"), dict) else {}
        need = (f"Add it with: python scripts/orchestrate.py mcp config {detect['mcp']} --client {client if client in ('claude', 'opencode', 'antigravity') else 'claude'}"
                if "mcp" in detect else f"{detect['which'][0]} is not installed" if "which" in detect
                else f"The folder shows no {detect['signal']}" if "signal" in detect
                else f"It needs a {detect['platform']} machine and this one is not" if "platform" in detect
                else f"It needs {first['provider']}")
    return {"capability": name, "provider": None, "available": False, "status": None, "runs": None, "leaves_machine": "nothing",
            "why": "no provider of this capability is available here", "requirement": need,
            "alternatives": [{"provider": r["provider"], "why_not": "not found in the project or on this machine"} for r in missing]
            + [{"provider": p["provider"], "why_not": p["why_not"]} for p in passed]}


def words_in(text: str, words: list[str]) -> list[str]:
    low = " " + re.sub(r"[^\w\sáéíóúñ./-]", " ", text.lower()) + " "
    return [w for w in words or [] if f" {w} " in low]


def is_private_or_local_url(text: str) -> bool:
    """True when text targets localhost, file://, *.local, or private RFC 1918 networks."""
    return bool(PRIVATE_HOST_RE.search(str(text or "")))


def perf_hotpath_explicit(prompt: str) -> bool:
    """True only when fast-anything or Rust hotpath/bottleneck porting is explicitly requested."""
    low = " " + re.sub(r"[^\w\sáéíóúñ./-]", " ", str(prompt or "").lower()) + " "
    if " fast-anything " in low:
        return True
    if " rust " not in low:
        return False
    return any(f" {term} " in low for term in RUST_HOTPATH_TERMS)


def pick_recipe(intent: str, signals: set[str], prompt: str, recipes: list[dict],
                profile: str | None = None) -> tuple[dict | None, list[dict], str, int]:
    """(recipe, the others that matched, why, subject score). The subject score counts only the words that
    name what the request is about, so it can tell two folders apart. Once the profile is known, a recipe of
    another profile is skipped when the request names none of its words or wins_on. A verb such as "fix" names
    no kind of project."""
    scored = []
    for order, recipe in enumerate(recipes):
        if intent not in recipe.get("intents", []):
            continue
        if profile and profile in (recipe.get("forbid_profiles") or []):
            continue
        if recipe.get("id") == "perf-hotpath-rust" and not perf_hotpath_explicit(prompt):
            continue
        if recipe.get("id") == "external-web-audit-stealth" and is_private_or_local_url(prompt):
            continue
        asked = re.search(recipe["request"], prompt, re.IGNORECASE) if recipe.get("request") else None
        if recipe.get("request") and not asked:
            continue
        hits = [s for s in recipe.get("signals_any") or [] if s in signals]
        if recipe.get("signals_any") and not hits:
            continue
        words = words_in(prompt, recipe.get("words") or [])
        verbs = words_in(prompt, recipe.get("verbs") or [])
        named = [asked.group(0)] if asked else words_in(prompt, recipe.get("wins_on") or [])
        explicit_hit = bool(words or named) or (recipe.get("id") == "perf-hotpath-rust" and perf_hotpath_explicit(prompt))
        if recipe.get("require_explicit") and not explicit_hit:
            continue
        subject_hits = set(recipe.get("subject_signals") or []) & signals
        if recipe.get("subject_signals") is not None and not explicit_hit and not subject_hits:
            continue
        if profile and recipe.get("profile") and recipe["profile"] != profile and not explicit_hit:
            continue
        # A request that names the recipe's object (a PR, a diff) beats any signal of the folder.
        bonus = 50 if recipe.get("require_explicit") and explicit_hit else 0
        score = (len(hits) + len(subject_hits)) * 2 + (len(words) + len(verbs)) * 3 + bonus + (1000 if named else 0)
        scored.append((score, -order, recipe, hits, named + words + verbs, len(words) * 3))
    if not scored:
        return None, [], "no recipe matches this request in this folder", 0
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    _, _, best, hits, words, subject = scored[0]
    why = "; ".join(part for part in (f"the folder shows {', '.join(hits)}" if hits else "",
                                      f"the request says {', '.join(words)}" if words else "") if part) or "the kind of request"
    return best, [{"recipe": item[2]["id"], "score": item[0]} for item in scored[1:]], why, subject


def compose_steps(prompt: str, recipe: dict | None, signals: set[str], recipes: list[dict] | None = None) -> list[str]:
    """Single-pass ordered recipe pipeline when one request explicitly combines multiple stages."""
    if not recipe:
        return []
    by_id = {r.get("id"): r for r in (recipes or []) if r.get("id") in COMPOSABLE_ORDER}
    matched = []
    for rid in COMPOSABLE_ORDER:
        candidate = by_id.get(rid)
        if not candidate:
            continue
        if rid == "perf-hotpath-rust" and not perf_hotpath_explicit(prompt):
            continue
        if words_in(prompt, candidate.get("words") or []):
            matched.append(rid)
    if len(matched) >= 2:
        return matched
    if matched == ["sdd-feature"] and words_in(prompt, ["feature", "funcionalidad", "implement", "implementa", "build", "construye"]):
        if signals & {"web", "static-web"}:
            return ["sdd-feature", "web-experience"]
        if signals & {"node", "python", "go", "rust", "typescript", "dotnet", "powershell"}:
            return ["sdd-feature", "general-code"]
    return []


def required_mcps(prompt: str, recipe: dict | None, capability_names: list[str], stealth_allowed: bool) -> list[str]:
    """MCP servers strictly required on demand; empty for standard and out-of-domain work."""
    rid = (recipe or {}).get("id")
    low = prompt.lower()
    mcps: list[str] = []
    if rid == "scene-3d-blender":
        mcps.append("blender-mcp")
    if "penpot-design" in capability_names or (rid == "web-motion-upgrade" and "penpot" in low):
        mcps.append("penpot-mcp")
    if rid == "media-asset-prep" and "comfyui" in low:
        mcps.append("comfyui")
    if rid == "external-web-audit-stealth" and stealth_allowed:
        mcps.append("cloakbrowser")
    if rid == "perf-hotpath-rust":
        mcps.append("fast-anything")
    return sorted(set(mcps))


def find_focus(fp: dict, cwd: Path, prompt: str, intent: str, recipes: list[dict]) -> tuple[str, str, list[str]]:
    """(folder, why, candidates). The folder the request is about, or the folders it could be about.

    Order: the folder the session is in, the folder the request names, the only project that could take the
    request, the project whose subject words the request uses. Anything else is a question, never a guess.
    In the standard's own repository the root is the project, so a request that names no part stays there."""
    root = Path(fp["root"])
    try:
        inside = cwd.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        inside = "."
    subs = fp.get("subprojects") or []
    for sub in sorted(subs, key=lambda s: -len(s["path"])):
        if inside == sub["path"] or inside.startswith(sub["path"] + "/"):
            return sub["path"], "the session is inside this folder", []
    low = prompt.lower().replace("\\", "/")
    named = [s["path"] for s in subs if re.search(r"(?<![\w/])" + re.escape(s["path"].lower()) + r"(?![\w-])", low)
             or re.search(r"(?<![\w/-])" + re.escape(s["path"].rsplit("/", 1)[-1].lower()) + r"(?![\w-])", low)]
    if len(named) == 1:
        return named[0], "the request names this folder", []
    if not named and (fp.get("standard") or {}).get("own_source"):
        return ".", "the standard's own repository, and the request names none of its parts", []
    fits = []
    for sub in subs:
        if named and sub["path"] not in named:
            continue
        recipe, _, _, subject = pick_recipe(intent, {x["id"] for x in sub["signals"]}, prompt, recipes)
        if recipe:
            fits.append((subject, sub["path"]))
    if len(fits) == 1:
        return fits[0][1], "the only folder of the repository that could take this request", []
    if len(fits) > 1:
        fits.sort(reverse=True)
        if fits[0][0] > fits[1][0]:
            return fits[0][1], "the request uses the words of this folder's kind of project", []
        return ".", "several folders could be meant", sorted(path for _, path in fits)[:8]
    return ".", "the repository has one project", []


# Test tooling a workspace often keeps at its root for every package below it.
SHARED_TOOLING = {"tests", "playwright", "axe", "vitest", "jest", "pytest", "unittest", "storybook", "ci"}


def scope_signals(fp: dict, folder: str) -> tuple[list[dict], dict, str]:
    """(signals, commands, where the commands run). A folder keeps the test tooling and the test command of the
    repository root when it has none of its own, as in a workspace that runs every test from the root."""
    root_signals, root_commands = fp.get("signals") or [], fp.get("commands") or {}
    sub = next((s for s in fp.get("subprojects") or [] if s["path"] == folder), None) if folder != "." else None
    if sub is None:
        return root_signals, root_commands, "."
    have = {s["id"] for s in sub["signals"]}
    signals = sub["signals"] + [s for s in root_signals if s["id"] in SHARED_TOOLING and s["id"] not in have]
    if sub["commands"].get("test"):
        return signals, {**({"install": root_commands["install"]} if root_commands.get("install") and not sub["commands"].get("install") else {}),
                         **sub["commands"]}, folder
    inherited = {key: root_commands[key] for key in ("test", "install") if root_commands.get(key)} if root_commands.get("test") else {}
    return signals, {**sub["commands"], **inherited}, "." if root_commands.get("test") else folder


LEARNING = {"learning-site", "learning-app", "content-clarity", "docs-academic"}
WEB = {"web-create", "web-experience", "web-fix", "learning-site"}
DESKTOP = {"desktop-create", "windows-app", "learning-app"}


def fitting_agents(decision: dict) -> list[str]:
    """The agents that fit this repository, beyond the ones every work order gets."""
    signals = {s.get("id") for s in decision.get("signals") or []}
    out = []
    if decision.get("recipe") in LEARNING:
        out.append("content-auditor before and after content changes.")
    if decision.get("recipe") in WEB or signals & {"web", "static-web"}:
        out.append("web-tester after a page changes.")
    if decision.get("recipe") in DESKTOP or signals & {"desktop", "tkinter"}:
        out.append("For a window, notice, tray or dialog: the desktop-improve skill, then desktop-tester.")
    return out


def merge_setting() -> str:
    try:
        import merge_when_green
        return merge_when_green.owner_setting()
    except Exception:  # noqa: BLE001 (a bundle without it keeps every merge with the owner)
        return "ask"


def experience_for(prompt: str, root: Path) -> dict | None:
    try:
        import standard
        choice = standard.choose_subprofile(prompt, root)
        return {"subprofile": choice["subprofile"], "why": choice["why"]}
    except Exception:  # noqa: BLE001 (a bundle without the profiles routes without naming an experience)
        return None


# Tasks


def tasks_dir() -> Path:
    path = home() / "router" / "tasks"
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_tasks(root: str | None = None) -> list[dict]:
    rows = []
    for path in tasks_dir().glob("*.json"):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if root is None or row.get("root") == root:
            rows.append(row)
    return sorted(rows, key=lambda r: r.get("updated", ""), reverse=True)


def write_task(row: dict) -> None:
    path = tasks_dir() / f"{row['key']}.json"
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def fresh(row: dict, ttl_h: float) -> bool:
    try:
        age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(row["updated"])
    except (KeyError, ValueError):
        return False
    return age.total_seconds() <= ttl_h * 3600


def track(decision: dict, prompt: str, session: str | None, ttl_h: float) -> dict:
    """Open one task for a work order, or add a follow-up to the task this session already has in this repository."""
    root = decision["repository"]["root"]
    active = [t for t in read_tasks(root) if t.get("state") == "active" and fresh(t, ttl_h)]
    mine = next((t for t in active if session and t.get("session") == session), None)
    text = str(prompt).strip()[:2000]
    follow = mine and (CONTINUE.match(first_sentence(prompt)) or (decision["intent"] == "other" and len(text) < 200))
    if follow:
        mine["updates"] = [*(mine.get("updates") or []), {"at": now(), "text": text}][-20:]
        mine["updated"] = now()
        write_task(mine)
        return {"key": mine["key"], "state": "updated", "prompt": mine["prompt"], "updates": len(mine["updates"])}
    if decision["intent"] not in ("work", "setup", "review", "publish") or decision["questions"]:
        left = next((t for t in active if t is not mine), None) or mine
        return {"key": None, "state": "none", "unfinished": {"key": left["key"], "prompt": left["prompt"][:200]} if left else None}
    for old in active:
        if session and old.get("session") == session:
            old.update(state="superseded", updated=now())
            write_task(old)
    key = hashlib.sha256(f"{root}|{session}|{text}|{now()}".encode()).hexdigest()[:12]
    left = next((t for t in active if not session or t.get("session") != session), None)
    write_task({"key": key, "root": root, "folder": decision["folder"], "session": session, "intent": decision["intent"],
                "recipe": decision["recipe"], "owner": decision["owner"], "prompt": text, "updates": [], "state": "active",
                "created": now(), "updated": now()})
    return {"key": key, "state": "new", "prompt": text[:200],
            "unfinished": {"key": left["key"], "prompt": left["prompt"][:200]} if left else None}


def finish(key: str) -> bool:
    for row in read_tasks():
        if row.get("key") == key:
            row.update(state="done", updated=now())
            write_task(row)
            return True
    return False


# Decision


def decide(prompt: str, cwd: Path, client: str = "claude", session: str | None = None, permission_mode: str | None = None,
           recipes: dict | None = None, limits: dict | None = None, fingerprint: dict | None = None, save: bool = True) -> dict:
    """The whole decision for one request. `save` opens or updates the task. Everything else only reads."""
    if client not in CLIENTS:
        raise ValueError(f"unknown client {client!r}. Use one of: {', '.join(CLIENTS)}")
    fp = fingerprint or repo_fingerprint.fingerprint(Path(cwd))
    root = Path(fp["root"])
    recipes = recipes or load_recipes()
    limits = limits or owner_limits(root)
    intent, intent_why = classify(prompt)
    known = statuses()
    folder, folder_why, candidates = find_focus(fp, Path(cwd), prompt, intent, recipes.get("recipes") or [])
    signal_rows, commands, where = scope_signals(fp, folder)
    signals = {s["id"] for s in signal_rows}
    standard = fp.get("standard") or {}
    recipe, alternatives, recipe_why, _ = pick_recipe(intent, signals, prompt, recipes.get("recipes") or [],
                                                      profile=standard.get("profile"))
    questions = []
    if candidates and intent in ("work", "review", "publish"):
        questions.append("Which folder is this about: " + ", ".join(candidates) + "?")
    profile = standard.get("profile") or (recipe or {}).get("profile")
    profile_why = ("the standard's own repository, which follows the software profile" if standard.get("own_source") else
                   "declared in .standard.yml" if standard.get("profile") else
                   f"the recipe {recipe['id']} suggests it. The repository has no .standard.yml" if recipe and recipe.get("profile")
                   else "not declared and no recipe names one")
    names = list((recipe or {}).get("capabilities") or [])
    notes = [recipe["notes"]] if recipe and recipe.get("notes") else []
    stealth_recipe = next((r for r in recipes.get("recipes") or [] if r.get("id") == "external-web-audit-stealth"), None)
    stealth_words = words_in(prompt, (stealth_recipe or {}).get("words") or [])
    stealth_blocked = bool(stealth_words) and is_private_or_local_url(prompt)
    stealth_allowed = bool(recipe and recipe.get("id") == "external-web-audit-stealth")
    stealth_fallback = None
    if stealth_allowed:
        stealth_fallback = {"allowed": True, "reason": "authorized public external URL after standard Playwright block"}
    elif stealth_blocked:
        stealth_fallback = {"allowed": False, "reason": "blocked on localhost, file:// or private RFC 1918 network; use standard Playwright"}
        notes.append("browser-stealth is blocked on localhost, file:// and private RFC 1918 networks; use standard Playwright")
    steps = compose_steps(prompt, recipe, signals, recipes.get("recipes") or [])
    tier = standard.get("tier") or "standard"
    for extra in recipes.get("additions") or []:
        if extra.get("intents") and intent not in extra["intents"]:
            continue
        hit = words_in(prompt, extra.get("words") or [])
        if recipe and hit and extra["capability"] not in names:
            names.append(extra["capability"])
            notes.append(f"{extra['capability']} added: {extra['why']} (the request says {', '.join(hit)})")
    mcp_req = required_mcps(prompt, recipe, names, stealth_allowed)
    servers = mcp_servers(root, folder)
    chosen = [choose_provider(name, recipes["capabilities"][name], client, signals, servers, limits, known)
              for name in names if name in (recipes.get("capabilities") or {})]
    leaves = sorted({f"{c['provider']}: {c['leaves_machine']}" for c in chosen
                     if c["provider"] and c["leaves_machine"] not in ("nothing", None)})
    writes = intent in ("work", "setup")
    permission = {"work": "edits inside the repository. Pushing, merging and deploying follow the owner's rules",
                  "setup": "edits inside the repository. Moving or deleting files needs the owner's yes to the plan first",
                  "publish": "pushing, merging or deploying: the owner's configured permission decides, and the client may ask",
                  "review": "reads only", "query": "reads only", "other": "nothing asked",
                  "control": "changes only the plan control files: pause, resume, cancel or status",
                  "message": "sends one message to another session on this machine through the peerbox. It edits nothing"}[intent]
    merges = merge_setting()
    if merges == "when-green" and intent in ("work", "publish", "setup"):
        permission = (permission.replace("Pushing, merging and deploying follow the owner's rules",
                                         "Pushing follows the owner's rules. Deploying waits for the owner")
                      .replace("pushing, merging or deploying: the owner's configured permission decides, and the client may ask",
                               "pushing follows the owner's rules and deploying waits for the owner"))
        permission += (". Merging: the owner allows it once every check passed. Merge with `merge_when_green.py "
                       "<PR> --wait 1800`, never with gh pr merge")
    if intent == "work" and PUBLISH.search(first_sentence(prompt)):
        permission += ". The request also asks to publish: that part waits for the owner's configured permission"
    if not fp["standard"]["present"] and intent in ("work", "setup") and not standard.get("own_source"):
        notes.append("no .standard.yml in the repository: its rules are unknown, so check the README and local rules first")
    owner = limits.get("owner", "session") if intent == "work" and client == "claude" and not questions else "session"
    handoff = None
    if owner == "coordinator":
        script = HERE / "plan_autopilot.py"
        handoff = f'python "{script}" go --repo "{root}" --instruction "<the request>" --detach'
    decision = {
        "schema": SCHEMA, "at": now(), "client": client, "permission_mode": permission_mode,
        "intent": intent, "intent_why": intent_why,
        "repository": {"name": fp["name"], "root": str(root), "revision": fp.get("revision"), "standard": bool(standard.get("present"))},
        "folder": folder, "folder_why": folder_why, "profile": profile, "profile_why": profile_why,
        "experience": experience_for(prompt, root) if recipe and recipe.get("experience") and signals & {"web", "static-web"} else None,
        "signals": signal_rows, "recipe": recipe["id"] if recipe else None, "recipe_why": recipe_why, "tier": tier,
        "mcp_required": mcp_req, "steps": steps, "alternatives": alternatives,
        "capabilities": chosen,
        "verification": {"command": commands.get("test"), "where": where, "proof": (recipe or {}).get("proof"),
                         "install": commands.get("install") if commands.get("test") else None},
        "permission": permission, "writes": writes, "leaves_machine": leaves,
        "privacy": limits.get("privacy"), "cost_mode": limits.get("cost_mode"),
        "reused": ["the fingerprint saved for this commit"] if fp.get("cached") else [],
        "questions": questions, "notes": notes, "owner": owner, "handoff": handoff,
        "pinned_executor": pinned_executor(prompt, root, intent),
        "task": {"key": None, "state": "none"},
    }
    if stealth_fallback is not None:
        decision["stealth_fallback"] = stealth_fallback
    if save:
        decision["task"] = track(decision, prompt, session, float(limits.get("task_ttl_h", DEFAULTS["task_ttl_h"])))
        if decision["task"]["state"] == "updated":
            decision["notes"].append("a follow-up of the task this session already has here. No new task was opened")
    return decision


def light_capabilities() -> dict:
    """What the router may read at every prompt: the saved capabilities, else a quick look at the local servers only."""
    import orchestrate
    caps = orchestrate.cached_capabilities(max_age_s=86400)
    if caps:
        return caps
    conf = orchestrate.policy()["executors"]
    return {"opencode": {"path": shutil.which("opencode")}, "colibri": orchestrate.detect_colibri(conf["colibri"], timeout=1.0),
            "ollama": orchestrate.detect_ollama(conf["ollama"], timeout=1.0)}


def pinned_executor(prompt: str, root: Path, intent: str, caps: dict | None = None) -> dict | None:
    """The executor a work request names, the model it serves, its evidence and whether it may do the task."""
    match = EXECUTOR_NAME.search(first_sentence(prompt))
    if intent != "work" or not match:
        return None
    name = match.group(1).lower()
    try:
        import orchestrate
        decision = orchestrate.route("edit-small", root, caps=caps or light_capabilities(), pin=name)
    except Exception as error:  # noqa: BLE001 (the pin is reported as unknown, never replaced by another executor)
        return {"executor": name, "task": "edit-small", "model": None, "ok": False, "why": f"could not be checked: {error}"[:200],
                "evidence": None}
    ok = decision["executor"] == name
    why = decision["reasons"][0] if ok else "; ".join(item["why"] for item in decision["rejected"]) or decision["reasons"][-1]
    return {"executor": name, "task": "edit-small", "model": decision.get("model") or (decision.get("evidence") or {}).get("model"),
            "ok": ok, "why": why[:300], "evidence": (decision.get("evidence") or {}).get("text")}


def render(decision: dict, limit: int = DEFAULTS["max_context_chars"]) -> str:
    """The decision as short facts for the client. Facts only: the client decides what to do with them."""
    task = decision["task"]
    if task["state"] == "updated":
        return (f"standards router: follow-up of task {task['key']} in {decision['repository']['name']} "
                f"(\"{task['prompt'][:120]}\"). The task keeps its folder, recipe and verification.")
    if decision["intent"] == "control":
        return ("standards router: control request (" + decision["intent_why"] + "). Do not edit the repository. Find the plan with "
                "`python <standards>/scripts/execute.py status PLAN.json` and apply `pause`, `unpause` or `cancel --unit <id>`. "
                "For why a unit stopped, answer from `python <standards>/scripts/blockers.py why <plan_id>`: the exact action, "
                "the evidence, the work done and what unblocks it. If the cause was your own caution with no rule behind it, "
                "say so and resume the work. "
                "A pause or cancel the owner asked for stays after a restart. Answer in the owner's language.")
    if decision["intent"] == "message":
        return ("standards router: message request (" + decision["intent_why"] + "). Do not edit the repository. Send it with "
                f"`python \"{HERE / 'peerbox.py'}\" --as <your peerbox name> send <peer or @group> \"<text>\"`. "
                "A group is the folder name of the sessions in it, such as @opentutor. Add --task <key> when it is about a task. "
                "`peerbox.py --as <name> status <id>` shows whether it was delivered or acknowledged. "
                "An acknowledgement proves delivery, never that a change was made. Answer in the owner's language.")
    if decision["intent"] in ("query", "other"):
        return ""
    repo = decision["repository"]
    lines = [f"standards router: {decision['intent']} request ({decision['intent_why']}) for repository {repo['name']}, "
             f"folder {decision['folder']} ({decision['folder_why']}), revision {(repo['revision'] or 'none')[:7]}."]
    if decision["profile"]:
        exp = decision.get("experience") or {}
        lines.append(f"Profile {decision['profile']} ({decision['profile_why']})"
                     + (f", experience {exp['subprofile']} ({exp['why']})." if exp.get("subprofile") else "."))
    if decision["recipe"]:
        lines.append(f"Recipe {decision['recipe']}: {decision['recipe_why']}.")
    if decision.get("tier") and decision.get("tier") != "standard":
        lines.append(f"Tier: {decision['tier']}.")
    if decision.get("steps"):
        lines.append("Steps: " + " -> ".join(decision["steps"]) + ".")
    if decision.get("mcp_required"):
        lines.append("MCP required (on demand): " + ", ".join(decision["mcp_required"]) + ".")
    for item in decision["capabilities"]:
        if item["provider"]:
            lines.append(f"- {item['capability']}: {item['provider']} ({item['why']}).")
        else:
            lines.append(f"- {item['capability']}: none available here. {item['requirement'] or ''}".rstrip())
    check = decision["verification"]
    if check["command"] or check["proof"]:
        place = "at the repository root" if check["where"] == "." else f"in {check['where']}"
        setup = check.get("install")
        if setup:
            steps = setup if isinstance(setup, list) else [setup]
            lines.append("Before the tests, install: " + ", then ".join(f"`{step}`" for step in steps) + ".")
        lines.append("Verification: " + (f"`{check['command']}` {place}. " if check["command"] else "")
                     + (f"Done means: {check['proof']}." if check["proof"] else ""))
    # One path for every script named below: the plugin's path on Windows is long and the context has a fixed size.
    lines.append(f"Scripts of the standard: `{HERE}`. Run them with python.")
    lines.append(f"Permission: {decision['permission']}.")
    if decision["intent"] == "work" and decision["owner"] == "session" and decision["client"] == "claude":
        # The session does the work, so it runs parallel agents and local AI through the orchestrator right away.
        lines.append(
            "Auto-orchestrate immediately without asking (parallel agents and local AI end to end): "
            "run `orchestrate.py route --all --repo .` and `orchestrate.py parallel` first. "
            "Send independent parts to item-worker agents at once, each with isolation worktree, "
            f"up to {parallel_limit()}, "
            "parallel lookups to repo-scout, and every part that `orchestrate.py route --all --repo .` gives to "
            "OpenCode, Ollama or Colibri to parallel delegate-runner or `orchestrate.py delegate`. "
            "Close with tests and local `review.py`, and send a failed check to ci-fixer."
            + "".join(f" {line}" for line in fitting_agents(decision))
            + " Queue Antigravity tasks automatically without asking with handoff.py add (never run agy)."
        )
    elif decision["intent"] == "work" and decision["owner"] == "session" and decision["client"] == "antigravity":
        lines.append(
            "Auto-orchestrate immediately without asking (parallel agents and local AI end to end): "
            "run `orchestrate.py route --all --repo .` and `orchestrate.py parallel` first. "
            "Send independent parts to item-worker subagents with workspace share, "
            f"up to {parallel_limit()}, "
            "parallel lookups to repo-scout, and every part that `orchestrate.py route --all --repo .` gives to "
            "OpenCode, Ollama or Colibri to parallel delegate-runner or `orchestrate.py delegate`. "
            "Close with tests and local `review.py`, and send a failed check to ci-fixer. "
            "Use /swarm when a literal model id is needed."
            + "".join(f" {line}" for line in fitting_agents(decision))
        )
    elif decision["intent"] == "setup" and decision["owner"] == "session" and decision["client"] in ("claude", "antigravity"):
        lines.append(
            "Auto-orchestrate immediately without asking: run parallel repo-scout lookups, standard-runner checks, "
            "and local AI via `orchestrate.py route --all --repo .` and `delegate-runner` for eligible parts."
        )
    elif decision["intent"] == "review" and decision["client"] in ("claude", "antigravity"):
        lines.append(
            "Auto-orchestrate immediately without asking: run parallel read-only repo-scout lookups and local "
            "cross-model review (`review.py` or `orchestrate.py delegate ollama`) from start to finish."
        )
    pin = decision.get("pinned_executor")
    if pin:
        lines.append(f"The request asks for {pin['executor']}: model {pin['model'] or 'unknown'}, bench evidence "
                     f"{pin['evidence'] or 'not read'}. " + (f"It may do {pin['task']}: {pin['why']}." if pin["ok"] else
                     f"Blocked for {pin['task']}: {pin['why']}. Say so and use no other executor in its place."))
    if decision["leaves_machine"]:
        lines.append("Leaves the machine: " + "; ".join(decision["leaves_machine"]) + ".")
    for note in decision["notes"]:
        lines.append("Note: " + note + ".")
    for question in decision["questions"]:
        lines.append("Open question before any edit: " + question)
    if decision["owner"] == "coordinator":
        lines.append(
            f"Owner of this task: the standards coordinator, so the session edits no file. "
            f"Execute immediately without asking (parallel local and free agents end to end): {decision['handoff']}"
        )
    if task.get("key"):
        lines.append(f"Task {task['key']} opened. `router.py done {task['key']}` closes it.")
    if task.get("unfinished"):
        lines.append(f"Unfinished task {task['unfinished']['key']} in this repository: \"{task['unfinished']['prompt'][:120]}\".")
    return shorten(lines, limit)


def shorten(lines: list[str], limit: int) -> str:
    """Fit the limit. Notes go first, then lines from the end, and the line that closes the task always stays."""
    if len("\n".join(lines)) <= limit:
        return "\n".join(lines)
    keep = [line for line in lines if line.startswith(("Task ", "Unfinished task "))]
    body = [line for line in lines if line not in keep]
    mark = "(shortened)"
    while len("\n".join([*body, mark, *keep])) > limit and any(line.startswith("Note: ") for line in body):
        body.remove(next(line for line in reversed(body) if line.startswith("Note: ")))
    room = limit - len("\n".join([mark, *keep])) - 1
    text = "\n".join(body)
    if len(text) > room:
        text = text[:max(room, 0)].rsplit("\n", 1)[0]
    return "\n".join([text, mark, *keep]) if keep else f"{text}\n{mark}"


def check(recipes: dict | None = None) -> list[str]:
    """Problems in settings/recipes.yml: a recipe that names no known capability, a provider with no status source."""
    recipes = recipes or load_recipes()
    known = statuses()
    capabilities = recipes.get("capabilities") or {}
    problems = []
    ids = [r.get("id") for r in recipes.get("recipes") or []]
    problems += [f"recipe id {i} is listed twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for recipe in recipes.get("recipes") or []:
        problems += [f"recipe {recipe.get('id')}: unknown capability {c}" for c in recipe.get("capabilities") or []
                     if c not in capabilities]
        problems += [f"recipe {recipe.get('id')}: unknown intent {i}" for i in recipe.get("intents") or [] if i not in INTENTS]
        if not recipe.get("proof"):
            problems.append(f"recipe {recipe.get('id')}: no proof of done")
    for extra in recipes.get("additions") or []:
        if extra.get("capability") not in capabilities:
            problems.append(f"addition: unknown capability {extra.get('capability')}")
        problems += [f"addition {extra.get('capability')}: unknown intent {i}" for i in extra.get("intents") or [] if i not in INTENTS]
    for name, capability in capabilities.items():
        for provider in capability.get("providers") or []:
            where = f"{name}/{provider.get('id')}"
            if provider.get("radar") and "radar:" + provider["radar"] not in known:
                problems.append(f"{where}: radar entry {provider['radar']!r} does not exist")
            if provider.get("mcp") and "mcp:" + provider["mcp"] not in known:
                problems.append(f"{where}: MCP server {provider['mcp']!r} is not in settings/mcp/catalog.yml")
            if not (provider.get("radar") or provider.get("mcp") or provider.get("status") in ("adopt", "trial", "assess", "hold")):
                problems.append(f"{where}: no status and no radar or MCP entry to read it from")
            if set(provider.get("clients") or []) - set(CLIENTS) or not provider.get("clients"):
                problems.append(f"{where}: clients must be a list of {', '.join(CLIENTS)}")
            if provider.get("runs") not in ("client", "local", "remote", "plugin"):
                problems.append(f"{where}: runs must be client, local, remote or plugin")
            if provider.get("runs") == "remote" and provider.get("leaves_machine") in (None, "nothing"):
                problems.append(f"{where}: a remote provider must say what leaves the machine")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    route = sub.add_parser("route")
    route.add_argument("request")
    route.add_argument("--cwd", default=".")
    route.add_argument("--client", choices=CLIENTS, default="claude")
    route.add_argument("--json", action="store_true")
    route.add_argument("--dry", action="store_true", help="decide without opening or updating a task")
    listed = sub.add_parser("tasks")
    listed.add_argument("--cwd", default=".")
    done = sub.add_parser("done")
    done.add_argument("key")
    sub.add_parser("check")
    args = parser.parse_args(argv)
    if args.command == "check":
        problems = check()
        print("\n".join(problems) or "recipes are consistent")
        return 1 if problems else 0
    if args.command == "done":
        print("closed" if finish(args.key) else "no task with that key")
        return 0
    if args.command == "tasks":
        root = repo_fingerprint.fingerprint(Path(args.cwd))["root"]
        print(json.dumps([{k: t.get(k) for k in ("key", "state", "intent", "recipe", "folder", "prompt", "updated")}
                          for t in read_tasks(root)], indent=2, ensure_ascii=False))
        return 0
    decision = decide(args.request, Path(args.cwd), args.client, save=not args.dry)
    print(json.dumps(decision, indent=2, ensure_ascii=False) if args.json else (render(decision) or
          f"{decision['intent']} request ({decision['intent_why']}): no task, the answer is an explanation."))
    return 0


if __name__ == "__main__":
    import console
    console.safe_output()
    sys.exit(main())
