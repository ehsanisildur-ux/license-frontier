# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
import hashlib
import json
import re

from genlayer import *


REGISTRY = "https://registry.npmjs.org/"
PACKAGE = re.compile(r"(?:@[a-z0-9][a-z0-9_-]*/)?[a-z0-9][a-z0-9_.-]*")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}")
TOKEN = re.compile(r"[()]|[A-Za-z0-9][A-Za-z0-9.-]*\+?")
OPERATORS = {"AND", "OR", "WITH"}
MAX_ATOMS = 10


def _parse(expression: str) -> tuple:
    if not isinstance(expression, str) or not 1 <= len(expression) <= 256:
        raise ValueError("Invalid license expression length")
    tokens = []
    end = 0
    for match in TOKEN.finditer(expression):
        gap = expression[end:match.start()]
        token = match[0]
        if gap.strip(" \t\r\n") or (not gap and tokens and tokens[-1] not in "()" and token not in "()"):
            raise ValueError("Unsupported license expression syntax")
        tokens.append(token)
        end = match.end()
    if expression[end:].strip(" \t\r\n") or not 1 <= len(tokens) <= 64:
        raise ValueError("Unsupported license expression tokens")

    index = 0

    def peek() -> str:
        return tokens[index] if index < len(tokens) else ""

    def ident(exception: bool = False) -> str:
        nonlocal index
        token = peek()
        label = token.lower()
        if (token in ("", "(", ")") or label.upper() in OPERATORS
                or label in {"unlicensed", "none", "noassertion"}
                or label.startswith(("licenseref-", "additionref-", "documentref-"))
                or (exception and label.endswith("+"))):
            raise ValueError("Expected a license or exception identifier")
        index += 1
        return label

    def term() -> tuple:
        nonlocal index
        if peek() == "(":
            index += 1
            node = disjunction()
            if peek() != ")":
                raise ValueError("Unclosed license expression")
            index += 1
            return node
        label = ident()
        if peek() == "WITH":
            index += 1
            label += " WITH " + ident(exception=True)
        return ("LABEL", label)

    def conjunction() -> tuple:
        nonlocal index
        node = term()
        while peek() == "AND":
            index += 1
            node = ("AND", node, term())
        return node

    def disjunction() -> tuple:
        nonlocal index
        node = conjunction()
        while peek() == "OR":
            index += 1
            node = ("OR", node, conjunction())
        return node

    tree = disjunction()
    if index != len(tokens):
        raise ValueError("Trailing license expression syntax")
    canonical = " ".join(token if token in OPERATORS else token.lower() for token in tokens)
    if len(canonical) > 256:
        raise ValueError("Normalized license expression is too long")
    return tree, canonical


def _antichain(profiles) -> list:
    ordered = sorted(set(profiles), key=lambda profile: (len(profile), sorted(profile)))
    minimal = []
    for profile in ordered:
        if not any(kept <= profile for kept in minimal):
            minimal.append(profile)
    return minimal


def _expand(node: tuple) -> list:
    if node[0] == "LABEL":
        return [frozenset((node[1],))]
    left, right = _expand(node[1]), _expand(node[2])
    if node[0] == "OR":
        return _antichain(left + right)
    return _antichain(a | b for a in left for b in right)


def _labels(node: tuple) -> set:
    if node[0] == "LABEL":
        return {node[1]}
    return _labels(node[1]) | _labels(node[2])


def _satisfies(node: tuple, mask: int, bits: dict) -> bool:
    if node[0] == "LABEL":
        return bool(mask & bits[node[1]])
    if node[0] == "AND":
        return _satisfies(node[1], mask, bits) and _satisfies(node[2], mask, bits)
    return _satisfies(node[1], mask, bits) or _satisfies(node[2], mask, bits)


def _truth_profiles(trees: list, labels: list[str]) -> list:
    bits = {label: 1 << index for index, label in enumerate(labels)}
    accepted = set()
    minimal = []
    for mask in range(1 << len(labels)):
        if all(_satisfies(tree, mask, bits) for tree in trees):
            accepted.add(mask)
            chosen = [label for label in labels if mask & bits[label]]
            if not any((mask ^ bits[label]) in accepted for label in chosen):
                minimal.append(chosen)
    return sorted(minimal, key=lambda profile: (len(profile), profile))


