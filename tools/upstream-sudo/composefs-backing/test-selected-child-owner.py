#!/usr/bin/env python3
"""Focused selected fork child ownership checks, without a guest simulation."""
import copy
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest


spec = importlib.util.spec_from_file_location('selected_child_owner_server', Path(__file__).with_name('server.py'))
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class SelectedChildOwnerTests(unittest.TestCase):
    def setUp(self):
        self.actor = SimpleNamespace(pid=41, pidfd=8, launchd_pid=43, launchd_pidfd=9)
        self.owner = object.__new__(server.SelectedForkReplacementImageMemoryOwner)
        self.owner._actor = None
        self.owner.proof = None
        self.owner.source_fd = 7
        self.owner.source_identity = [1, 2]
        self.owner.source_reference = {'bytes': 3, 'sha256': 'a' * 64}
        self.owner.identity = (10, 11)
        self.owner._initial_scope = 'selected-fork-initial-image'
        self.owner._supervisor_actor = object()
        self.owner.selected_actor = self.actor
        self.actor.process_identity = 101
        self.initial = {'format': 1, 'scope': 'selected-fork-initial-image',
            'actor_pid': 41, 'child_pid': 43, 'source_identity': [1, 2],
            'source_executable': self.owner.source_reference,
            'supervisor_source_retired': True, 'supervisor_channel_retired': True,
            'supervisor_memory_retired': True, 'actor_channel_eof': True,
            'channel_inode': 12,
            'request': {'format': 1, 'child_pid': 43,
                        'process_identity': 101, 'image_sequence': 0}}

    def test_accepts_exact_retained_child(self):
        self.owner.bind_selected_initial(self.owner._supervisor_actor, self.initial)
        self.assertEqual(self.owner.proof['child_pid'], 43)
        self.assertEqual(self.owner.proof['process_identity'], 101)

    def test_rejects_original_child_and_changed_identity(self):
        for field, altered in (('child_pid', 42), ('process_identity', 102)):
            with self.subTest(field=field):
                initial = copy.deepcopy(self.initial)
                initial['request'][field] = altered
                with self.assertRaises(ValueError):
                    self.owner.bind_selected_initial(self.owner._supervisor_actor, initial)
                self.assertIsNone(self.owner.proof)

    def test_rejects_ordinary_profile_and_repeated_binding(self):
        initial = copy.deepcopy(self.initial)
        initial['scope'] = 'initial-selected-image'
        with self.assertRaises(ValueError):
            self.owner.bind_selected_initial(self.owner._supervisor_actor, initial)
        self.owner.bind_selected_initial(self.owner._supervisor_actor, self.initial)
        with self.assertRaises(ValueError):
            self.owner.bind_selected_initial(self.owner._supervisor_actor, self.initial)


if __name__ == '__main__':
    unittest.main()
