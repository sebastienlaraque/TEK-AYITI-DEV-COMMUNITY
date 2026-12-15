"""Import d'un dossier d'exercices venant du PC ou du téléphone (fichiers ou archive .zip).

Rien n'est imposé au professeur : la structure est DÉTECTÉE.
  - un « dossier d'exercice » est un dossier qui contient des fichiers de test (test_*.py, *_test.py, ou tests/…) ;
  - les dossiers au-dessus deviennent des dossiers de l'application (cours › chapitre › …) ;
  - titre, description, consigne : README.md / enonce.md / consigne.txt… (premier titre, premier paragraphe, texte) ;
  - difficulté, tentatives : « Difficulté : moyen », « Tentatives : 5 », front matter, ou exercise.json / meta.yaml ;
  - fichier de l'étudiant : déduit des imports des tests (from calculator import … -> calculator.py) ;
  - tests cachés : chemin ou nom contenant hidden / cache / caché / secret / prive ;
  - solution : solution.py, corrige.py, <module>_solution.py, solution/<module>.py… (jamais montrée aux étudiants) ;
  - code de départ : starter.py / squelette.py, ou <module>.py s'il ne contient que des fonctions vides ;
    sinon il est GÉNÉRÉ depuis la solution (vrais noms et docstrings, corps vides), ou à défaut depuis les tests.
"""
import ast
import base64
import io
import json
import posixpath
import re
import unicodedata
import zipfile
import zlib

from . import testtools

TEXT_EXT = {".py", ".md", ".markdown", ".txt", ".json", ".yaml", ".yml", ".rst"}
SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "env", "node_modules", ".idea", ".vscode", "__macosx", ".ipynb_checkpoints"}
MAX_FILES = 600
MAX_TOTAL = 8 * 1024 * 1024
MAX_FILE = 300 * 1024

TEST_CONTAINERS = {"tests", "test", "testes", "public", "publics", "publiques", "hidden", "cache", "caches", "secret",
                   "secrets", "prive", "prives", "private", "evaluation", "eval"}
HIDDEN_WORDS = ("hidden", "cache", "secret", "prive", "private", "evaluation", "eval_", "note")
README_NAMES = ("readme", "enonce", "consigne", "consignes", "sujet", "instructions", "exercice", "exercise", "description")
META_NAMES = ("exercise.json", "exercice.json", "meta.json", "exercise.yaml", "exercise.yml", "exercice.yaml",
              "exercice.yml", "meta.yaml", "meta.yml")
STARTER_NAMES = ("starter", "depart", "squelette", "template", "base", "code_de_base", "code_depart")
SOLUTION_WORDS = ("solution", "solutions", "corrige", "correction", "reference", "ref")
DIFF_WORDS = {"facile": "easy", "easy": "easy", "debutant": "easy", "moyen": "medium", "moyenne": "medium",
              "medium": "medium", "intermediaire": "medium", "difficile": "hard", "hard": "hard", "avance": "hard", "expert": "hard"}


class ImportErrorUser(ValueError):
    """Erreur affichable au professeur."""


