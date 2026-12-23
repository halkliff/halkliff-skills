"""Local integration adapter for controller-owned, disconnected bare Git repositories.

Only refs/workflow is writable. Git serializes the ref checks and the landing receipt.
External providers need their own protected operation with equivalent guarantees.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import os
import re
import stat
import tempfile
import subprocess

from .settings import Refused, decode, digest, directory, fields, require

PREFIX = "refs/workflow/"
RULES = PREFIX + "rules"


def token(value):
    require(isinstance(value, str) and re.fullmatch("[a-z][a-z0-9-]{0,47}", value), "invalid delivery name")
    return value


def head(key):
    return PREFIX + "heads/" + token(key)


def retired(key):
    return PREFIX + "superseded/" + token(key)


def artifact(key):
    return PREFIX + "previews/" + token(key)


def receipt(candidate):
    require(re.fullmatch("[0-9a-f]{64}", candidate), "invalid receipt identity")
    return PREFIX + "receipts/" + candidate


class Repository:
    def __init__(self, cfg, key):
        self.path = Path(directory(str(Path(cfg["coord"]) / (token(key) + ".git"))))
        # The adapter only accepts a controller-owned standalone object store.
        for entry in self.path.rglob("*"):
            info = entry.lstat()
            require(
                (stat.S_ISDIR(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink == 1))
                and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "shared or redirected repository entry",
            )
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_NO_LAZY_FETCH="1",
            TMP=str(cfg["coord"]),
            TEMP=str(cfg["coord"]),
            TMPDIR=str(cfg["coord"]),
        )
        require(self.git("rev-parse", "--is-bare-repository") == "true", "dedicated bare repository required")
        require(Path(self.git("rev-parse", "--absolute-git-dir")) == self.path, "unexpected Git directory")
        require(not self.git("remote"), "connected repository not supported")
        for item in ("objects/info/alternates", "commondir", "shallow", "worktrees"):
            require(not os.path.lexists(self.path / item), "shared or incomplete repository")
        self.refs = {}
        for line in self.git(
            "for-each-ref", "--format=%(refname) %(objectname) %(symref)", PREFIX
        ).splitlines():
            parts = line.split()
            require(len(parts) == 2, "symbolic delivery ref")
            self.refs[parts[0]] = parts[1]
        self.policy = self.ref(RULES)
        rules = decode(self.git("cat-file", "blob", self.policy))
        fields(rules, {"version", "pattern", "methods", "signers"})
        require(
            type(rules["version"]) is int
            and rules["version"] == 1
            and rules["pattern"] == PREFIX + "heads/*",
            "unsupported target protection",
        )
        require(
            isinstance(rules["methods"], list) and all(m in ("merge", "squash") for m in rules["methods"]),
            "unsupported landing method",
        )
        self.rules = rules
        self.signers = self.path / "allowed_signers"
        self.allowed = None
        if rules["signers"] is not None:
            self.allowed = self.signers.read_bytes()
            require(digest(self.allowed) == rules["signers"], "signer policy changed")

    def git(self, *args, data=None, raw=False):
        try:
            proc = subprocess.run(
                ["git", "--no-optional-locks", "-C", str(self.path), *args],
                env=self.env,
                input=data,
                capture_output=True,
                timeout=30,
            )
        except subprocess.TimeoutExpired as exc:
            raise Refused("Git timed out, reconcile receipt before retry") from exc
        require(
            proc.returncode == 0,
            "Git operation refused: " + proc.stderr.decode(errors="replace").strip()[:400],
        )
        if raw:
            return proc.stdout
        return proc.stdout.decode() if "-z" in args else proc.stdout.decode().strip()

    def ref(self, key):
        require(key in self.refs, "missing delivery ref " + key)
        return self.refs[key]

    def identity(self, spec):
        target, change = spec["target"], spec["change"]
        require(spec["method"] in self.rules["methods"], "method prohibited")
        require(change != target, "identical target and change")
        require(retired(target) not in self.refs, "superseded target")
        require(retired(change) not in self.refs, "superseded change")
        return {"base": self.ref(head(target)), "head": self.ref(head(change)), "rules": self.policy}

    def reviewed(self, proof, inventory):
        """Compare the independently inventoried bytes with the protected merge result."""
        if inventory["head"] != proof["preview"] or inventory["base"] != proof["base"]:
            return False
        files = inventory["files"]
        changed = self.git(
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--name-only",
            "--no-renames",
            "-z",
            proof["base"],
            proof["preview"],
            "--",
        )
        if not set(changed.split("\0")) - {""} <= files.keys():
            return False
        tree = {}
        for entry in self.git("ls-tree", "-r", "-z", proof["tree"]).split("\0"):
            if entry:
                info, path = entry.split("\t", 1)
                tree[path] = info.split()
        for path, record in files.items():
            if path not in tree:
                if record is not None:
                    return False
                continue
            mode, kind, oid = tree[path]
            if kind != "blob" or mode not in ("100644", "100755"):
                return False
            data = self.git("cat-file", "blob", oid, raw=True)
            if record != {"sha256": digest(data), "size": len(data), "executable": mode == "100755"}:
                return False
        return True

    def preview(self, spec):
        pair = self.identity(spec)
        tip = self.ref(artifact(spec["change"]))
        base, child = pair["base"], pair["head"]
        require(base != child and tip not in {base, child}, "empty change")
        types = self.git(
            "cat-file", "--batch-check=%(objecttype)", data=f"{base}\n{child}\n{tip}\n".encode()
        ).splitlines()
        require(types == ["commit"] * 3, "delivery refs must point to commits")
        expected = [base, child] if spec["method"] == "merge" else [base]
        tree, *parents = self.git("show", "-s", "--format=%T %P", tip).split()
        require(parents == expected, "wrong preview parents")
        require(tree != self.git("rev-parse", base + "^{tree}"), "empty preview tree")
        require(tree == self.git("merge-tree", "--write-tree", base, child), "wrong preview tree")
        if self.allowed is not None:
            # Verify both commits with exactly the bytes named by the protected rules ref.
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete_on_close=False) as out:
                out.write(self.allowed)
                out.close()
                for oid in (child, tip):
                    self.git(
                        "-c",
                        "gpg.format=ssh",
                        "-c",
                        "gpg.ssh.allowedSignersFile=" + out.name,
                        "verify-commit",
                        oid,
                    )
        return dict(pair, preview=tip, tree=tree, parents=parents)

    def pin(self, proof, refs):
        """Keep both commits. A squash preview does not have the contribution as a parent."""
        spec = proof["spec"]
        commands = [
            "start",
            f"verify {RULES} {proof['rules']}",
            f"verify {head(spec['target'])} {proof['base']}",
            f"verify {head(spec['change'])} {proof['head']}",
            f"verify {artifact(spec['change'])} {proof['preview']}",
            f"verify {retired(spec['target'])}",
            f"verify {retired(spec['change'])}",
            *(f"create {ref} {oid}" for ref, oid in refs.items()),
            "prepare",
            "commit",
            "",
        ]
        self.git("update-ref", "--no-deref", "--stdin", data="\n".join(commands).encode())

    @contextmanager
    def hold_landing(self, spec, proof, candidate):
        """Prepare a verify-only Git transaction. Its locks outlive SQLite publication."""
        tip = proof["preview"]
        checks = [
            "start",
            f"verify {RULES} {proof['rules']}",
            f"verify {receipt(candidate)} {tip}",
            f"verify {head(spec['target'])} {tip}",
            f"verify {retired(spec['target'])}",
            "prepare",
            "",
        ]
        with subprocess.Popen(
            ["git", "--no-optional-locks", "-C", str(self.path), "update-ref", "--no-deref", "--stdin"],
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as transaction:
            assert transaction.stdout is not None and transaction.stdin is not None
            reader = transaction.stdout

            def prepare():
                return (reader.readline(), reader.readline())

            with ThreadPoolExecutor(max_workers=1) as pool:
                try:
                    transaction.stdin.write("\n".join(checks).encode())
                    transaction.stdin.flush()
                    answers = pool.submit(prepare).result(timeout=30)
                    require(
                        answers == (b"start: ok\n", b"prepare: ok\n") and transaction.poll() is None,
                        "could not lock landed references",
                    )
                except (OSError, TimeoutError) as exc:
                    transaction.kill()
                    raise Refused("Git publication check interrupted") from exc
                try:
                    yield transaction
                finally:
                    # EOF aborts an uncommitted transaction even if the parent dies.
                    transaction.stdin.close()
                    try:
                        transaction.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        transaction.kill()
                        raise Refused("reconcile publication after Git timeout") from None

    def land(self, spec, proof, candidate):
        change, target = spec["change"], spec["target"]
        old, tip = proof["base"], proof["preview"]
        commands = [
            "start",
            f"verify {RULES} {proof['rules']}",
            f"verify {head(change)} {proof['head']}",
            f"verify {artifact(change)} {tip}",
            f"verify {retired(target)}",
            f"update {head(target)} {tip} {old}",
            f"create {receipt(candidate)} {tip}",
        ]
        if spec["method"] == "squash":
            commands.append(f"create {retired(change)} {tip}")
        else:
            commands.append(f"verify {retired(change)}")
        commands.extend(["prepare", "commit", ""])
        # Binary input is essential. A CR in a line protocol can become part of a Git name.
        self.git("update-ref", "--no-deref", "--stdin", data="\n".join(commands).encode())
