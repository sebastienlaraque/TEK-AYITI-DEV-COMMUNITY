/** Harnais Python exécuté DANS Pyodide (navigateur). Reçoit `payload` (JSON) et renvoie un JSON de résultats. */
export const PYTHON_HARNESS = String.raw`
import io, json, sys, os, types, unittest, traceback, contextlib, inspect

data = json.loads(payload)
workdir = "/tmp/tek_run"
os.makedirs(workdir, exist_ok=True)
for f in os.listdir(workdir):
    os.remove(os.path.join(workdir, f))
modname = data["filename"][:-3]
with open(os.path.join(workdir, data["filename"]), "w", encoding="utf-8") as fh:
    fh.write(data["code"])
if workdir not in sys.path:
    sys.path.insert(0, workdir)

# Mini-module « pytest » (le vrai n'existe pas dans le navigateur) : raises, approx, mark.parametrize
_pt = types.ModuleType("pytest")
class _Raises:
    def __init__(self, exc, match=None):
        self.exc, self.match = exc, match
    def __enter__(self):
        return self
    def __exit__(self, et, ev, tb):
        if et is None:
            raise AssertionError(f"{self.exc.__name__} attendue mais non levée")
        if not issubclass(et, self.exc):
            return False
        if self.match:
            import re
            if not re.search(self.match, str(ev)):
                raise AssertionError(f"Message inattendu : {ev}")
        self.value = ev
        return True
def _approx(expected, rel=1e-6, abs=1e-12):
    class _A:
        def __eq__(self, other):
            return abs_(other - expected) <= max(rel * abs_(expected), abs)
        def __repr__(self):
            return f"approx({expected})"
    return _A()
abs_ = abs
class _Mark:
    def parametrize(self, names, values, **kw):
        def deco(fn):
            fn._tek_params = ([n.strip() for n in names.split(",")] if isinstance(names, str) else list(names), list(values))
            return fn
        return deco
    def __getattr__(self, _):
        return lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda fn: fn))
_pt.raises, _pt.approx, _pt.mark = _Raises, _approx, _Mark()
sys.modules["pytest"] = _pt

def run_case(rows, label, call):
    try:
        call(); rows.append({"name": label, "outcome": "passed", "message": ""})
    except AssertionError as e:
        rows.append({"name": label, "outcome": "failed", "message": short(e)})
    except Exception as e:
        rows.append({"name": label, "outcome": "error", "message": short(e)})

def purge():
    for name in [modname] + [m for m in list(sys.modules) if m.startswith("tek_test_")]:
        sys.modules.pop(name, None)

def short(exc):
    msg = str(exc).strip()
    if isinstance(exc, AssertionError):
        return msg or "Assertion échouée"
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__

out = {"status": "completed", "detail": "", "files": []}
try:
    compile(data["code"], data["filename"], "exec")
except SyntaxError as e:
    out["status"] = "compile_error"
    out["detail"] = f"Ligne {e.lineno} : {e.msg}"
    print(json.dumps(out)); raise SystemExit

for i, test in enumerate(data["tests"]):
    purge()
    rows, buf = [], io.StringIO()
    result = {"name": test["name"], "teacherMessage": test["teacherMessage"], "stdout": "", "tests": rows}
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            module = types.ModuleType(f"tek_test_{i}")
            module.__file__ = os.path.join(workdir, f"tek_test_{i}.py")
            exec(compile(test["content"], f"{test['name']}.py", "exec"), module.__dict__)
            sys.modules[module.__name__] = module
            for name, obj in list(module.__dict__.items()):
                if name.startswith("test") and inspect.isfunction(obj) and obj.__module__ == module.__name__:
                    params = getattr(obj, "_tek_params", None)
                    if params:
                        names, values = params
                        for k, v in enumerate(values):
                            args = v if isinstance(v, (tuple, list)) and len(names) > 1 else (v,)
                            run_case(rows, f"{name}[{k}]", lambda a=args, f=obj: f(**dict(zip(names, a))))
                    elif inspect.signature(obj).parameters:
                        continue  # fixtures pytest : vérifiées seulement par la correction serveur
                    else:
                        run_case(rows, name, obj)
                elif isinstance(obj, type) and issubclass(obj, unittest.TestCase) and obj is not unittest.TestCase:
                    for case in unittest.defaultTestLoader.loadTestsFromTestCase(obj):
                        res = unittest.TestResult(); case.run(res)
                        label = f"{name}.{case._testMethodName}"
                        if res.failures:
                            rows.append({"name": label, "outcome": "failed", "message": res.failures[0][1].strip().splitlines()[-1]})
                        elif res.errors:
                            rows.append({"name": label, "outcome": "error", "message": res.errors[0][1].strip().splitlines()[-1]})
                        else:
                            rows.append({"name": label, "outcome": "passed", "message": ""})
        except Exception as e:
            out["status"] = "runtime_error"
            rows.append({"name": "import", "outcome": "error", "message": short(e)})
    result["stdout"] = buf.getvalue()[-4000:]
    out["files"].append(result)
print(json.dumps(out))
`
