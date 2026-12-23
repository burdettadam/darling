"""Fixed inputs and receipt contract for the isolated native publication control."""
import hashlib
import json
import re

REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-generation-fid'
WRITABLE_REF = 'refs/heads/test/sudo-writable-native-1223'
WORKFLOW = 'Native image generation and identity'
WORKFLOW_PATH = '.github/workflows/native-generation-fid.yaml'
MODULE = 'tools/upstream-sudo/image-generation-native'
PROGRAMS = ('tools/install/publish-image-generation.py',
            'tools/install/complete-image-envelope.py', 'cmake/guest-metadata-payloads.py')
SOURCES = PROGRAMS + tuple(MODULE + '/' + name for name in
                          ('spec.py', 'native.py', 'run.py', 'tests.py', 'README.md')) + (WORKFLOW_PATH,)
WRITABLE_AUTHOR = 'tools/upstream-sudo/pam-contracts/publish-writable-fixture.py'
WRITABLE_DRIVER = 'tools/upstream-sudo/pam-contracts/test-published-writable.py'
WRITABLE_SOURCES = (WRITABLE_AUTHOR, WRITABLE_DRIVER, 'tools/upstream-sudo/pam-contracts/test-published-writable.cpp',
                    'tools/upstream-sudo/pam-contracts/check-writable-store.cpp',
                    'tools/upstream-sudo/pam-contracts/ordinary-observer.hpp')
WRITABLE_METADATA = ('writable.json', 'generation.manifest', 'payloads.manifest')
WRITABLE_FEATURES = ('protected_program_copies_match_source', 'writable_protected_publication',
                     'ordinary_projection_seed', 'ordinary_store_resume', 'projection_unchanged')
FEATURES = (
    'actual_native_root_context', 'protected_program_copies_match_source',
    'writable_program_refused_before_publication', 'writable_staging_ancestor_refused',
    'authored_envelope_consumed_by_production_cli', 'first_generation_published_unselected',
    'explicit_guest_metadata_preserved', 'private_native_projection_without_set_id',
    'fresh_payload_inodes_and_declared_aliases', 'literal_symlink_preserved',
    'input_unchanged_by_publication', 'ordinary_actor_identity_independently_observed',
    'ordinary_actor_denied_source_and_generation', 'ordinary_production_cli_refused',
    'source_mutation_does_not_change_published_generation',
    'second_generation_distinct_and_first_retained', 'published_input_bytes_match',
    'all_runtime_qualification_fields_remain_false',
)
UNQUALIFIED = {name: False for name in (
    'runtime_admitted', 'guest_execution_qualified', 'native_backing_access_qualified',
    'indexed_overlay_qualified', 'package_lifecycle_qualified', 'migration_qualified',
    'power_loss_recovery_qualified',
)}
FIRST = b'fixed first native publication payload\n'
SECOND = b'fixed second native publication payload\n'
CONFIG = b'explicitly declared private configuration\n'
LINK = '../literal-target'


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def source_digest(files):
    return digest(encoded(files))


def entry(path, kind='file', uid=124, gid=457, mode='6755', **more):
    return {'path': path, 'type': kind, 'uid': uid, 'gid': gid, 'mode': mode, **more}


def catalogs():
    return {
        'cli': [entry('bin/task-alias')],
        'core': [entry('bin', 'directory', 0, 0, '0755'), entry('bin/task'),
                 entry('private', 'directory', 0, 0, '0755'),
                 entry('private/config', uid=999, gid=888, mode='0000'),
                 entry('link', 'symlink', 501, 502, '0777', target=LINK)],
    }


def validate_native(value, nonce, source_files, uid, gid, *, writable=False):
    """Validate a captured native receipt; this alone does not execute anything."""
    if not isinstance(value, dict) or value.get('kind') != 'darling-native-image-publication-control':
        raise ValueError('Missing native publication control receipt')
    if value.get('nonce') != nonce or value.get('source_files') != source_files:
        raise ValueError('Native result is not bound to this invocation and source')
    if value.get('actor_uid') != uid or value.get('actor_gid') != gid:
        raise ValueError('Native result selected a different ordinary actor')
    if value.get('root_fixture_removed') is not True or value.get('all_children_reaped') is not True:
        raise ValueError('Native cleanup or terminal child observation is incomplete')
    features = WRITABLE_FEATURES if writable else FEATURES
    if set(value.get('features', {})) != set(features) or any(value['features'][key] is not True for key in features):
        raise ValueError('A required native publication observation failed or did not run')
    if writable:
        evidence = value.get('writable_metadata_sha256')
        if (not isinstance(evidence, dict) or set(evidence) != set(WRITABLE_METADATA) or
                any(not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest) for digest in evidence.values())):
            raise ValueError('The writable receipt lacks its exact metadata digests')
    if any(value.get(key) is not False for key in UNQUALIFIED):
        raise ValueError('A wider qualification was promoted')
    if value.get('status') != 'passed':
        raise ValueError('Native component did not pass')
    return True