def _acquire(package: str, version: str) -> dict:
    url = REGISTRY + package.replace("/", "%2F") + "/" + version
    response = gl.nondet.web.get(url)
    if response.status != 200:
        raise gl.vm.UserError("Pinned npm release unavailable")
    try:
        if len(response.body) > 524_288:
            raise ValueError("Registry payload too large")
        detail = json.loads(response.body.decode("utf-8"))
        if detail["name"] != package or detail["version"] != version:
            raise ValueError("Wrong package identity")
        _, expression = _parse(detail["license"])
    except (KeyError, TypeError, ValueError):
        raise gl.vm.UserError("Unsupported or mismatched npm license declaration")
    return {"name": package, "version": version, "expression": expression, "source": url}


def _bundle(claims: list) -> tuple:
    trees = [_parse(claim["expression"])[0] for claim in claims]
    labels = sorted(set().union(*(_labels(tree) for tree in trees)))
    if len(labels) > MAX_ATOMS:
        raise gl.vm.UserError("Bundle exceeds ten distinct license labels")
    identity = json.dumps([[claim["name"], claim["version"], claim["expression"]] for claim in claims],
                          separators=(",", ":"))
    return hashlib.sha256(identity.encode()).hexdigest(), trees, labels


class LicenseFrontier(gl.Contract):
    bundles: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.view
    def get_bundle(self, key: str) -> dict | None:
        return json.loads(self.bundles[key]) if key in self.bundles else None

    @gl.public.write
    def extend(self, base_id: str, package: str, version: str) -> dict:
        if len(package) > 120 or not PACKAGE.fullmatch(package) or not VERSION.fullmatch(version):
            raise gl.vm.UserError("Use a package name and exact numeric npm release")
        base = self.get_bundle(base_id) if base_id else {"claims": [], "profiles": [[]]}
        if base is None:
            raise gl.vm.UserError("Unknown base bundle")
        if len(base["claims"]) == 6:
            raise gl.vm.UserError("Bundle already contains six releases")
        if any(old["name"] == package and old["version"] == version for old in base["claims"]):
            raise gl.vm.UserError("Release already present")

        def evidence(claim):
            claims = sorted(base["claims"] + [claim], key=lambda item: (item["name"], item["version"]))
            key, trees, labels = _bundle(claims)
            return key, claims, trees, labels, _parse(claim["expression"])[0]

        def leader():
            claim = _acquire(package, version)
            key, claims, _, _, new_tree = evidence(claim)
            additions = _expand(new_tree)
            profiles = _antichain(frozenset(profile) | added for profile in base["profiles"] for added in additions)
            return json.dumps({"id": key, "claims": claims, "profiles": [sorted(profile) for profile in profiles]})

        def validator(outcome):
            if not isinstance(outcome, gl.vm.Return):
                return False
            try:
                claim = _acquire(package, version)
                key, claims, trees, labels, _ = evidence(claim)
            except gl.vm.UserError:
                return False
            expected = {"id": key, "claims": claims, "profiles": _truth_profiles(trees, labels)}
            return outcome.calldata == json.dumps(expected)

        result = gl.vm.run_nondet_unsafe(leader, validator)
        bundle = json.loads(result)
        self.bundles[bundle["id"]] = result
        return bundle

    @gl.public.view
    def review(self, key: str, allowed: list[str]) -> dict:
        bundle = self.get_bundle(key)
        if bundle is None or len(allowed) > 32:
            raise gl.vm.UserError("Expected a known bundle and at most 32 approved labels")
        approved = set()
        for raw in allowed:
            try:
                node, _ = _parse(raw)
            except ValueError:
                raise gl.vm.UserError("Each approval must be one license or WITH term")
            if node[0] != "LABEL":
                raise gl.vm.UserError("Each approval must be one license or WITH term")
            approved.add(node[1])
        missing = _antichain(frozenset(profile) - approved for profile in bundle["profiles"])
        return {"qualifies": len(missing[0]) == 0, "minimum_missing": len(missing[0]),
                "minimal_additions": [sorted(profile) for profile in missing]}
