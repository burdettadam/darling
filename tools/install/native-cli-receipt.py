#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify qualification receipts, not runtime admission or guest authority."""
import json
import re
import sys

UNQUALIFIED = (
    'runtime_admitted', 'guest_execution_qualified', 'native_backing_access_qualified',
    'indexed_overlay_qualified', 'package_lifecycle_qualified', 'migration_qualified',
    'power_loss_recovery_qualified', 'selected',
)


def unselected(receipt):
    return type(receipt.get('format')) is int and receipt['format'] == 1 and all(
        receipt.get(key) is False for key in UNQUALIFIED)


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def validate_envelope(receipt, staging_id, declarations, payloads, entries):
    # publication_attempted is the atomic *envelope* rename into the private
    # staging directory. A successful completed input necessarily attempted
    # that rename; it did not publish or select an installed generation.
    if not (unselected(receipt)
            and receipt.get('kind') == 'darling-complete-image-envelope-result'
            and receipt.get('status') == 'completed-unadmitted'
            and receipt.get('completed') is True
            and receipt.get('envelope_written') is True
            and receipt.get('publication_attempted') is True
            and receipt.get('pending_cleanup') == 'published-retained'
            and receipt.get('native_installed_prefix_checked') is True
            and receipt.get('native_root_protection_observed') is False
            and receipt.get('staging_id') == staging_id
            and re.fullmatch(r'[0-9a-f]{32}', staging_id)
            and digest(declarations) and receipt.get('declarations_sha256') == declarations
            and digest(payloads) and receipt.get('payloads_sha256') == payloads
            and digest(receipt.get('image_sha256'))
            and type(entries) is int and entries > 0
            and type(receipt.get('entry_count')) is int and receipt['entry_count'] == entries):
        raise ValueError('Native envelope qualification was incomplete or did not match installed inputs')


def validate_publication(receipt, staging_id, entries):
    if not (unselected(receipt)
            and receipt.get('kind') == 'darling-image-generation-publication'
            and receipt.get('status') == 'published-unselected'
            and receipt.get('published') is True
            and receipt.get('publication_attempted') is True
            and receipt.get('pending_cleanup') == 'published-retained'
            and receipt.get('native_root_protection_observed') is True
            and receipt.get('development_untrusted') is False
            and receipt.get('independent_source_inodes') is True
            and receipt.get('staging_id') == staging_id
            and re.fullmatch(r'[0-9a-f]{32}', staging_id)
            and type(entries) is int and entries > 0
            and type(receipt.get('entries')) is int and receipt['entries'] == entries
            and isinstance(receipt.get('generation_id'), str)
            and re.fullmatch(r'[0-9a-f]{32}', receipt['generation_id'])
            and receipt.get('generation_name') == 'generation-' + receipt['generation_id']
            and digest(receipt.get('manifest_sha256'))
            and receipt['manifest_sha256'] != '0' * 64):
        raise ValueError('Actual CLI publication qualification was incomplete or did not match staging')


def main():
    mode, path, staging_id, entries, *hashes = sys.argv[1:]
    with open(path, encoding='utf-8') as stream:
        receipt = json.load(stream)
    if mode == 'envelope' and len(hashes) == 2:
        validate_envelope(receipt, staging_id, *hashes, int(entries))
    elif mode == 'publication' and not hashes:
        validate_publication(receipt, staging_id, int(entries))
        print(receipt['generation_id'], receipt['manifest_sha256'])
    else:
        raise ValueError('invalid receipt validation command')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError) as error:
        sys.exit(str(error))
