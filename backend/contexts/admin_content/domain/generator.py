"""Génération automatique d'un exercice à partir d'UN fichier de test Python (pytest, unittest ou assert simples).

Tout est DÉDUIT du test (aucune exigence inventée) : fonctions et classes appelées, nombre et type des paramètres,
valeurs attendues, cas limites, erreurs attendues. On produit :
  - un titre court (3 à 8 mots) ;
  - une description de 2 à 4 phrases (ce qu'il faut réaliser, jamais la méthode) ;
  - des consignes numérotées (fichier, signatures, types, retour, exemples, cas limites, erreurs) ;
  - un code de départ exécutable (signatures, docstrings, TODO) qui ne contient pas la solution.
Si le test est vide, ambigu ou incomplet, l'exercice est marqué « à vérifier » avec les raisons.
Pour un fichier de tests CACHÉS, les valeurs testées ne sont jamais recopiées dans les textes visibles des étudiants.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from . import testtools

GENERATOR_VERSION = "2"  # à incrémenter si les règles changent : invalide le cache des générations

# ------------------------------------------------------------------ vocabulaire (identifiants anglais ou français)
VERBS = {
    "calculate": "Calculer", "calc": "Calculer", "compute": "Calculer", "calculer": "Calculer",
    "count": "Compter", "compter": "Compter", "find": "Trouver", "trouver": "Trouver", "search": "Chercher",
    "chercher": "Chercher", "sort": "Trier", "trier": "Trier", "reverse": "Inverser", "inverser": "Inverser",
    "get": "Obtenir", "obtenir": "Obtenir", "convert": "Convertir", "convertir": "Convertir", "to": "Convertir en",
    "check": "Vérifier", "verifier": "Vérifier", "filter": "Filtrer", "filtrer": "Filtrer", "remove": "Supprimer",
    "supprimer": "Supprimer", "add": "Ajouter", "ajouter": "Ajouter", "merge": "Fusionner", "fusionner": "Fusionner",
    "split": "Découper", "decouper": "Découper", "format": "Formater", "formater": "Formater", "parse": "Analyser",
    "analyser": "Analyser", "validate": "Valider", "valider": "Valider", "build": "Construire", "construire": "Construire",
    "make": "Construire", "create": "Créer", "creer": "Créer", "encode": "Encoder", "decode": "Décoder",
    "clean": "Nettoyer", "nettoyer": "Nettoyer", "generate": "Générer", "generer": "Générer", "list": "Lister",
    "lister": "Lister", "group": "Regrouper", "regrouper": "Regrouper", "flatten": "Aplatir", "aplatir": "Aplatir",
    "capitalize": "Mettre en majuscule", "join": "Assembler", "rotate": "Faire tourner", "swap": "Échanger",
    "echanger": "Échanger", "update": "Mettre à jour", "apply": "Appliquer", "appliquer": "Appliquer",
}
NOUNS = {  # mot -> (forme française, article)
    "average": ("moyenne", "la"), "mean": ("moyenne", "la"), "moyenne": ("moyenne", "la"),
    "sum": ("somme", "la"), "somme": ("somme", "la"), "total": ("total", "le"), "max": ("maximum", "le"),
    "maximum": ("maximum", "le"), "min": ("minimum", "le"), "minimum": ("minimum", "le"),
    "factorial": ("factorielle", "la"), "factorielle": ("factorielle", "la"), "fibonacci": ("suite de Fibonacci", "la"),
    "median": ("médiane", "la"), "mediane": ("médiane", "la"), "length": ("longueur", "la"), "longueur": ("longueur", "la"),
    "price": ("prix", "le"), "prix": ("prix", "le"), "area": ("aire", "l'"), "aire": ("aire", "l'"),
    "perimeter": ("périmètre", "le"), "perimetre": ("périmètre", "le"), "volume": ("volume", "le"),
    "vowels": ("voyelles", "les"), "voyelles": ("voyelles", "les"), "words": ("mots", "les"), "mots": ("mots", "les"),
    "word": ("mot", "le"), "mot": ("mot", "le"), "letters": ("lettres", "les"), "lettres": ("lettres", "les"),
    "digits": ("chiffres", "les"), "chiffres": ("chiffres", "les"), "duplicates": ("doublons", "les"),
    "doublons": ("doublons", "les"), "occurrences": ("occurrences", "les"), "grade": ("note", "la"),
    "note": ("note", "la"), "notes": ("notes", "les"), "score": ("score", "le"), "temperature": ("température", "la"),
    "celsius": ("Celsius", ""), "fahrenheit": ("Fahrenheit", ""), "discount": ("remise", "la"), "remise": ("remise", "la"),
    "tax": ("taxe", "la"), "taxe": ("taxe", "la"), "gcd": ("PGCD", "le"), "pgcd": ("PGCD", "le"),
    "lcm": ("PPCM", "le"), "ppcm": ("PPCM", "le"), "power": ("puissance", "la"), "puissance": ("puissance", "la"),
    "string": ("chaîne", "la"), "chaine": ("chaîne", "la"), "list": ("liste", "la"), "liste": ("liste", "la"),
    "largest": ("plus grand élément", "le"), "biggest": ("plus grand élément", "le"), "greatest": ("plus grand élément", "le"),
    "smallest": ("plus petit élément", "le"), "lowest": ("plus petit élément", "le"),
    "number": ("nombre", "le"), "nombre": ("nombre", "le"), "numbers": ("nombres", "les"), "nombres": ("nombres", "les"),
}
ADJECTIVES = {  # pour « Vérifier si … est … »
    "even": "pair", "pair": "pair", "odd": "impair", "impair": "impair", "prime": "premier", "premier": "premier",
    "palindrome": "un palindrome", "empty": "vide", "vide": "vide", "valid": "valide", "valide": "valide",
    "sorted": "trié", "trie": "trié", "positive": "positif", "positif": "positif", "negative": "négatif",
    "negatif": "négatif", "leap": "bissextile", "bissextile": "bissextile", "anagram": "une anagramme",
    "anagramme": "une anagramme", "vowel": "une voyelle", "voyelle": "une voyelle", "upper": "en majuscules",
    "majuscule": "en majuscules", "majuscules": "en majuscules", "lower": "en minuscules", "minuscule": "en minuscules",
}
BOOL_PREFIX = {"is", "est", "has", "a", "can", "peut", "contains", "contient"}
STOP = {"de", "du", "des", "la", "le", "les", "of", "the", "a", "an", "un", "une", "en", "et", "and", "with", "avec"}
PYTEST_RAISES = {"raises"}


# ------------------------------------------------------------------ structures
@dataclass
class Case:
    args: list[ast.expr]
    kwargs: dict[str, ast.expr]
    kind: str  # "equal", "approx", "true", "false", "none", "notnone", "compare", "in", "type", "raises", "call"
    expected: ast.expr | None = None
    op: str = ""
    exc: str = ""
    message: str = ""


@dataclass
class Target:
    name: str
    is_class: bool = False
    cases: list[Case] = field(default_factory=list)  # appels directs (fonction) ou constructeur (classe)
    methods: dict[str, list[Case]] = field(default_factory=dict)
    attributes: dict[str, list[Case]] = field(default_factory=dict)


@dataclass
class Generated:
    title: str
    description: str
    instructions: str
    starter_code: str
    student_filename: str
    test_format: str | None
    test_count: int
    review_reasons: list[str]
    targets: list[str]

    @property
    def needs_review(self) -> bool:
        return bool(self.review_reasons)

    def as_dict(self) -> dict[str, object]:
        return {"title": self.title, "description": self.description, "instructions": self.instructions,
                "starter_code": self.starter_code, "student_filename": self.student_filename,
                "test_format": self.test_format, "test_count": self.test_count,
                "review_reasons": self.review_reasons, "needs_review": self.needs_review, "targets": self.targets}


# ------------------------------------------------------------------ lecture des tests
def _call_name(call: ast.Call) -> str:
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return ""


class _Collector:
    """Parcourt le fichier de test et rattache chaque appel du code étudiant à ce qui est attendu."""

    def __init__(self, tree: ast.Module, student_names: set[str], module_alias: str | None):
        self.tree = tree
        self.names = student_names          # noms importés depuis le module étudiant
        self.module_alias = module_alias    # « import exercice » -> exercice.f(...)
        self.targets: dict[str, Target] = {}
        self.order: list[str] = []

    # -- cibles
    def _target(self, name: str, is_class: bool = False) -> Target:
        if name not in self.targets:
            self.targets[name] = Target(name=name, is_class=is_class)
            self.order.append(name)
        if is_class:
            self.targets[name].is_class = True
        return self.targets[name]

    def _student_callee(self, node: ast.expr) -> str | None:
        """Nom de la fonction/classe étudiante appelée par ce Call, sinon None."""
        if not isinstance(node, ast.Call):
            return None
        f = node.func
        if isinstance(f, ast.Name) and f.id in self.names:
            return f.id
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == self.module_alias:
            return f.attr
        return None

    # -- parcours
    def run(self) -> None:
        for node in self.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._function(node)
            elif isinstance(node, ast.ClassDef):
                for m in node.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("setUp"):
                        self._function(m, setup=self._setup_env(node))
            else:
                self._stmts([node], {}, {})

    def _setup_env(self, cls: ast.ClassDef) -> dict[str, str]:
        """self.x = Classe(...) dans setUp : l'instance est connue des méthodes de test."""
        inst: dict[str, str] = {}
        for m in cls.body:
            if isinstance(m, ast.FunctionDef) and m.name in ("setUp", "setup_method"):
                for st in ast.walk(m):
                    if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Attribute):
                        callee = self._student_callee(st.value)
                        if callee and callee[:1].isupper():
                            inst[f"self.{st.targets[0].attr}"] = callee
                            assert isinstance(st.value, ast.Call)
                            self._target(callee, True).cases.append(Case(list(st.value.args), _kw(st.value), "call"))
        return inst

    def _function(self, fn: ast.FunctionDef | ast.AsyncFunctionDef, setup: dict[str, str] | None = None) -> None:
        params = _parametrize(fn)
        bodies = [_substitute(fn.body, row) for row in params] if params else [fn.body]
        for body in bodies:
            self._stmts(body, {}, dict(setup or {}))

    def _stmts(self, stmts: list[ast.stmt], results: dict[str, ast.Call], instances: dict[str, str]) -> None:
        for st in stmts:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                callee = self._student_callee(st.value)
                if callee and isinstance(st.value, ast.Call):
                    if callee[:1].isupper():  # c = Compte(100)
                        instances[st.targets[0].id] = callee
                        self._target(callee, True).cases.append(Case(list(st.value.args), _kw(st.value), "call"))
                    else:
                        results[st.targets[0].id] = st.value
                elif isinstance(st.value, ast.Call):
                    meth = self._method_call(st.value, instances)
                    if meth:
                        results[st.targets[0].id] = st.value
            elif isinstance(st, ast.Assert):
                self._assert(st.test, results, instances)
            elif isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
                self._expr_call(st.value, results, instances)
            elif isinstance(st, ast.With):
                self._with(st, results, instances)
            elif isinstance(st, (ast.For, ast.If, ast.While)):
                self._stmts(st.body, results, instances)

    def _method_call(self, call: ast.Call, instances: dict[str, str]) -> tuple[str, str] | None:
        f = call.func
        if isinstance(f, ast.Attribute):
            owner = ast.unparse(f.value)
            if owner in instances:
                return instances[owner], f.attr
        return None

    def _record(self, call: ast.expr, case: Case, results: dict[str, ast.Call], instances: dict[str, str]) -> bool:
        """Rattache un cas (attendu) à l'appel étudiant `call` (direct, via variable, méthode, attribut)."""
        if isinstance(call, ast.Name) and call.id in results:
            call = results[call.id]
        callee = self._student_callee(call)
        if callee and isinstance(call, ast.Call):
            case.args, case.kwargs = list(call.args), _kw(call)
            t = self._target(callee, callee[:1].isupper())
            if t.is_class:
                t.cases.append(case)
            else:
                t.cases.append(case)
            return True
        if isinstance(call, ast.Call):
            meth = self._method_call(call, instances)
            if meth:
                case.args, case.kwargs = list(call.args), _kw(call)
                self._target(meth[0], True).methods.setdefault(meth[1], []).append(case)
                return True
        if isinstance(call, ast.Attribute):
            owner = ast.unparse(call.value)
            if owner in instances:
                self._target(instances[owner], True).attributes.setdefault(call.attr, []).append(case)
                return True
        return False

    def _assert(self, test: ast.expr, results: dict[str, ast.Call], instances: dict[str, str]) -> None:
        if isinstance(test, ast.Compare) and len(test.ops) == 1:
            left, op, right = test.left, test.ops[0], test.comparators[0]
            for subject, other in ((left, right), (right, left)):
                if isinstance(op, (ast.Is, ast.IsNot)) and isinstance(other, ast.Constant) and other.value is None:
                    kind = "none" if isinstance(op, ast.Is) else "notnone"
                    if self._record(subject, Case([], {}, kind), results, instances):
                        return
                if isinstance(op, ast.Eq):
                    if _is_approx(other):
                        assert isinstance(other, ast.Call)
                        if self._record(subject, Case([], {}, "approx", other.args[0] if other.args else None), results, instances):
                            return
                    if self._record(subject, Case([], {}, "equal", other), results, instances):
                        return
                if isinstance(op, (ast.In, ast.NotIn)) and subject is right:
                    if self._record(subject, Case([], {}, "in", left, op="in" if isinstance(op, ast.In) else "not in"), results, instances):
                        return
                if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.NotEq)) and subject is left:
                    if self._record(subject, Case([], {}, "compare", right, op=_OPS[type(op)]), results, instances):
                        return
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            self._record(test.operand, Case([], {}, "false"), results, instances)
            return
        if isinstance(test, ast.Call) and _call_name(test) == "isinstance" and len(test.args) == 2:
            self._record(test.args[0], Case([], {}, "type", test.args[1]), results, instances)
            return
        self._record(test, Case([], {}, "true"), results, instances)

    def _expr_call(self, call: ast.Call, results: dict[str, ast.Call], instances: dict[str, str]) -> None:
        name = _call_name(call)
        a = call.args
        if name in ("assertEqual", "assertEquals") and len(a) >= 2:
            if not self._record(a[0], Case([], {}, "equal", a[1]), results, instances):
                self._record(a[1], Case([], {}, "equal", a[0]), results, instances)
        elif name == "assertAlmostEqual" and len(a) >= 2:
            self._record(a[0], Case([], {}, "approx", a[1]), results, instances)
        elif name == "assertNotEqual" and len(a) >= 2:
            self._record(a[0], Case([], {}, "compare", a[1], op="!="), results, instances)
        elif name == "assertTrue" and a:
            self._record(a[0], Case([], {}, "true"), results, instances)
        elif name == "assertFalse" and a:
            self._record(a[0], Case([], {}, "false"), results, instances)
        elif name == "assertIsNone" and a:
            self._record(a[0], Case([], {}, "none"), results, instances)
        elif name == "assertIsNotNone" and a:
            self._record(a[0], Case([], {}, "notnone"), results, instances)
        elif name in ("assertIn", "assertNotIn") and len(a) >= 2:
            self._record(a[1], Case([], {}, "in", a[0], op="in" if name == "assertIn" else "not in"), results, instances)
        elif name == "assertIsInstance" and len(a) >= 2:
            self._record(a[0], Case([], {}, "type", a[1]), results, instances)
        elif name in ("assertGreater", "assertGreaterEqual", "assertLess", "assertLessEqual") and len(a) >= 2:
            op = {"assertGreater": ">", "assertGreaterEqual": ">=", "assertLess": "<", "assertLessEqual": "<="}[name]
            self._record(a[0], Case([], {}, "compare", a[1], op=op), results, instances)
        elif name in ("assertRaises", "assertRaisesRegex") and len(a) >= 2:
            exc = ast.unparse(a[0])
            msg_i = 1 if name == "assertRaisesRegex" else None
            msg = _str(a[1]) if msg_i else ""
            fn_i = 2 if name == "assertRaisesRegex" else 1
            if len(a) > fn_i:
                fake = ast.Call(func=a[fn_i], args=list(a[fn_i + 1:]), keywords=call.keywords)
                self._record(fake, Case([], {}, "raises", exc=exc, message=msg), results, instances)
        else:
            # appel « nu » d'une méthode qui modifie l'objet : c.deposer(50)
            self._record(call, Case([], {}, "call"), results, instances)

    def _with(self, st: ast.With, results: dict[str, ast.Call], instances: dict[str, str]) -> None:
        exc = msg = ""
        for item in st.items:
            ctx = item.context_expr
            if isinstance(ctx, ast.Call) and _call_name(ctx) in ("raises", "assertRaises", "assertRaisesRegex") and ctx.args:
                exc = ast.unparse(ctx.args[0])
                if _call_name(ctx) == "assertRaisesRegex" and len(ctx.args) > 1:
                    msg = _str(ctx.args[1])
                for kw in ctx.keywords:
                    if kw.arg == "match":
                        msg = _str(kw.value)
        if not exc:
            self._stmts(st.body, results, instances)
            return
        for inner in st.body:
            node = inner.value if isinstance(inner, (ast.Expr, ast.Assign)) else None
            if isinstance(node, ast.Call):
                self._record(node, Case([], {}, "raises", exc=exc, message=msg), results, instances)


