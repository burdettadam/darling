"""Acceptance ownership evidence. This module does not run guest operations."""

import hashlib
import importlib.util
import json
from pathlib import Path
import stat
from .phase import output_digest


def guest_stat_evidence(work):
    """Compare the sealed direct guest output with the validated fixture selection."""
    stage = 'direct-contracts/account-stage/manifest.json'
    paths = 'direct-contracts/results/pam-metadata-paths.txt'
    expected = 'direct-contracts/results/pam-metadata-expected.txt'
    observed = 'direct-contracts/logs/pam-metadata.log'
    checksums = {name: output_digest(work, name) for name in (stage, paths, expected, observed)}
    if None in checksums.values():
        raise ValueError('Missing direct guest stat evidence')
    spec = importlib.util.spec_from_file_location('guest_stat_inputs', Path(__file__).resolve().parents[1].joinpath('pam_fixture_metadata.py'))
    metadata = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metadata)
    manifest = json.loads((work / stage).read_text())
    names, text = metadata.direct_stat_request(manifest)
    if (work / paths).read_bytes() != ('\n'.join(names) + '\n').encode():
        raise ValueError('Guest stat paths differ from the account stage')
    wanted = text.encode()
    if (work / expected).read_bytes() != wanted:
        raise ValueError('Guest stat expectations differ from the account stage')
    actual = (work / observed).read_bytes()
    if actual != wanted:
        message = 'Guest account metadata: ' + '; '.join(metadata.metadata_differences(wanted, actual))
        # The stopped-prefix installation receipt describes native owners only.
        # Correlate the independent read-only guest observation on failure.
        # This never changes the result or supplies missing guest evidence.
        try:
            native = json.loads((work / 'direct-contracts/logs/pam-account-native-metadata.json').read_text())
            correlation = metadata.native_owner_correlation(wanted, actual, native)
            if correlation is not None and correlation[0]:
                mismatched, matched = correlation
                message += f'; {matched}/{mismatched} guest owner mismatches match installed native owners'
        except (OSError, ValueError, TypeError):
            pass
        raise ValueError(message)
    return checksums

