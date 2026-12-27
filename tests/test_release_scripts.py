"""Exercise production release state transitions with isolated Docker/curl mocks."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

DOCKER = r'''#!/usr/bin/env python3
import json, os, pathlib, sys
path = pathlib.Path(os.environ["MOCK_DOCKER_STATE"])
s = json.loads(path.read_text()) if path.exists() else {"images": {}, "active": None, "calls": []}
a = sys.argv[1:]
tag = os.environ.get("RELEASE_TAG", "")
s["calls"].append(a)
def done(code=0):
    path.write_text(json.dumps(s))
    sys.exit(code)
if a == ["info"] or a == ["compose", "version"]:
    done()
if a[:2] == ["image", "inspect"]:
    image = a[-1]
    if image not in s["images"]:
        done(1)
    print(s["images"][image])
    done()
assert a[0] == "compose"
assert a[a.index("--project-name")+1] == "document-qa-production"
assert a[a.index("--env-file")+1].endswith(".env.production")
assert pathlib.Path(a[a.index("-f")+1]).exists()
cmd = a[a.index("-f")+2:]
if cmd == ["config", "--quiet"]:
    done()
if cmd == ["config", "--format", "json"]:
    print(json.dumps({"services": {
        "backend": {"environment": {"CORS_ALLOWED_ORIGINS": "https://demo.example.test"}},
        "frontend": {"build": {"args": {"NEXT_PUBLIC_API_URL": os.environ.get("MOCK_API_URL","https://api.example.test")}}}
    }}))
    done()
if cmd == ["ps", "-aq"]:
    if s["active"]:
        print(s["active"])
    done()
if cmd == ["build"]:
    if os.environ.get("FAIL_BUILD"):
        done(1)
    for service in ("backend", "frontend"):
        assert "document-qa-"+service+":"+tag not in s["images"]
        s["images"]["document-qa-"+service+":"+tag] = "sha256:"+service+tag
    done()
if cmd[0] == "run":
    assert cmd == ["run","--rm","--no-deps","--pull","never","backend","python","-m","seed_demo","--sample"]
    assert s["active"] is None
    done()
if cmd[0] == "up":
    assert cmd == ["up","-d","--no-build","--pull","never","--wait","--wait-timeout","600"]
    s["active"] = tag
    done(1 if os.environ.get("FAIL_UP") else 0)
if cmd == ["down"]:
    s["active"] = None
    done()
raise AssertionError(a)
'''
CURL = r'''#!/usr/bin/env python3
import os, sys
if "http://127.0.0.1:18000/health" in sys.argv:
    print('{"status":"healthy"}')
elif "http://127.0.0.1:18000/capabilities" in sys.argv:
    print('{"read_only_demo":'+('false' if os.environ.get("FAIL_CAPABILITIES") else 'true')+'}')
elif "http://127.0.0.1:13000/" not in sys.argv:
    sys.exit(1)
'''


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        self.state = root / "state"
        self.mock_state = root / "docker.json"
        bin_dir = root / "bin"
        bin_dir.mkdir()
        for name, script in [("docker", DOCKER), ("curl", CURL)]:
            path = bin_dir / name
            path.write_text(script)
            path.chmod(0o755)
        shutil.copytree(ROOT / "scripts", self.repo / "scripts")
        shutil.copy(ROOT / "compose.production.yaml", self.repo)
        (self.repo / ".gitignore").write_text(".env.production\n")
        (self.repo / ".env.production").write_text("GROQ_API_KEY=mock\n")
        self.env = {
            **os.environ,
            "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
            "DOCUMENT_QA_RELEASE_STATE_DIR": str(self.state),
            "MOCK_DOCKER_STATE": str(self.mock_state),
        }
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Release test")
        self.git("add", ".")
        self.git("commit", "-qm", "first")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def next_commit(self):
        (self.repo / "version").write_text(str(len(self.mock()["calls"])))
        self.git("add", "version")
        self.git("commit", "-qm", "next")

    def call(self, script, *args, ok=True, **extra):
        p = subprocess.run(["bash", "scripts/"+script+".sh", *args], cwd=self.repo,
                           env={**self.env, **extra}, text=True, capture_output=True)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        return p

    def saved(self):
        path = self.state / "state"
        return path.read_text().splitlines() if path.exists() else ["-", "-", "-"]

    def mock(self):
        return json.loads(self.mock_state.read_text())

    def deploy_first(self):
        self.call("deploy", "--seed-sample")
        current, previous, pending = self.saved()
        self.assertNotEqual(current, "-")
        self.assertEqual((previous, pending), ("-", "-"))
        self.assertEqual(self.mock()["active"], current)
        return current

    def test_two_releases_and_rollback_without_build(self):
        first = self.deploy_first()
        self.next_commit()
        self.call("deploy")
        second = self.saved()[0]
        self.assertEqual(self.saved(), [second, first, "-"])
        calls_before = len(self.mock()["calls"])
        self.call("rollback")
        self.assertEqual(self.saved(), [first, second, "-"])
        self.assertEqual(self.mock()["active"], first)
        self.assertFalse(any(a[-1:] == ["build"] for a in self.mock()["calls"][calls_before:]))

    def test_failed_build_keeps_verified_release(self):
        first = self.deploy_first()
        self.next_commit()
        self.call("deploy", ok=False, FAIL_BUILD="1")
        self.assertEqual(self.saved(), [first, "-", "-"])
        self.assertEqual(self.mock()["active"], first)

    def test_failed_activation_restores_last_verified_release(self):
        first = self.deploy_first()
        self.next_commit()
        self.call("deploy", ok=False, FAIL_UP="1")
        self.assertEqual(self.saved()[0], first)
        self.assertNotEqual(self.saved()[2], "-")
        self.call("deploy", ok=False)
        self.call("rollback")
        self.assertEqual(self.saved(), [first, "-", "-"])
        self.assertEqual(self.mock()["active"], first)

    def test_failed_read_only_check_is_not_success(self):
        self.call("deploy", ok=False, FAIL_CAPABILITIES="1")
        self.assertEqual(self.saved()[0], "-")
        self.assertNotEqual(self.saved()[2], "-")
        self.call("rollback")
        self.assertEqual(self.saved(), ["-", "-", "-"])
        self.assertIsNone(self.mock()["active"])
        self.assertFalse(any("-v" in a or "--volumes" in a for a in self.mock()["calls"]))

    def test_missing_previous_image_refuses_rollback(self):
        first = self.deploy_first()
        self.next_commit()
        self.call("deploy")
        second = self.saved()[0]
        s = self.mock()
        del s["images"]["document-qa-backend:"+first]
        self.mock_state.write_text(json.dumps(s))
        self.call("rollback", ok=False)
        self.assertEqual(self.saved(), [second, first, "-"])
        self.assertEqual(self.mock()["active"], second)

    def test_dirty_worktree_refuses_deploy(self):
        (self.repo / "untracked").write_text("not committed")
        self.call("deploy", ok=False)
        self.assertEqual(self.saved(), ["-", "-", "-"])

    def test_changed_public_endpoint_refuses_rollback(self):
        first = self.deploy_first()
        self.next_commit()
        self.call("deploy")
        second = self.saved()[0]
        self.call("rollback", ok=False, MOCK_API_URL="https://other.example.test")
        self.assertEqual(self.saved(), [second, first, "-"])
        self.assertEqual(self.mock()["active"], second)

    def test_unmanaged_stack_refuses_deploy(self):
        self.mock_state.write_text(json.dumps({"images": {}, "active": "manual", "calls": []}))
        self.call("deploy", ok=False)
        self.assertEqual(self.mock()["active"], "manual")
        self.assertEqual(self.saved(), ["-", "-", "-"])


    def test_no_previous_release_refuses_rollback(self):
        first = self.deploy_first()
        self.call("rollback", ok=False)
        self.assertEqual(self.saved(), [first, "-", "-"])
        self.assertEqual(self.mock()["active"], first)

    def test_failed_rollback_retains_pending_and_recovers(self):
        first = self.deploy_first()
        self.next_commit()
        self.call("deploy")
        second = self.saved()[0]
        self.call("rollback", ok=False, FAIL_UP="1")
        self.assertEqual(self.saved(), [second, first, first])
        self.call("rollback")
        self.assertEqual(self.saved(), [second, first, "-"])
        self.assertEqual(self.mock()["active"], second)


if __name__ == "__main__":
    unittest.main()
