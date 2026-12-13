import json
import re

import pytest


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/license_frontier.py", sdk_version="v0.2.16")


def supply(vm, package, expression, name=None):
    encoded = package.replace("/", "%2F")
    url = f"https://registry.npmjs.org/{encoded}/1.0.0"
    body = {"name": name or package, "version": "1.0.0", "license": expression}
    vm.clear_mocks()
    vm.mock_web(re.escape(url), {"status": 200, "body": json.dumps(body).encode()})


def test_precedence_absorption_and_extension_order(direct_vm, contract, direct_bob):
    expression = "MIT OR GPL-3.0-only AND MPL-2.0"
    supply(direct_vm, "alpha", expression)
    first = contract.extend("", "alpha", "1.0.0")
    assert first["profiles"] == [["mit"], ["gpl-3.0-only", "mpl-2.0"]]
    assert direct_vm.run_validator() is True
    supply(direct_vm, "beta", "MIT AND Zlib")
    with direct_vm.prank(direct_bob):
        second = contract.extend(first["id"], "beta", "1.0.0")
    assert second["profiles"] == [["mit", "zlib"]]
    assert direct_vm.run_validator() is True
    assert contract.review(second["id"], ["Zlib"]) == {
        "qualifies": False, "minimum_missing": 1, "minimal_additions": [["mit"]]}
    assert contract.get_bundle(first["id"]) == first
    reverse_base = contract.extend("", "beta", "1.0.0")
    supply(direct_vm, "alpha", expression)
    assert contract.extend(reverse_base["id"], "alpha", "1.0.0") == second
    with direct_vm.expect_revert("Release already present"):
        contract.extend(second["id"], "alpha", "1.0.0")


def test_exception_is_one_label(direct_vm, contract):
    label = "gpl-2.0-only WITH classpath-exception-2.0"
    supply(direct_vm, "@team/delta", "GPL-2.0-only WITH Classpath-exception-2.0 OR MIT")
    bundle = contract.extend("", "@team/delta", "1.0.0")
    assert bundle["profiles"] == [[label], ["mit"]]
    assert contract.review(bundle["id"], ["GPL-2.0-only"])["minimum_missing"] == 1
    assert contract.review(bundle["id"], [label])["qualifies"] is True
    with direct_vm.expect_revert("Each approval must be one license or WITH term"):
        contract.review(bundle["id"], ["MIT OR GPL-2.0-only"])


def test_reacquisition_rejects_different_evidence_and_incomplete_profiles(direct_vm, contract):
    supply(direct_vm, "alpha", "MIT OR Apache-2.0")
    bundle = contract.extend("", "alpha", "1.0.0")
    supply(direct_vm, "alpha", "  mit   OR apache-2.0  ")
    assert direct_vm.run_validator() is True
    assert direct_vm.run_validator(leader_result=json.dumps({**bundle, "profiles": [["mit"]]})) is False
    supply(direct_vm, "alpha", "MIT OR Apache-2.0 OR (MIT AND Zlib)")
    assert direct_vm.run_validator() is False  # Redundant alternative still changes the evidence.


@pytest.mark.parametrize("invalid", [None, "SEE LICENSE IN COPYING", "UNLICENSED", "MIT WITH", "MIT OR (Zlib", "MIT+OR Zlib"])
def test_rejects_missing_or_unsupported_declarations(direct_vm, contract, invalid):
    supply(direct_vm, "alpha", invalid)
    with direct_vm.expect_revert("Unsupported or mismatched npm license declaration"):
        contract.extend("", "alpha", "1.0.0")


def test_registry_identity_and_atom_bound(direct_vm, contract):
    supply(direct_vm, "alpha", "MIT", name="different")
    with direct_vm.expect_revert("Unsupported or mismatched npm license declaration"):
        contract.extend("", "alpha", "1.0.0")
    supply(direct_vm, "alpha", " OR ".join(f"label-{i}" for i in range(11)))
    with direct_vm.expect_revert("Bundle exceeds ten distinct license labels"):
        contract.extend("", "alpha", "1.0.0")