def _plain(s: str) -> str:
    """Minuscules sans accents (pour comparer des noms de fichiers ou des mots-clés)."""
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------ lecture des fichiers
def collect(files: list[dict] | None = None, zip_base64: str | None = None) -> dict[str, str]:
    """Normalise l'entrée en {chemin relatif « a/b/c.py »: contenu texte}. Ignore binaires, caches, fichiers cachés."""
    raw: list[tuple[str, bytes | str]] = []
    if zip_base64:
        try:
            data = base64.b64decode(zip_base64.split(",", 1)[-1], validate=False)
            zf = zipfile.ZipFile(io.BytesIO(data))
        except (ValueError, zipfile.BadZipFile) as e:
            raise ImportErrorUser("L'archive .zip est illisible.") from e
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if sum(i.file_size for i in infos) > MAX_TOTAL * 4:
            raise ImportErrorUser("L'archive est trop volumineuse (32 Mo décompressés maximum).")
        try:
            for i in infos:
                if i.file_size <= MAX_FILE and posixpath.splitext(i.filename)[1].lower() in TEXT_EXT:
                    raw.append((i.filename, zf.read(i)))
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, ValueError, zlib.error) as e:
            # archive chiffrée, abîmée ou compression non gérée : message clair plutôt qu'une erreur serveur
            raise ImportErrorUser("L'archive .zip est illisible (chiffrée, abîmée ou format non géré).") from e
    for f in files or []:
        raw.append((str(f.get("path", "")), f.get("content", "")))

    out: dict[str, str] = {}
    total = 0
    for path, content in raw:
        path = path.replace("\\", "/").lstrip("/")
        parts = [p for p in path.split("/") if p not in ("", ".")]
        if not parts or ".." in parts or any(p.lower() in SKIP_DIRS or p.startswith(".") for p in parts):
            continue
        if posixpath.splitext(parts[-1])[1].lower() not in TEXT_EXT:
            continue
        if isinstance(content, bytes):
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("latin-1")
        else:
            text = content
        if len(text) > MAX_FILE:
            continue
        total += len(text)
        out["/".join(parts)] = text.replace("\r\n", "\n")
        if len(out) > MAX_FILES or total > MAX_TOTAL:
            raise ImportErrorUser(f"Dossier trop volumineux : {MAX_FILES} fichiers texte et 8 Mo maximum.")
    if not out:
        raise ImportErrorUser("Aucun fichier exploitable (.py, .md, .txt, .json, .yaml) n'a été trouvé.")
    return out


# ------------------------------------------------------------------ code de base depuis une solution
def _trivial_body(body: list[ast.stmt]) -> bool:
    stmts = [s for s in body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                                      and isinstance(s.value.value, str))]
    if not stmts:
        return True
    for s in stmts:
        if isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is Ellipsis):
            continue
        if isinstance(s, ast.Raise) and "NotImplemented" in ast.unparse(s):
            continue
        if isinstance(s, ast.Return) and (s.value is None or (isinstance(s.value, ast.Constant) and s.value.value is None)):
            continue
        return False
    return True