_OPS = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.NotEq: "!="}


def _kw(call: ast.Call) -> dict[str, ast.expr]:
    return {k.arg: k.value for k in call.keywords if k.arg}


def _str(node: ast.expr) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _is_approx(node: ast.expr) -> bool:
    return isinstance(node, ast.Call) and _call_name(node) == "approx"


def _parametrize(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict[str, ast.expr]]:
    """@pytest.mark.parametrize("a,b,attendu", [(1, 2, 3), ...]) -> une liste de substitutions."""
    rows: list[dict[str, ast.expr]] = []
    for dec in fn.decorator_list:
        if isinstance(dec, ast.Call) and _call_name(dec) == "parametrize" and len(dec.args) >= 2:
            names_node, values = dec.args[0], dec.args[1]
            if isinstance(names_node, ast.Constant) and isinstance(names_node.value, str):
                names = [n.strip() for n in names_node.value.split(",") if n.strip()]
            elif isinstance(names_node, (ast.List, ast.Tuple)):
                names = [_str(e) for e in names_node.elts]
            else:
                continue
            if isinstance(values, (ast.List, ast.Tuple)):
                for v in values.elts:
                    vals = v.elts if isinstance(v, ast.Tuple) and len(names) > 1 else [v]
                    if len(vals) == len(names):
                        rows.append(dict(zip(names, vals, strict=True)))
    return rows


