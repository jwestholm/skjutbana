"""Compact console output must retain complete audit-compatible game events."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from content.games.light_targets_game import _log_event


class Tests(unittest.TestCase):
    def test_large_target_is_saved_but_not_dumped_to_console(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'pang.log';console=io.StringIO()
            event=dict(owner='test',token=7,objects=[dict(entity_id='item'+str(i),geometry=[1,2,3,4]) for i in range(100)])
            with patch.dict('os.environ',{'SKJUTBANA_PANG_LOG':str(path),'SKJUTBANA_PANG_DEBUG':'0'}),contextlib.redirect_stdout(console):
                _log_event('TARGET',event,summary='Badrum | spelare 1 | redo')
                _log_event('PRESENTED',dict(owner='test',token=7,wall_ts=123.))
            self.assertEqual(console.getvalue(),'[PANG] Badrum | spelare 1 | redo\n')
            lines=path.read_text().splitlines();self.assertEqual(len(lines),2)
            self.assertEqual(json.loads(lines[0].removeprefix('[LAMP-TARGET] ')),event)
            self.assertEqual(json.loads(lines[1].removeprefix('[LAMP-PRESENTED] '))['wall_ts'],123.)
    def test_verbose_console_is_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as root:
            console=io.StringIO();event=dict(owner='test',source='OBJECT',shot_id=41,outcome='UNKNOWN')
            with patch.dict('os.environ',{'SKJUTBANA_PANG_LOG':str(Path(root)/'pang.log'),'SKJUTBANA_PANG_DEBUG':'1'}),contextlib.redirect_stdout(console):
                _log_event('RESULT',event,summary='osäkert')
            self.assertEqual(json.loads(console.getvalue().removeprefix('[LAMP-RESULT] ')),event)
    def test_result_file_remains_compatible_with_independent_score_audit(self):
        from automation.light_targets_score import score
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);path=root/'pang.log';truth=root/'truth.jsonl'
            truth.write_text(json.dumps(dict(owner='test',shot_id=41,expected='MISS'))+'\n')
            with patch.dict('os.environ',{'SKJUTBANA_PANG_LOG':str(path),'SKJUTBANA_PANG_DEBUG':'0'}),contextlib.redirect_stdout(io.StringIO()):
                _log_event('RESULT',dict(owner='test',source='OBJECT',shot_id=41,outcome='MISS'))
            result=score(path,truth)
            self.assertEqual(result['false_awards'],0)
            self.assertEqual(result['correct'],1)


if __name__=='__main__':unittest.main()