def is_skeleton(code: str) -> bool:
    """Vrai si toutes les fonctions sont vides (pass, ..., raise NotImplementedError) : c'est un code de départ."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return bool(funcs) and all(_trivial_body(f.body) for f in funcs)


def _skeleton_func(f: ast.FunctionDef | ast.AsyncFunctionDef, indent: str) -> str:
    kw = "async def" if isinstance(f, ast.AsyncFunctionDef) else "def"
    ret = f" -> {ast.unparse(f.returns)}" if f.returns else ""
    out = [f"{indent}{kw} {f.name}({ast.unparse(f.args)}){ret}:"]
    doc = ast.get_docstring(f, clean=False)
    if doc:
        out.append(f'{indent}    """{doc.strip()}"""')
    out += [f"{indent}    # TODO : écris ton code ici", f"{indent}    pass", ""]
    return "\n".join(out)


def skeleton_from_solution(code: str) -> str:
    """Code de base pour l'étudiant à partir de la solution du professeur : imports, classes et fonctions avec leurs
    vrais noms, paramètres et docstrings, corps vides. Aucune ligne de la solution n'est conservée."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ""
    parts: list[str] = []
    doc = ast.get_docstring(tree, clean=False)
    if doc:
        parts.append(f'"""{doc.strip()}"""\n')
    imports = [ast.unparse(n) for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    if imports:
        parts.append("\n".join(imports) + "\n")
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            parts.append("\n" + _skeleton_func(n, ""))
        elif isinstance(n, ast.ClassDef):
            bases = f"({', '.join(ast.unparse(b) for b in n.bases)})" if n.bases else ""
            lines = [f"\nclass {n.name}{bases}:"]
            cdoc = ast.get_docstring(n, clean=False)
            if cdoc:
                lines.append(f'    """{cdoc.strip()}"""\n')
            methods = [m for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            lines += [_skeleton_func(m, "    ") for m in methods] or ["    pass\n"]
            parts.append("\n".join(lines))
    body = "\n".join(parts).strip()
    if not body or not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for n in tree.body):
        return ""
    return body + "\n"


# ------------------------------------------------------------------ lecture de l'énoncé et des métadonnées
def _parse_simple_yaml(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*([A-Za-z_éèàçÉ][\w éèàç-]*?)\s*:\s*(.+?)\s*$", line)
        if m and not line.startswith((" ", "\t")):
            out[_plain(m.group(1)).replace(" ", "_")] = m.group(2).strip().strip("'\"")
    return out


def _meta(files: dict[str, str], d: str) -> dict:
    for name in META_NAMES:
        p = posixpath.join(d, name) if d else name
        if p in files:
            try:
                data = json.loads(files[p]) if name.endswith(".json") else _parse_simple_yaml(files[p])
                if isinstance(data, dict):
                    return {_plain(str(k)).replace(" ", "_"): v for k, v in data.items()}
            except ValueError:
                pass
    return {}


def _readme(files: dict[str, str], d: str) -> tuple[str, str] | None:
    cands = [p for p in files if posixpath.dirname(p) == d and posixpath.splitext(p)[1].lower() in (".md", ".markdown", ".txt", ".rst")]
    def rank(p):
        base = _plain(posixpath.splitext(posixpath.basename(p))[0])
        for i, n in enumerate(README_NAMES):
            if base == n or base.startswith(n):
                return i
        return 50 if p.lower().endswith((".md", ".markdown")) else 99
    cands.sort(key=rank)
    if cands and rank(cands[0]) < 99:
        return cands[0], files[cands[0]]
    return None


def _strip_md(s: str) -> str:
    s = re.sub(r"`{1,3}([^`]*)`{1,3}", r"\1", s)
    s = re.sub(r"\*\*|__|\*|_(?=\w)|(?<=\w)_", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_statement(text: str) -> dict:
    """Titre, description courte, consigne, difficulté, tentatives depuis un énoncé Markdown ou texte."""
    meta = {}
    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)  # front matter
    if fm:
        meta = _parse_simple_yaml(fm.group(1))
        text = text[fm.end():]
    lines = text.strip("\n").splitlines()
    title, start = None, 0
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        m = re.match(r"^\s{0,3}#{1,3}\s+(.+?)\s*#*\s*$", line)
        if m:
            title, start = _strip_md(m.group(1)), i + 1
        elif len(line.strip()) <= 100 and (i + 1 >= len(lines) or not lines[i + 1].strip() or re.match(r"^[=-]{3,}$", lines[i + 1].strip())):
            title, start = _strip_md(line.strip()), i + 1
            if i + 1 < len(lines) and re.match(r"^[=-]{3,}$", lines[i + 1].strip()):
                start += 1
        break
    body = "\n".join(lines[start:]).strip()
    para = ""
    for block in re.split(r"\n\s*\n", body):
        b = block.strip()
        if b and not b.startswith(("#", "```", "|", "-", "*", ">")) and not re.match(r"^\s*(difficult|niveau|tentative)", _plain(b)):
            para = _strip_md(b)
            break
    plain = _plain(text)
    diff = None
    m = re.search(r"(difficulte|niveau|difficulty|level)\s*[:=]\s*\**\s*([a-z]+)", plain)
    if m and m.group(2) in DIFF_WORDS:
        diff = DIFF_WORDS[m.group(2)]
    att = None
    m = re.search(r"(tentatives?|essais? notes?|attempts?)\s*(max(imum)?|maximales?)?\s*[:=]\s*\**\s*(\d{1,3})", plain)
    if m:
        att = int(m.group(4))
    return {"meta": meta, "title": title, "description": para[:300], "instructions": body[:20000],
            "difficulty": diff, "max_attempts": att}


def _humanize(name: str) -> str:
    name = re.sub(r"^\s*(ex(ercice|ercise)?|tp|td)?[\s_\-.]*\d+[\s_\-.)]*", "", name, flags=re.I) or name
    name = re.sub(r"[_\-]+", " ", posixpath.splitext(name)[0]).strip()
    return (name[:1].upper() + name[1:])[:200] if name else "Exercice importé"


# ------------------------------------------------------------------ détection des exercices
def _is_test_path(p: str) -> bool:
    base = posixpath.basename(p).lower()
    if not base.endswith(".py"):
        return False
    if re.match(r"^tests?_.+\.py$", base) or base.endswith("_test.py") or base.endswith("_tests.py"):
        return True
    dirs = [_plain(x) for x in p.split("/")[:-1]]
    return bool(dirs) and dirs[-1] in {"tests", "test", "testes"} and base not in ("__init__.py", "conftest.py")


def _exercise_dir(test_path: str) -> str:
    d = posixpath.dirname(test_path)
    while d and _plain(posixpath.basename(d)) in TEST_CONTAINERS:
        d = posixpath.dirname(d)
    return d


def _hidden(path: str, ex_dir: str) -> bool:
    rel = _plain(path[len(ex_dir):] if ex_dir else path)
    return any(w in rel for w in HIDDEN_WORDS)


def _is_solution_name(p: str, module: str) -> bool:
    base = _plain(posixpath.splitext(posixpath.basename(p))[0])
    dirs = [_plain(x) for x in p.split("/")[:-1]]
    if dirs and dirs[-1] in SOLUTION_WORDS:
        return True
    return base in SOLUTION_WORDS or any(base in (f"{module}_{w}", f"{w}_{module}") for w in SOLUTION_WORDS)


def build_plan(files: dict[str, str]) -> dict:
    tests_by_key: dict[tuple[str, str], list[tuple[str, testtools.Analysis]]] = {}
    warnings: list[str] = []
    for p in sorted(files):
        if not _is_test_path(p):
            continue
        a = testtools.analyze(files[p])
        if a["errors"] and not a.get("test_count"):
            if _plain(posixpath.basename(p)).startswith("test"):
                warnings.append(f"{p} : ignoré ({a['errors'][0]})")
            continue
        d = _exercise_dir(p)
        module = (a.get("student_filename") or "").removesuffix(".py")
        tests_by_key.setdefault((d, module), []).append((p, a))

    # un test sans import détecté rejoint l'exercice du même dossier
    for (d, module) in [k for k in tests_by_key if not k[1]]:
        others = [k for k in tests_by_key if k[0] == d and k[1]]
        if len(others) == 1:
            tests_by_key[others[0]] += tests_by_key.pop((d, module))

    exercises = []
    dirs_count: dict[str, int] = {}
    for (d, _m) in tests_by_key:
        dirs_count[d] = dirs_count.get(d, 0) + 1
    for (d, module), tests in sorted(tests_by_key.items()):
        ex_warn: list[str] = []
        module = module or "solution"
        filename = f"{module}.py"
        meta = _meta(files, d)
        rd = _readme(files, d)
        st = parse_statement(rd[1]) if rd else {"meta": {}, "title": None, "description": "", "instructions": "", "difficulty": None, "max_attempts": None}
        meta = {**st["meta"], **meta}
        dir_name = posixpath.basename(d) if d else ""
        several = dirs_count[d] > 1
        title = str(meta.get("title") or meta.get("titre") or (None if several else st["title"]) or
                    _humanize(module if several or not dir_name else dir_name))[:200]
        if len(title) < 3:
            title = f"Exercice {title}".strip()
        diff = DIFF_WORDS.get(_plain(str(meta.get("difficulty") or meta.get("difficulte") or meta.get("niveau") or "")), None) \
            or st["difficulty"] or next((v for k, v in DIFF_WORDS.items() if k in _plain(dir_name).split("_")), None) or "easy"
        try:
            att = int(meta.get("max_attempts") or meta.get("tentatives") or st["max_attempts"] or 3)
        except (TypeError, ValueError):
            att = 3
        att = min(max(att, 1), 100)

        # fichiers Python de l'exercice (hors tests)
        test_paths = {p for p, _ in tests}
        local_py = [p for p in files if p.endswith(".py") and p not in test_paths and (posixpath.dirname(p) == d or
                    posixpath.dirname(p).startswith(d + "/") if d else True) and not _is_test_path(p)
                    and posixpath.basename(p) not in ("__init__.py", "conftest.py")]
        if not d:
            local_py = [p for p in local_py if "/" not in p or _plain(p.split("/")[0]) in SOLUTION_WORDS]
        solution = next((p for p in local_py if _is_solution_name(p, module)), None)
        starter_path = next((p for p in local_py if _plain(posixpath.splitext(posixpath.basename(p))[0]) in STARTER_NAMES), None)
        module_file = next((p for p in local_py if posixpath.basename(p) == filename and p != solution
                            and posixpath.dirname(p) == d), None)
        starter, starter_source = "", None
        if starter_path:
            starter, starter_source = files[starter_path], f"fichier {posixpath.basename(starter_path)}"
        elif module_file and is_skeleton(files[module_file]):
            starter, starter_source = files[module_file], f"fichier {filename}"
        elif module_file and not solution:
            solution = module_file
            ex_warn.append(f"{filename} contient du code complet : il est utilisé comme solution (jamais montrée aux étudiants).")
        solution_code = files[solution] if solution else ""
        if not starter and solution_code:
            starter, starter_source = skeleton_from_solution(solution_code), "généré depuis la solution"
        if not starter:
            starter = testtools.generate_starter([files[p] for p, _ in tests], module)
            starter_source = "généré depuis les tests"
        if testtools.validate_starter(starter):
            ex_warn.append("Le code de départ trouvé est invalide : il sera régénéré depuis les tests.")
            starter, starter_source = "", "généré depuis les tests"

        test_rows = []
        for p, a in tests:
            hidden = _hidden(p, d)
            test_rows.append({"path": p, "name": posixpath.splitext(posixpath.basename(p))[0][:100],
                              "visibility": "hidden" if hidden else "public", "weight": 2 if hidden else 1,
                              "format": a.get("format"), "test_count": a.get("test_count", 0), "content": files[p]})
        if all(t["visibility"] == "hidden" for t in test_rows):
            ex_warn.append("Tous les tests sont cachés : les étudiants ne verront que le nombre de tests réussis.")
        folder_parts = d.split("/")[:-1] if d else []
        if not st["instructions"]:
            ex_warn.append("Aucun énoncé trouvé (README.md, enonce.md, consigne.txt…) : consigne vide.")
        exercises.append({
            "key": f"{d}#{module}", "path": d or ".", "folder_path": folder_parts, "title": title,
            "short_description": str(meta.get("description") or st["description"])[:300],
            "instructions": str(meta.get("instructions") or meta.get("consigne") or st["instructions"])[:20000],
            "difficulty": diff, "max_attempts": att, "student_filename": filename,
            "starter_code": starter, "starter_source": starter_source,
            "solution_code": solution_code, "solution_file": solution,
            "statement_file": rd[0] if rd else None, "tests": test_rows, "warnings": ex_warn,
        })
    if not exercises:
        raise ImportErrorUser("Aucun exercice détecté : chaque exercice doit contenir au moins un fichier de test "
                              "(test_*.py, *_test.py ou un dossier tests/).")
    folder_paths: list[list[str]] = [d.split("/")[:-1] if d else [] for (d, _m) in sorted(tests_by_key)]
    folders = sorted({"/".join(fp[:i + 1]) for fp in folder_paths for i in range(len(fp))})
    return {"exercises": exercises, "folders": folders, "warnings": warnings, "files_read": len(files)}
