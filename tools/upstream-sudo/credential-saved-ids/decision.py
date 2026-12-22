#!/usr/bin/env python3
"""Verify the approved development decision without producing guest success."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
DIRECTORY = 'tools/upstream-sudo/credential-saved-ids/'
DECISION = DIRECTORY + 'development-decision.json'
PRODUCER = DIRECTORY + 'decision.py'
APPROVAL = ('Yes, I approve; continue development. I also approve saved-id '
            'development and delegate architecture choice to your best judgement. '
            'proceed with all remaining work.')
RULE = {
    'authority': 'pre-call-effective-uid-zero',
    'unchanged_operand': 4294967295,
    'unprivileged_real': ['unchanged', 'old-real', 'old-effective'],
    'unprivileged_effective': ['unchanged', 'old-real', 'old-effective', 'old-saved'],
    'success_saved': 'resulting-effective-on-every-success',
    'failure': 'complete-tuple-and-associated-state-unchanged',
    'saved_only_real': 'conservative-denial-unmeasured-natively',
}
ROOT_SOURCES = {
    PRODUCER, DIRECTORY + 'inputs.py', DIRECTORY + 'APPROVED-DEVELOPMENT.md', DIRECTORY + 'credential-saved-ids.c',
    DIRECTORY + 'CMakeLists.txt', DIRECTORY + 'README.md',
    'tools/upstream-sudo/run-privilege-contracts.sh', 'tools/upstream-sudo/darling-clang',
    'tools/upstream-sudo/credential-entry-metadata.py',
    'tools/upstream-sudo/contracts/run-contract.sh', 'tools/upstream-sudo/ordinary-ipc/build.sh',
}
EMULATION = 'darling/src/libsystem_kernel/emulation/'
COMPONENT_SOURCES = {
    'src/external/darlingserver': {
        'duct-tape/src/task-credentials.c', 'duct-tape/src/credential-transition.h', 'include/darlingserver/rpc-supplement.h',
        'duct-tape/include/darlingserver/duct-tape/credentials.h',
        'tests/credential-pairs.md',
    },
    'src/external/xnu': {
        EMULATION + 'CMakeLists.txt', EMULATION + 'src/xnu_syscall/bsd/bsd_syscall_table.c',
        *[EMULATION + 'src/xnu_syscall/bsd/impl/unistd/' + name + '.c'
          for name in ('getuid', 'setreuid', 'setregid')],
        *[EMULATION + 'include/xnu_syscall/bsd/impl/unistd/' + name + '.h'
          for name in ('getuid', 'setreuid', 'setregid')],
        'bsd/kern/syscalls.master', 'gen/bsdsyscalls/___setreuid.S', 'gen/bsdsyscalls/___setregid.S',
    },
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def historical_module():
    path = Path(__file__).resolve().parents[1] / 'credential-pairs/review.py'
    specification = importlib.util.spec_from_file_location('historical_saved_id_review', path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def validate_decision(value):
    require(isinstance(value, dict) and value.get('format') == 1 and
            value.get('kind') == 'approved-paired-id-development-decision' and
            value.get('review_status') == 'approved-development' and
            value.get('development_rule_approved') is True and
            value.get('runtime_qualified') is False and value.get('native_target_qualified') is False,
            'A development decision cannot grant native-target or runtime qualification')
    require(value.get('approval') == {
        'kind': 'explicit-user-instruction', 'date': '2026-12-03',
        'scope': 'saved-id-development-and-delegated-architecture', 'text': APPROVAL,
    }, 'The explicit development authorization must remain bound to its scope')
    require(value.get('rule') == RULE, 'The approved development rule changed; review the decision again')
    require(value.get('target_scope') == {
        'implementation': 'general-Darling-task-credentials',
        'measured_native': 'macOS-26.6.1-build-25G76-Darwin-25.6.0-x86_64',
        'advertised-26.4': 'approved-inference-not-native-qualified',
        'arm64': 'unmeasured-not-native-qualified',
        'conformance': 'existing-generated-public-conforming-libsyscall-aliases',
    }, 'The measured native scope cannot be expanded by this decision')
    require(value.get('required_guest_test') == 'guest-credentials.saved-ids' and
            value.get('required_gate') == 'Reviewed saved-ID transition rules',
            'The independent saved-ID runtime requirement must remain explicit')


def receipt(root, source_sha):
    historical = historical_module()
    # This verifies the original observations, unresolved review and source
    # bindings unchanged. The new decision neither edits nor upgrades them.
    previous = historical.receipt(root, source_sha)
    data = historical.committed_bytes(root, source_sha, DECISION)
    value = json.loads(data)
    validate_decision(value)
    require(value.get('historical_review_sha256') == previous['review_ledger_sha256'],
            'The development decision belongs to another historical observation record')
    bindings = value.get('bound_sources')
    require(isinstance(bindings, dict) and set(bindings) == ROOT_SOURCES,
            'Development source bindings are incomplete or unexpected')
    for name, expected in bindings.items():
        content = historical.committed_bytes(root, source_sha, name)
        require(isinstance(expected, str) and re.fullmatch('[a-f0-9]{64}', expected) and
                historical.digest(content) == expected, 'Approved development input changed: ' + name)
    require(historical.committed_bytes(root, source_sha, PRODUCER) == Path(__file__).read_bytes(),
            'The executing decision producer belongs to another source')
    components = value.get('component_bound_sources')
    require(isinstance(components, dict) and set(components) == set(COMPONENT_SOURCES),
            'Approved component source bindings are incomplete or unexpected')
    heads = {}
    for relative, names in COMPONENT_SOURCES.items():
        repository = root / relative
        require(repository.is_dir() and repository.resolve() == repository,
                'Component checkout must be canonical: ' + relative)
        entry = historical.git(root, 'ls-tree', source_sha, '--', relative).decode().strip()
        fields = entry.split()
        require(len(fields) == 4 and fields[0:2] == ['160000', 'commit'] and fields[3] == relative,
                'Expected a committed component gitlink: ' + relative)
        head = fields[2]
        require(historical.git(repository, 'rev-parse', 'HEAD').decode().strip() == head and
                historical.git(repository, 'rev-parse', '--show-toplevel').decode().strip() == str(repository),
                'Component checkout differs from the candidate gitlink: ' + relative)
        require(isinstance(components[relative], dict) and set(components[relative]) == names,
                'Approved component source set changed: ' + relative)
        for name, expected in components[relative].items():
            content = historical.committed_bytes(repository, head, name)
            require(isinstance(expected, str) and re.fullmatch('[a-f0-9]{64}', expected) and
                    historical.digest(content) == expected,
                    'Approved component input changed: ' + relative + '/' + name)
        heads[relative] = head
    return {
        'format': 1, 'kind': 'paired-id-development-decision', 'source_sha': source_sha,
        'review_status': 'approved-development', 'development_rule_approved': True,
        'runtime_qualified': False, 'native_target_qualified': False,
        'decision_sha256': historical.digest(data), 'bound_sources': bindings,
        'component_bound_sources': components, 'component_heads': heads,
        'historical_review_sha256': previous['review_ledger_sha256'],
        'native_evidence': previous['native_evidence'],
        'required_guest_test': value['required_guest_test'], 'required_gate': value['required_gate'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--source-sha', required=True)
    args = parser.parse_args()
    print(json.dumps(receipt(args.source_root, args.source_sha), indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