def _substitute(body: list[ast.stmt], row: dict[str, ast.expr]) -> list[ast.stmt]:
    class _R(ast.NodeTransformer):
        def visit_Name(self, node: ast.Name) -> ast.expr:
            return row.get(node.id, node)
    module = ast.parse(ast.unparse(ast.Module(body=body, type_ignores=[])))
    return _R().visit(module).body


# ------------------------------------------------------------------ inférence des types et des cas
def _literal(node: ast.expr | None) -> object:
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return _UNKNOWN


class _Unknown:
    def __repr__(self) -> str:
        return "?"


_UNKNOWN = _Unknown()


def _type_of(v: object) -> str:
    if v is _UNKNOWN:
        return "?"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if v is None:
        return "None"
    if isinstance(v, dict):
        return "dict"
    if isinstance(v, tuple):
        return "tuple"
    if isinstance(v, set):
        return "set"
    if isinstance(v, list):
        inner = {_type_of(x) for x in v}
        if inner and inner <= {"int", "float"}:
            return "list[num]"
        if inner == {"str"}:
            return "list[str]"
        return "list"
    return "?"


TYPE_PHRASE = {
    "int": "un nombre entier", "float": "un nombre décimal", "num": "un nombre", "str": "une chaîne de caractères",
    "bool": "un booléen (True ou False)", "None": "None", "dict": "un dictionnaire", "tuple": "un tuple",
    "set": "un ensemble", "list[num]": "une liste de nombres", "list[str]": "une liste de chaînes", "list": "une liste",
    "?": "une valeur",
}
TYPE_SHORT = {"int": "int", "float": "float", "num": "float", "str": "str", "bool": "bool", "dict": "dict",
              "tuple": "tuple", "set": "set", "list[num]": "list", "list[str]": "list[str]", "list": "list"}
