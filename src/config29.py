"""Трансляция учебного языка варианта 29 в XML."""

import argparse
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal, DecimalException, localcontext
from operator import add, mul, sub, truediv
from pathlib import Path

from lark import Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import VisitError

PARSER = Lark.open(
    "variant29.lark",
    rel_to=__file__,
    parser="lalr",
    propagate_positions=True,
    maybe_placeholders=False,
)
CALCULATION_PRECISION = 28


class ConfigError(ValueError):
    """Ошибка исходной конфигурации."""


def calculate(operation, *operands):
    """Проверить операнды и выполнить числовую операцию."""
    if not all(isinstance(value, (int, Decimal)) for value in operands):
        raise ConfigError("арифметика требует числовых операндов")
    try:
        return operation(*operands)
    except ZeroDivisionError as error:
        raise ConfigError("деление на ноль") from error
    except DecimalException as error:
        raise ConfigError("недопустимая числовая операция") from error


def divide_numbers(left, right):
    """Вычислить частное в десятичной арифметике."""
    if not right:
        raise ZeroDivisionError
    return Decimal(left) / Decimal(right)


def sqrt_number(value):
    """Найти квадратный корень неотрицательного числа."""
    if value.is_signed() and value:
        raise ConfigError("sqrt требует неотрицательного числа")
    return value.sqrt()


@v_args(inline=True)
class Evaluator(Transformer):
    """Вычислить дерево Lark в порядке следования объявлений."""

    def __init__(self):
        super().__init__()
        self.constants = {}

    def start(self, *items):
        return items[-1]

    def definition(self, name, value):
        if name in self.constants:
            raise ConfigError(f"константа «{name}» уже определена")
        self.constants[name] = value

    def reference(self, name):
        try:
            return self.constants[name]
        except KeyError as error:
            raise ConfigError(f"неизвестная константа «{name}»") from error

    def entry(self, name, value):
        return str(name), value

    def dictionary(self, *entries):
        result = {}
        for name, value in entries:
            if name in result:
                raise ConfigError(f"повторяющийся ключ «{name}»")
            result[name] = value
        return result

    def number(self, token):
        return int(token, base=16)

    def decimal_number(self, token):
        return int(token, base=10)

    def expression(self, value):
        return value

    def add(self, left, right):
        return calculate(add, left, right)

    def subtract(self, left, right):
        return calculate(sub, left, right)

    def multiply(self, left, right):
        return calculate(mul, left, right)

    def divide(self, left, right):
        return calculate(divide_numbers, left, right)

    def named_operation(self, name, value):
        if name != "sqrt":
            raise ConfigError(f"неизвестная операция «{name}»")
        return self.square_root(value)

    def square_root(self, value):
        return calculate(lambda number: sqrt_number(Decimal(number)), value)


def parse_config(source):
    """Разобрать конфигурацию и вычислить константные выражения."""
    try:
        tree = PARSER.parse(source)
        with localcontext() as context:
            context.prec = CALCULATION_PRECISION
            return Evaluator().transform(tree)
    except UnexpectedInput as error:
        context = error.get_context(source).rstrip()
        raise ConfigError(
            f"синтаксическая ошибка, строка {error.line}, "
            f"столбец {error.column}\n{context}"
        ) from error
    except VisitError as error:
        location = error.obj.meta
        raise ConfigError(
            f"строка {location.line}, столбец {location.column}: "
            f"{error.orig_exc}"
        ) from error


def render_xml(value):
    """Преобразовать вычисленное значение в XML с корнем config."""
    root = ET.Element("config")
    write_value(root, value)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def write_value(element, value):
    """Заполнить XML-элемент числом или дочерними элементами словаря."""
    if isinstance(value, dict):
        for name, item in value.items():
            write_value(ET.SubElement(element, name), item)
    elif isinstance(value, Decimal):
        element.text = format(value, "f")
        if "." in element.text:
            element.text = element.text.rstrip("0").rstrip(".")
    else:
        element.text = str(value)


def main(argv=None):
    """Прочитать файл UTF-8 по ключу -i и вывести XML."""
    parser = argparse.ArgumentParser(description="Конфигурация → XML")
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="входной файл UTF-8"
    )
    args = parser.parse_args(argv)
    try:
        xml = render_xml(parse_config(args.input.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ConfigError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    print(xml)
    return 0


if __name__ == "__main__":
    sys.exit(main())