def ownership_evidence(work, source_sha, run_id, receipt_hash):
    """Require the actual stopped backing and mode-selection observations."""
    checksums = {}

    def read(name, json_value=True):
        checksum = output_digest(work, name)
        if checksum is None:
            raise ValueError('Ownership evidence is absent: ' + name)
        checksums[name] = checksum
        content = (work / name).read_text()
        return json.loads(content) if json_value else content.strip()

    names = ('build', 'stop-initialized', 'mode-selection', 'mode-startup', 'prepare-persistence',
        'prepare-copy-up', 'stop-prepared', 'backing-prepared', 'restart', 'configure', 'ctest',
        'stop-verified', 'backing-verified', 'links-selection', 'prepare-copy-up-links',
        'links-backing-prepared', 'links-backing-verified', 'mount-startup', 'mount-restarted')
    for name in names:
        if read('results/ownership-' + name + '.status', False) != '0':
            raise ValueError('Ownership execution stage did not pass: ' + name)
    read('privilege-contracts/results/probes.sha256', False)
    root = 'privilege-contracts/results/'
    before = read(root + 'ownership-lower-before.json')
    selected = read(root + 'ownership-mode-selection.json')
    prepared = read(root + 'ownership-backing-prepared.json')
    verified = read(root + 'ownership-backing-verified.json')
    if any(not isinstance(value, dict) for value in (before, selected, prepared, verified)):
        raise ValueError('Single copy-up requires complete receipt records')
    guest = '/opt/darling-ownership-contracts/lower'

    def identity(record):
        fields = ('st_dev', 'st_ino')
        if not isinstance(record, dict) or any(
                type(record.get(key)) is not int or record[key] < 0 for key in fields):
            raise ValueError('Copy-up evidence lacks a native device and inode')
        return tuple(record[key] for key in fields)

    lower = before.get('lower', {})
    lower_id = identity(lower)
    upper = prepared.get('upper_identity')
    upper_id = identity(upper)
    if set(upper) != {'st_dev', 'st_ino'} or upper_id == lower_id:
        raise ValueError('Single copy-up requires a distinct upper object')
    if (before.get('format') != 1 or before.get('runtime') != '/usr/libexec/darling' or
            before.get('guest') != guest or before.get('guest_ownership_qualified') is not False or
            type(lower.get('st_nlink')) is not int or lower['st_nlink'] != 1 or
            lower.get('st_size') != len(b'Darling copy-up lower payload.\n') or
            (lower.get('st_uid'), lower.get('st_gid'), lower.get('st_mode'), lower.get('sha256')) !=
            (0, 0, stat.S_IFREG | 0o666, hashlib.sha256(b'Darling copy-up lower payload.\n').hexdigest())):
        raise ValueError('Ownership lower-object receipt does not describe the required native fixture')
    mode = selected.get('selected_mode')
    wanted_selection = {'format': 1, 'guest': guest, 'prefix': str(work / 'privilege-contracts/prefix'),
        'selected_mode': mode, 'upper_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}
    path = Path(__file__).resolve().parents[1].joinpath('ownership-persistence') / 'backing.py'
    spec = importlib.util.spec_from_file_location('ownership_mounted_results', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    if selected != wanted_selection or mode not in producer.OVERLAY_MODES:
        raise ValueError('Ownership evidence lacks the exact initial overlay selection and upper absence')
    if identity(verified.get('upper_identity')) != upper_id:
        raise ValueError('Single copy-up upper object changed across restart')
    wanted_after = {'format': 1, 'filesystem_mode': mode, 'guest': guest,
        'upper_identity': upper,
        'selection_sha256': hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest(),
        'lower_unchanged': True, 'distinct_upper_present': True,
        'upper_sha256': hashlib.sha256(b'Darling copy-up modified payload.\n').hexdigest(),
        'guest_ownership_qualified': False}
    if prepared != verified or prepared != wanted_after:
        raise ValueError('Ownership backing observations differ, omit copy-up or identify another mode selection')
    links_guest = '/opt/darling-ownership-contracts/links'
    links_before = read(root + 'ownership-links-lower-before.json')
    links_selected = read(root + 'ownership-links-selection.json')
    links_prepared = read(root + 'ownership-links-backing-prepared.json')
    links_verified = read(root + 'ownership-links-backing-verified.json')
    if any(not isinstance(value, dict) for value in (links_before, links_selected, links_prepared, links_verified)):
        raise ValueError('Hard-link evidence must contain complete receipt records')

    def pair(value, second, payload, *, exact_links=True):
        if not isinstance(value, dict) or set(value) != {'source', second}:
            raise ValueError('Hard-link evidence omits one required name')
        first, other = value['source'], value[second]
        fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns')
        if (not isinstance(first, dict) or first != other or
                any(type(first.get(field)) is not int or first[field] < 0 for field in fields) or
                not stat.S_ISREG(first['st_mode']) or first['st_nlink'] < 2 or
                (exact_links and first['st_nlink'] != 2) or
                first['st_size'] != len(payload) or first.get('sha256') != hashlib.sha256(payload).hexdigest()):
            raise ValueError('Hard-link evidence describes separate objects or wrong bytes')
        return first

    fixture_root = links_before.get('root')
    directory = links_before.get('directory', {})
    if (not isinstance(fixture_root, dict) or not isinstance(directory, dict) or
            set(fixture_root) != {'st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode'} or
            any(type(v) is not int for v in fixture_root.values()) or
            (fixture_root['st_uid'], fixture_root['st_gid'], fixture_root['st_mode']) !=
            (0, 0, stat.S_IFDIR | 0o755) or fixture_root['st_dev'] != directory.get('st_dev') or
            fixture_root['st_ino'] == directory.get('st_ino')):
        raise ValueError('Missing or invalid copy-up fixture root')
    if (links_before.get('format') != 1 or links_before.get('runtime') != '/usr/libexec/darling' or
            links_before.get('guest') != links_guest or links_before.get('guest_ownership_qualified') is not False or
            (directory.get('st_uid'), directory.get('st_gid'), directory.get('st_mode')) !=
            (0, 0, stat.S_IFDIR | 0o777)):
        raise ValueError('Hard-link lower receipt does not identify the trusted writable-parent fixture')
    lower_pair = pair(links_before.get('lower'), 'alias', b'Darling copy-up lower payload.\n')
    if (lower_pair['st_uid'], lower_pair['st_gid'], lower_pair['st_mode']) != (0, 0, stat.S_IFREG | 0o666):
        raise ValueError('Hard-link lower files lack the original trusted owner/mode')
    wanted_links_selection = {'format': 1, 'guest': links_guest, 'prefix': str(work / 'privilege-contracts/prefix'),
        'selected_mode': mode, 'upper_names_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(links_before, sort_keys=True).encode()).hexdigest(),
        'mode_selection_sha256': hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}
    if links_selected != wanted_links_selection:
        raise ValueError('Hard-link receipts lack the exact initial names and mode selection')
    upper_pairs = []
    for observed in (links_prepared, links_verified):
        upper_pair = pair(observed.get('upper'), 'renamed', b'Darling copy-up modified payload.\n', exact_links=False)
        if identity(upper_pair) == identity(lower_pair):
            raise ValueError('Hard-link upper receipt aliases the lower object')
        wanted_links_after = {'format': 1, 'guest': links_guest, 'filesystem_mode': mode,
            'selection_sha256': hashlib.sha256(json.dumps(links_selected, sort_keys=True).encode()).hexdigest(),
            'lower_unchanged': True, 'distinct_upper_pair_present': True, 'upper': observed['upper'],
            'guest_ownership_qualified': False}
        if observed != wanted_links_after:
            raise ValueError('Hard-link preservation has incomplete backing evidence')
        upper_pairs.append({key: value for key, value in upper_pair.items() if key != 'st_nlink'})
    if len({lower_id, upper_id, identity(lower_pair), identity(upper_pairs[0])}) != 4:
        raise ValueError('Single and linked copy-up fixtures share a backing object')
    if upper_pairs[0] != upper_pairs[1]:
        raise ValueError('The observed upper object changed across restart')
    producer.check_declarations(links_before.get('declarations'))
    checksums.update(producer.verify_mounted(work, source_sha, run_id, receipt_hash, selected))
    return checksums