PARAM_NAME = {"list[num]": "valeurs", "list[str]": "mots", "list": "elements", "str": "texte", "int": "n",
              "float": "x", "num": "x", "bool": "condition", "dict": "donnees", "tuple": "couple", "set": "ensemble"}


def _merge_types(types: set[str]) -> str:
    types = {t for t in types if t not in ("?", "None")} or types
    if not types:
        return "?"
    if len(types) == 1:
        return next(iter(types))
    if types <= {"int", "float"}:
        return "num"
    if all(t.startswith("list") for t in types):
        return "list[num]" if types <= {"list[num]", "list"} else "list"
    return "?"


def _edge(v: object, t: str) -> str | None:
    """Description d'un argument « limite » (liste vide, zéro, négatif…), sinon None."""
    if v is _UNKNOWN:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (list, tuple, set, dict, str)) and len(v) == 0:
        return {"str": "une chaîne vide", "dict": "un dictionnaire vide"}.get(t, "une liste vide" if t.startswith("list") else "une collection vide")
    if isinstance(v, (list, tuple)) and len(v) == 1:
        return "une liste d'un seul élément"
    if isinstance(v, (int, float)):
        if v == 0:
            return "la valeur 0"
        if v < 0:
            return "une valeur négative"
        if abs(v) >= 10**6:
            return "un très grand nombre"
    if v is None:
        return "None"
    return None


