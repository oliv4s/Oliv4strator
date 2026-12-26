"""Regression coverage for demand-loaded Markdown references in both clients."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import sync_skills, validate_skills


class SkillReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'canonical'
        self.destination = self.root / 'claude'
        self.skill = self.source / 'fixture-skill'
        self.skill.mkdir(parents=True)
        self.main = self.skill / 'SKILL.md'
        self.main.write_text('---\nname: fixture-skill\ndescription: Fixture methodology.\n---\n'
                             '[Read the method](references/document.md)\n')
        self.reference = self.skill / 'references/document.md'
        self.reference.parent.mkdir()
        self.reference.write_text('# Original fictional method\nCompare observed evidence.\n')
        for module, values in ((sync_skills, {'SOURCE': self.source, 'DESTINATION': self.destination}),
                               (validate_skills, {'SOURCE': self.source, 'CLAUDE': self.destination})):
            context = patch.multiple(module, **values)
            context.start()
            self.addCleanup(context.stop)

    def test_sync_copies_reference_and_validator_detects_drift(self):
        self.assertEqual(sync_skills.sync(), 1)
        self.assertEqual(validate_skills.validate(), [])
        self.reference.write_text('# Updated original method\nAnother observation.\n')
        self.assertTrue(any('referencia Claude' in error for error in validate_skills.validate()))
        sync_skills.sync()
        self.assertEqual(validate_skills.validate(), [])

    def test_missing_reference_is_reported(self):
        sync_skills.sync()
        self.reference.unlink()
        self.assertTrue(any('referencia' in error for error in validate_skills.validate()))

    def test_reference_cannot_escape_skill_directory(self):
        self.main.write_text('---\nname: fixture-skill\ndescription: Fixture methodology.\n---\n'
                             '[Invalid](references/../../outside.md)\n')
        (self.source / 'outside.md').write_text('PRIVATE_FIXTURE')
        sync_skills.sync()
        self.assertTrue(any('referencia fuera' in error for error in validate_skills.validate()))


if __name__ == '__main__':
    unittest.main()
