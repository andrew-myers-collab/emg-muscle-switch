import ast
import os
import py_compile
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = ["biquad.py", "chain.py", "calib.py", "detect.py", "config.py", "__init__.py"]
WARNING = (
    "> **WARNING:** This is a hobby prototype, not a medical device. Electrodes touch the skin. Power the EMG\n"
    "module from batteries only. Connect the board to a computer only through a USB isolator, or to a laptop\n"
    "that runs on battery with its charger unplugged. Stop and remove the electrodes if the skin becomes red\n"
    "or sore. Do not use it to control anything where a missed or false click can cause harm."
)
BANNED = ["medical device", "therapy", "treats", "certified", "compliant", "complies with",
          "approved", "fda", "guaranteed", "mains wiring", "wall outlet"]


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class TestPortabilityAndDocs(unittest.TestCase):
    def test_core_imports_only_math(self):
        for name in CORE:
            for node in ast.walk(ast.parse(read("emgswitch", name))):
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    mods = [node.module]
                else:
                    continue
                for m in mods:
                    ok = m == "math" or m == "emgswitch" or m in ("emgswitch." + c[:-3] for c in CORE)
                    self.assertTrue(ok, "%s imports %s" % (name, m))

    def test_firmware_compiles(self):
        with tempfile.TemporaryDirectory() as d:
            py_compile.compile(os.path.join(ROOT, "firmware", "code.py"),
                               cfile=os.path.join(d, "code.pyc"), doraise=True)

    def test_readme_starts_with_warning(self):
        self.assertTrue(read("README.md").startswith(WARNING))

    def test_no_claim_phrases(self):
        files = ["README.md", os.path.join("firmware", "code.py")]
        files += [os.path.join("emgswitch", n) for n in os.listdir(os.path.join(ROOT, "emgswitch"))
                  if n.endswith(".py")]
        for name in files:
            text = read(name).replace(WARNING, "").lower()
            for phrase in BANNED:
                self.assertNotIn(phrase, text, "%s contains %r" % (name, phrase))


if __name__ == "__main__":
    unittest.main()
