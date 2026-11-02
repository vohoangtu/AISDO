import asyncio
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from app.rl_trainer import RLTrainerEngine


class RLLifecycleSecurityTests(unittest.TestCase):
    def test_cancellation_drains_writer_before_allowing_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            trainer = RLTrainerEngine(directory)
            target = Path(directory) / 'project' / 'checkpoints'
            target.mkdir(parents=True)
            entered, release, drained = threading.Event(), threading.Event(), threading.Event()

            def blocked_storage(project_id):
                entered.set()
                if not release.wait(5):
                    raise RuntimeError('test writer deadline')
                return str(target)

            with patch.object(trainer, 'format_dpo_preference_dataset', return_value=[{'prompt': 'private'}]), \
                 patch.object(trainer, '_get_checkpoints_dir', side_effect=blocked_storage), \
                 patch.object(trainer, 'create_adapter_checkpoint') as checkpoint, \
                 patch.object(trainer, 'activate_adapter') as activate:
                result = asyncio.run(trainer.trigger_training_job('project'))
                self.assertTrue(result['success'])
                self.assertTrue(entered.wait(2))
                def drain():
                    trainer.cancel_and_wait('project')
                    drained.set()
                waiter = threading.Thread(target=drain)
                waiter.start()
                try:
                    self.assertTrue(trainer._cancel_events['project'].wait(2))
                    self.assertFalse(drained.is_set())
                finally:
                    release.set()
                    waiter.join(5)
                self.assertTrue(drained.is_set())
                self.assertNotIn('project', trainer._jobs)
                checkpoint.assert_not_called()
                activate.assert_not_called()

    def test_cancel_without_worker_is_safe(self):
        trainer = RLTrainerEngine()
        trainer.cancel_and_wait('absent')
        self.assertEqual(trainer._threads, {})

    def test_failed_thread_start_does_not_leave_an_unjoinable_worker(self):
        trainer = RLTrainerEngine()
        with patch.object(trainer, 'format_dpo_preference_dataset', return_value=[{'prompt': 'private'}]), \
             patch('app.rl_trainer.threading.Thread.start', side_effect=RuntimeError('unavailable')):
            result = asyncio.run(trainer.trigger_training_job('project'))
        self.assertFalse(result['success'])
        trainer.cancel_and_wait('project')
        self.assertEqual(trainer._threads, {})
