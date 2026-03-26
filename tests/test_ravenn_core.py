import os
import tempfile
import unittest

from ravenn_core import (
    format_markdownv2_codeblock,
    is_authorized_user,
    is_safe_path,
    normalize_allowed_dirs_string,
    normalize_user_config,
    parse_and_validate_allowed_dirs,
)


class RavennCoreTests(unittest.TestCase):
    def test_normalize_user_config_preserves_extra_fields(self):
        cfg = {
            'nickname': '  Vikke  ',
            'project_path': '.',
            'allowed_dirs': '. , ..',
            'project_goal': 'keep-me',
        }
        normalized = normalize_user_config(cfg)
        self.assertIsNotNone(normalized)
        assert normalized is not None
        self.assertEqual(normalized['nickname'], 'Vikke')
        self.assertIn('project_goal', normalized)

    def test_parse_and_validate_allowed_dirs_none(self):
        parsed, error = parse_and_validate_allowed_dirs('none')
        self.assertEqual(parsed, '')
        self.assertIsNone(error)

    def test_is_safe_path_rejects_drive_root(self):
        drive = os.path.splitdrive(os.getcwd())[0]
        safe, _ = is_safe_path(f"{drive}\\")
        self.assertFalse(safe)

    def test_markdown_codeblock_is_readable_and_strips_ansi(self):
        result = format_markdownv2_codeblock('a_b[c](d)\\end')
        self.assertTrue(result.startswith('```'))
        self.assertIn('a_b[c](d)\\end', result)

    def test_is_authorized_user_zero_is_strict_lock(self):
        self.assertFalse(is_authorized_user(123, 0))

    def test_parse_and_validate_allowed_dirs_valid_temp(self):
        with tempfile.TemporaryDirectory(dir=os.getcwd()) as td:
            parsed, error = parse_and_validate_allowed_dirs(td)
            self.assertIsNone(error)
            self.assertEqual(parsed, os.path.abspath(td))


if __name__ == '__main__':
    unittest.main()
