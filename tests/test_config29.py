"""Проверки грамматики, вычислений, XML и интерфейса CLI."""

import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from src.config29 import ConfigError, parse_config, render_xml

ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_comments_nested_dictionaries_and_constants(self):
        source = """
          * комментарий с отступом
          (define zero 0x0);
          (define data [leading => 0X000a, empty => [], zero => .{zero}.]);
          {{!--
            [невалидное содержимое] * комментарий
          --}}
          [Outer => .{data}., empty => [],]
        """
        self.assertEqual(
            parse_config(source),
            {"Outer": {"leading": 10, "empty": {}, "zero": 0}, "empty": {}},
        )

    def test_operations(self):
        cases = {
            ".{+ 0xF 1}.": "16",
            ".{- 0x1 3}.": "-2",
            ".{* 0xA .{+ 1 2}.}.": "30",
            ".{/ 0x5 0x2}.": "2.5",
            ".{sqrt() 0x51}.": "9",
            ".{sqrt 0x4}.": "2",
            "(define sqrt 0x7); .{sqrt}.": "7",
            ".{sqrt() 0x2}.": "1.414213562373095048801688724",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                xml = render_xml(parse_config(source))
                self.assertEqual(ET.fromstring(xml).text, expected)

    def test_syntax_errors(self):
        for source in (
            "10", "0xGG", "[bad_key => 0x1]", "[a => 0x1 b => 0x2]",
            "[a => 0x1", ".{+ 0x1}.", "(define a 0x1) 0x2",
            "{{!-- Закрывающий маркер отсутствует",
            ".{unknown(0x1)}.",
        ):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "строка .*столбец"):
                    parse_config(source)

    def test_evaluation_errors(self):
        cases = {
            ".{missing}.": "неизвестная константа",
            "(define a .{b}.); (define b 0x1); .{a}.": "неизвестная",
            "(define a 0x1); (define a 0x2); .{a}.": "уже определена",
            "[a => 0x1, a => 0x2]": "повторяющийся ключ",
            ".{/ 0x1 0x0}.": "деление на ноль",
            ".{sqrt .{- 1 2}.}.": "неотрицательного",
            "(define a []); .{+ a 1}.": "числовых",
        }
        for source, message in cases.items():
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, message):
                    parse_config(source)

    def test_xml_structure_and_order(self):
        result = render_xml(parse_config("[B => [c => 0x1], A => 0x2]"))
        root = ET.fromstring(result)
        self.assertEqual(root.tag, "config")
        self.assertEqual([entry.tag for entry in root], ["B", "A"])
        self.assertEqual(root.findtext("B/c"), "1")
        self.assertEqual(root.findtext("A"), "2")


class CliTests(unittest.TestCase):
    def invoke(self, path, flag="--input"):
        return subprocess.run(
            [sys.executable, str(ROOT / "src/config29.py"), flag, str(path)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_read_examples_and_write_xml_to_stdout(self):
        for file, key, expected in (
            ("network.cfg", "server/port", "8081"),
            ("greenhouse.cfg", "climate/lower", "21"),
        ):
            with self.subTest(file=file):
                result = self.invoke(ROOT / "examples" / file, "-i")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(
                    ET.fromstring(result.stdout).findtext(key), expected
                )

    def test_invalid_or_missing_input_writes_only_stderr(self):
        with tempfile.TemporaryDirectory() as directory:
            invalid = Path(directory) / "некорректный файл.cfg"
            invalid.write_text("[ключ => 0x1]", encoding="utf-8")
            for path in (invalid, invalid.with_suffix(".missing")):
                with self.subTest(path=path):
                    result = self.invoke(path)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Ошибка", result.stderr)


if __name__ == "__main__":
    unittest.main()