def _fmt(node: ast.expr | None) -> str:
    return ast.unparse(node) if node is not None else ""


def _split_words(name: str) -> list[str]:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return [w.lower() for w in re.split(r"[_\W]+", s) if w]


# ------------------------------------------------------------------ rédaction
def _plain(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _complement(param_types: list[str]) -> str:
    if not param_types:
        return ""
    if len(param_types) == 1:
        t = param_types[0]
        return {"list[num]": "d'une liste de nombres", "list[str]": "d'une liste de mots", "list": "d'une liste",
                "str": "d'un texte", "dict": "d'un dictionnaire"}.get(t, "")
    if all(t in ("int", "float", "num") for t in param_types):
        return f"de {_count_word(len(param_types))} nombres"
    return ""


def _count_word(n: int) -> str:
    return {2: "deux", 3: "trois", 4: "quatre"}.get(n, str(n))


def _subject_phrase(t: str) -> str:
    return {"int": "un nombre", "float": "un nombre", "num": "un nombre", "str": "un texte", "list[num]": "une liste",
            "list[str]": "une liste", "list": "une liste", "dict": "un dictionnaire"}.get(t, "une valeur")


def _title(name: str, is_class: bool, param_types: list[str], hint: str) -> str:
    words = [w for w in _split_words(name) if w not in STOP]
    hint_words = [w for w in _split_words(hint) if w not in STOP and w not in ("test", "tests", "spec")]
    if is_class:
        extra = [w for w in hint_words if w not in {x.lower() for x in _split_words(name)}]
        return _limit(f"Créer la classe {name} : {' '.join(_split_words(name) + extra)}" if extra else f"Créer et utiliser la classe {name}")
    if words and words[0] in BOOL_PREFIX:
        rest = words[1:]
        adj = " ".join(ADJECTIVES.get(_plain(w), w) for w in rest) or "valide"
        subj = _subject_phrase(param_types[0]) if param_types else "une valeur"
        return _limit(f"Vérifier si {subj} est {adj}")
    joined = "_".join(words)
    if joined in ("plus_grand", "max_liste", "maximum_liste", "plus_grande_valeur"):
        return _limit("Trouver le plus grand élément d'une liste" if param_types[:1] and param_types[0].startswith("list") else "Trouver le plus grand élément")
    if joined in ("plus_petit", "min_liste", "minimum_liste", "plus_petite_valeur"):
        return _limit("Trouver le plus petit élément d'une liste" if param_types[:1] and param_types[0].startswith("list") else "Trouver le plus petit élément")
    verb = VERBS.get(_plain(words[0])) if words else None
    rest = words[1:] if verb else words
    # le nom du fichier précise souvent l'objet (test_prix_total.py + calculate_total -> « le prix total »)
    hint_nouns = [w for w in hint_words if NOUNS.get(_plain(w))]
    from_hint = bool(rest) and len(hint_nouns) > len(rest) and set(rest) <= set(hint_nouns)
    if from_hint:
        rest = hint_nouns
    if not rest and hint_words:  # le nom du fichier précise l'objet (sans être recopié tel quel)
        rest = [w for w in hint_words if VERBS.get(_plain(w)) is None]
    obj_parts = []
    for i, w in enumerate(rest):
        noun = NOUNS.get(_plain(w))
        if noun:
            article = noun[1]
            if i == 0 and article:
                obj_parts.append(f"{article} {noun[0]}" if article != "l'" else f"l'{noun[0]}")
            else:
                obj_parts.append(noun[0])
        else:
            obj_parts.append(w)
    obj = " ".join(obj_parts)
    if not verb:
        if obj_parts and NOUNS.get(_plain(rest[0])):
            verb = "Calculer"
        else:  # verbe inconnu : formulation neutre, sans deviner ce que fait la fonction
            return _limit(f"Programmer la fonction {name}")
    comp = "" if from_hint else _complement(param_types)  # « le prix total » se suffit à lui-même
    return _limit(" ".join(x for x in (verb, obj, comp) if x))


def _limit(title: str) -> str:
    words = title.split()
    if len(words) > 8:
        words = words[:8]
        while words and _plain(words[-1]) in STOP | {"d'une", "d'un", "de", "du"}:
            words.pop()  # jamais de titre qui se termine par « de » ou « d'une »
    while len(words) < 3:
        words.append({1: "en", 2: "Python"}.get(len(words), "Python"))
    t = " ".join(words)
    return t[:1].upper() + t[1:]


PLURAL = {"int": "nombres entiers", "float": "nombres décimaux", "num": "nombres", "str": "chaînes de caractères",
          "bool": "booléens", "list[num]": "listes de nombres", "list[str]": "listes de chaînes", "list": "listes"}


def _types_list(types: list[str]) -> str:
    """« un nombre entier » / « deux nombres entiers » / « une liste de nombres et un nombre entier »."""
    if len(types) > 1 and len(set(types)) == 1 and types[0] in PLURAL:
        return f"{_count_word(len(types))} {PLURAL[types[0]]}"
    phrases = [TYPE_PHRASE.get(t, "une valeur") for t in types]
    return phrases[0] if len(phrases) == 1 else ", ".join(phrases[:-1]) + " et " + phrases[-1]


def _params_list(names: list[str], types: list[str]) -> str:
    return ", ".join(f"{n} ({TYPE_PHRASE.get(ty, 'une valeur')})" for n, ty in zip(names, types, strict=True))


def _de(text: str) -> str:
    """« de » avec élision : « d'écrire », « de calculer »."""
    return f"d'{text}" if _plain(text[:1]) in "aeiouyh" else f"de {text}"


def _ret_phrase(t: str) -> str:
    # Un exemple « == 20 » ne prouve pas que le résultat doive être entier : on reste au niveau « un nombre »
    if t in ("int", "float", "num"):
        return "un nombre"
    return {"bool": "True ou False"}.get(t, TYPE_PHRASE.get(t, "une valeur"))


def generate(content: str, path: str, hidden: bool = False) -> Generated:
    """Génère les quatre éléments d'un exercice depuis le contenu d'un fichier de test."""
    reasons: list[str] = []
    base = path.replace("\\", "/").rsplit("/", 1)[-1]
    hint = re.sub(r"^tests?_|_tests?$|\.py$", "", base.lower())
    if not content.strip():
        return _empty(hint, ["Le fichier de test est vide : aucune exigence ne peut en être déduite."])
    analysis = testtools.analyze(content)
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        return _empty(hint, [f"Erreur de syntaxe dans le test (ligne {e.lineno}) : {e.msg}."])
    module = analysis["student_module"]
    if not module:
        reasons.append("Le test n'importe aucun fichier de l'étudiant : nom du fichier à écrire inconnu (solution.py par défaut).")
    student_names: set[str] = set()
    module_alias: str | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == module:
            for a in node.names:
                if a.name == "*":
                    reasons.append("Import « * » : les noms attendus ne sont pas explicites.")
                else:
                    student_names.add(a.asname or a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] == module:
                    module_alias = a.asname or a.name
    if analysis["test_count"] == 0:
        reasons.append("Aucun test détecté (ni fonction test_…, ni classe TestCase, ni assert).")

    col = _Collector(tree, student_names, module_alias)
    col.run()
    # noms importés mais jamais appelés : on les garde (signature inconnue)
    for n in sorted(student_names - set(col.targets)):
        col._target(n, n[:1].isupper())
        reasons.append(f"« {n} » est importé mais jamais appelé dans le test : sa signature ne peut pas être déduite.")
    targets = [col.targets[n] for n in col.order if n in col.targets]
    if not targets:
        reasons.append("Aucun appel au code de l'étudiant n'a été trouvé dans les assertions.")
        g = _empty(hint, reasons)
        g.student_filename = f"{module}.py" if module else "solution.py"
        g.test_format, g.test_count = analysis["format"], analysis["test_count"]
        return g

    filename = f"{module}.py" if module else "solution.py"
    parts_desc: list[str] = []
    steps: list[str] = [f"Crée le fichier {filename}."]
    starter_blocks: list[str] = []
    first_title = ""
    for t in targets:
        if t.is_class:
            block, tsteps, sentence, ttitle = _render_class(t, hidden, reasons, hint)
        else:
            block, tsteps, sentence, ttitle = _render_function(t, hidden, reasons, hint)
        starter_blocks.append(block)
        steps += tsteps
        parts_desc.append(sentence)
        first_title = first_title or ttitle
    if hidden:
        steps.append("Les valeurs exactes des tests sont cachées : vérifie toi-même plusieurs cas, dont les cas limites.")

    title = first_title if len(targets) == 1 else _limit(f"{first_title.split(' ')[0]} : {', '.join(t.name for t in targets[:3])}")
    description = _description(parts_desc, targets)
    instructions = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    starter = "\n\n".join(starter_blocks).rstrip() + "\n"
    return Generated(title=title, description=description, instructions=instructions, starter_code=starter,
                     student_filename=filename, test_format=analysis["format"], test_count=analysis["test_count"],
                     review_reasons=list(dict.fromkeys(reasons)), targets=[t.name for t in targets])


def _empty(hint: str, reasons: list[str]) -> Generated:
    words = [w for w in _split_words(hint) if w not in STOP] or ["exercice"]
    title = _limit("Exercice " + " ".join(words[:5]))
    return Generated(title=title, description="Cet exercice doit être complété par le professeur. Le fichier de test ne permet pas d'en déduire les consignes.",
                     instructions="1. À compléter par le professeur.", starter_code="# TODO : à écrire\n",
                     student_filename="solution.py", test_format=None, test_count=0, review_reasons=reasons, targets=[])


def _description(sentences: list[str], targets: list[Target]) -> str:
    out = sentences[:3]
    if len(targets) > 1:
        out.append(f"Le fichier doit contenir {len(targets)} éléments : {', '.join(t.name for t in targets[:5])}.")
    return " ".join(out[:4])


def _signature(cases: list[Case], reasons: list[str], label: str, skip_self: bool = False) -> tuple[list[str], list[str]]:
    """Noms et types des paramètres déduits des appels (positionnels + nommés)."""
    valid = [c for c in cases if c.kind != "raises"] or cases  # 42 dans « with raises(TypeError): f(42) » n'est pas le type attendu
    positional = [len(c.args) for c in cases if c.kind != "unknown"]
    n_pos = max(positional) if positional else 0
    if positional and len(set(positional)) > 1:
        reasons.append(f"{label} est appelée avec un nombre d'arguments variable ({sorted(set(positional))}) : paramètres optionnels à vérifier.")
    types: list[str] = []
    for i in range(n_pos):
        types.append(_merge_types({_type_of(_literal(c.args[i])) for c in valid if len(c.args) > i}
                                  or {_type_of(_literal(c.args[i])) for c in cases if len(c.args) > i}))
    kw_names: list[str] = []
    for c in cases:
        for k in c.kwargs:
            if k not in kw_names:
                kw_names.append(k)
    names: list[str] = []
    for i, t in enumerate(types):
        base = PARAM_NAME.get(t, "valeur")
        if n_pos > 1 and base in ("n", "x", "valeur"):
            base = ["a", "b", "c", "d", "e", "f"][i] if i < 6 else f"arg{i + 1}"
        while base in names:
            base = f"{base}{i + 1}"
        names.append(base)
    for k in kw_names:
        names.append(k)
        types.append(_merge_types({_type_of(_literal(c.kwargs[k])) for c in cases if k in c.kwargs}))
    return names, types


def _example(call_name: str, c: Case) -> str:
    args = ", ".join([_fmt(a) for a in c.args] + [f"{k}={_fmt(v)}" for k, v in c.kwargs.items()])
    return f"{call_name}({args})"


def _expectation(c: Case) -> str:
    return {
        "equal": f"le résultat doit être {_fmt(c.expected)}",
        "approx": f"le résultat doit valoir environ {_fmt(c.expected)}",
        "true": "le résultat doit être vrai (True)",
        "false": "le résultat doit être faux (False)",
        "none": "la fonction ne doit rien renvoyer (None)",
        "notnone": "la fonction doit renvoyer une valeur (pas None)",
        "in": f"le résultat doit contenir {_fmt(c.expected)}" if c.op == "in" else f"le résultat ne doit pas contenir {_fmt(c.expected)}",
        "compare": f"le résultat doit être {c.op} {_fmt(c.expected)}",
        "type": f"le résultat doit être de type {_fmt(c.expected)}",
    }.get(c.kind, "")


def _cases_steps(call_label: str, cases: list[Case], arg_types: list[str], hidden: bool, ret_type: str) -> tuple[list[str], list[str]]:
    """Étapes « retour attendu », « cas limites », « erreurs ». Renvoie (étapes, phrases d'erreurs pour la doc)."""
    steps: list[str] = []
    docs: list[str] = []
    normal = [c for c in cases if c.kind not in ("raises", "call")]
    raises = [c for c in cases if c.kind == "raises"]
    if normal:
        ret = f"Elle doit renvoyer {_ret_phrase(ret_type)}." if ret_type != "?" else "Elle doit renvoyer le résultat attendu par les tests."
        if hidden:
            steps.append(ret)
        else:
            plain = [c for c in normal if not any(_edge(_literal(a), t) for a, t in zip(c.args, arg_types, strict=False))] or normal
            examples = [f"pour {_example(call_label, c)}, {_expectation(c)}" for c in plain[:3] if _expectation(c)]
            steps.append(ret + (" Exemple : " + " ; ".join(examples) + "." if examples else ""))
    edges: list[str] = []
    for c in normal:
        for a, t in zip(c.args, arg_types, strict=False):
            e = _edge(_literal(a), t)
            if e:
                desc = f"avec {e}, {_expectation(c)}" if not hidden else f"avec {e}"
                if desc not in edges:
                    edges.append(desc)
    if edges:
        steps.append("Cas limites testés : " + " ; ".join(edges) + ".")
    for c in raises:
        cond = ""
        for a, t in zip(c.args, arg_types, strict=False):
            e = _edge(_literal(a), t)
            if e:
                cond = f"si elle reçoit {e}"
                break
        if not cond:
            cond = f"pour l'appel {_example(call_label, c)}" if not hidden else "dans un cas d'entrée invalide testé"
        msg = f" avec un message contenant « {c.message} »" if c.message and not hidden else ""
        sentence = f"{cond[:1].upper() + cond[1:]}, elle doit lever une {c.exc}{msg}."
        if sentence not in steps:
            steps.append(sentence)
            docs.append(f"Lève {c.exc} {cond}.")
    return steps, docs


def _ret_type(cases: list[Case]) -> str:
    kinds = {c.kind for c in cases}
    if kinds & {"true", "false"} and not (kinds & {"equal", "approx"}):
        return "bool"
    if "none" in kinds and len(kinds - {"none", "raises", "call"}) == 0:
        return "None"
    vals = {_type_of(_literal(c.expected)) for c in cases if c.kind in ("equal", "approx", "compare")}
    if "approx" in kinds:
        vals.add("float")
    return _merge_types(vals) if vals else "?"


def _render_function(t: Target, hidden: bool, reasons: list[str], hint: str) -> tuple[str, list[str], str, str]:
    names, types = _signature(t.cases, reasons, f"La fonction {t.name}")
    ret_type = _ret_type(t.cases)
    params_txt = ", ".join(f"{n} ({TYPE_PHRASE.get(ty, 'une valeur')})" for n, ty in zip(names, types, strict=True))
    steps = [f"Définis la fonction {t.name}({', '.join(names)})" + (f" ; paramètres : {params_txt}." if names else " (sans paramètre).")]
    cstep, docs = _cases_steps(t.name, t.cases, types, hidden, ret_type)
    steps += cstep
    if not [c for c in t.cases if c.kind not in ("call",)]:
        reasons.append(f"Aucun résultat attendu n'est vérifié pour {t.name} : comportement à préciser.")
    title = _title(t.name, False, types, hint)
    goal = title[:1].lower() + title[1:]
    has_err = [c for c in t.cases if c.kind == "raises"]
    if title.startswith("Programmer la fonction"):
        sentence = f"Écris la fonction {t.name} décrite par les tests."
    else:
        sentence = f"Écris une fonction {t.name} qui permet {_de(goal)}."
    if names:
        sentence += f" Elle reçoit {_types_list(types)}"
        sentence += f" et renvoie {_ret_phrase(ret_type)}." if ret_type not in ("?", "None") else "."
    if has_err:
        cond = next((e for c in has_err for a, ty in zip(c.args, types, strict=False) if (e := _edge(_literal(a), ty))), None)
        sentence += (f" Elle doit lever une {has_err[0].exc} si elle reçoit {cond}." if cond
                     else f" Elle doit refuser les entrées invalides en levant une {has_err[0].exc}.")
    ann = [f"{n}: {TYPE_SHORT[ty]}" if ty in TYPE_SHORT else n for n, ty in zip(names, types, strict=True)]
    ret_ann = f" -> {TYPE_SHORT[ret_type]}" if ret_type in TYPE_SHORT and ret_type not in ("int", "float", "num") else ""
    doc_lines = [f"{title}."]
    if names:
        doc_lines.append("Paramètres : " + ", ".join(f"{n} ({TYPE_PHRASE.get(ty, 'valeur')})" for n, ty in zip(names, types, strict=True)) + ".")
    if ret_type not in ("?",):
        doc_lines.append(f"Retourne : {_ret_phrase(ret_type)}.")
    doc_lines += docs
    doc = "\n    ".join(doc_lines)
    block = f'def {t.name}({", ".join(ann)}){ret_ann}:\n    """{doc}"""\n    # TODO : à écrire\n    pass\n'
    return block, steps, sentence, title


def _render_class(t: Target, hidden: bool, reasons: list[str], hint: str) -> tuple[str, list[str], str, str]:
    ctor = [c for c in t.cases if c.kind in ("call", "raises")] or t.cases
    names, types = _signature(ctor, reasons, f"La classe {t.name}")
    ctor_txt = f" Son constructeur reçoit {_params_list(names, types)}." if names else ""
    steps = [f"Définis la classe {t.name}.{ctor_txt}"]
    ctor_err = [c for c in t.cases if c.kind == "raises"]
    if ctor_err:
        s, _ = _cases_steps(t.name, ctor_err, types, hidden, "?")
        steps += [x.replace("elle doit", "le constructeur doit") for x in s]
    methods_src: list[str] = []
    init_params = ", ".join(["self"] + names)
    methods_src.append(f'    def __init__({init_params}):\n        """Crée un objet {t.name}."""\n        # TODO : à écrire\n        pass\n')
    for m, cases in t.methods.items():
        mnames, mtypes = _signature(cases, reasons, f"La méthode {m}")
        ret_type = _ret_type(cases)
        recv = f" qui reçoit {_types_list(mtypes)}." if mnames else "."
        steps.append(f"Ajoute la méthode {m}({', '.join(mnames)}){recv}")
        cs, docs = _cases_steps(f"objet.{m}", cases, mtypes, hidden, ret_type)
        steps += cs
        doc = f"Méthode {m}." + ("\n        " + "\n        ".join(docs) if docs else "")
        methods_src.append(f'    def {m}({", ".join(["self"] + mnames)}):\n        """{doc}"""\n        # TODO : à écrire\n        pass\n')
    for attr, cases in t.attributes.items():
        exp = [c for c in cases if c.kind in ("equal", "approx")]
        if hidden or not exp:
            steps.append(f"L'objet doit avoir un attribut {attr}.")
        else:
            steps.append(f"L'objet doit avoir un attribut {attr} (les tests vérifient par exemple qu'il vaut {_fmt(exp[0].expected)}).")
    if not t.methods and not t.attributes and not [c for c in t.cases if c.kind not in ("call",)]:
        reasons.append(f"La classe {t.name} est créée mais rien n'est vérifié sur l'objet.")
    title = _title(t.name, True, types, hint)
    sentence = f"Écris une classe {t.name}" + (f" avec {len(t.methods)} méthode(s)" if t.methods else "") + "."
    sentence += " Les tests créent des objets et vérifient leur comportement."
    block = f'class {t.name}:\n    """{title}."""\n\n' + "\n".join(methods_src)
    return block, steps, sentence, title


def starter_compiles(code: str) -> bool:
    try:
        compile(code, "starter.py", "exec")
        return True
    except SyntaxError:
        return False


def with_not_implemented(code: str) -> str:
    """Variante du code de départ dont chaque corps lève NotImplementedError (si « pass » laissait passer un test)."""
    return code.replace("    pass\n", '    raise NotImplementedError("À écrire")\n')
