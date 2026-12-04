"""Fix 64: ``record`` as a plain identifier inside method bodies.

``record`` is a contextual keyword (JLS 3.8) -- legal as a variable,
parameter, field or method name everywhere outside a record declaration.
parse_block_statement routed EVERY block statement whose first
non-modifier token was ``record`` into parse_class_or_interface_declaration
-> parse_record_declaration -> ``Expected Identifier``.

Real-world shape (GeoServer 2.25.5 src/main/.../vfny/geoserver/global/
Log4JFormatter.java:134-135, CVE-2025-58360 campaign)::

    if (record.getMessage() == null) {
        record.setMessage("null");
    }

``record`` is the ``LogRecord`` parameter -> whole-file JavaSyntaxError
(parse coverage 1101/1102 on the 1545-file sparse tree).

A block statement is a local record declaration ONLY in the shape
``record Identifier`` followed by ``(`` or ``<`` (type parameters before
the record header).  Everything else keeps the identifier meaning.
"""
import unittest

import javalang
from javalang import tree


def _parse(src):
    return javalang.parse.parse(src)


def _method_body_statements(src, method='m'):
    unit = _parse(src)
    cls = unit.types[0]
    for decl in cls.body:
        if isinstance(decl, tree.MethodDeclaration) and decl.name == method:
            return decl.body
    raise AssertionError('method %s not found' % method)


class TestRecordIdentifierInBlocks(unittest.TestCase):
    def test_geoserver_formatter_shape(self):
        # The exact failing shape: parameter named `record`, then a
        # member call / field read on it.
        body = _method_body_statements(
            'class T { String format(LogRecord record, String prefix) {'
            ' if (record.getMessage() == null) { record.setMessage("null"); }'
            ' writer.write(prefix + record.getMessage());'
            ' return record.getMessage(); } }', method='format')
        # if-statement, expression statement (writer.write), return
        self.assertEqual(len(body), 3)
        self.assertIsInstance(body[0], tree.IfStatement)
        self.assertIsInstance(body[2], tree.ReturnStatement)

    def test_record_declaration_still_parses(self):
        body = _method_body_statements(
            'class T { void m() { record Point(int x, int y) { }'
            ' Point p = new Point(1, 2); } }')
        self.assertIsInstance(body[0], tree.RecordDeclaration)
        self.assertEqual(body[0].name, 'Point')
        self.assertEqual([p.name for p in body[0].parameters], ['x', 'y'])
        self.assertIsInstance(body[1], tree.VariableDeclaration)

    def test_generic_record_declaration_still_parses(self):
        body = _method_body_statements(
            'class T { void m() { record Box<T>(T value) implements java.io.Serializable { } } }')
        self.assertIsInstance(body[0], tree.RecordDeclaration)
        self.assertEqual(body[0].name, 'Box')
        self.assertIsNotNone(body[0].type_parameters)
        self.assertEqual(len(body[0].implements), 1)

    def test_local_variable_named_record(self):
        body = _method_body_statements(
            'class T { void m() { LogRecord record = null;'
            ' record = new LogRecord(Level.INFO, "x");'
            ' record.setMessage("y"); } }')
        self.assertIsInstance(body[0], tree.VariableDeclaration)
        self.assertEqual(body[0].declarators[0].name, 'record')
        self.assertIsInstance(body[1], tree.StatementExpression)  # assignment
        self.assertIsInstance(body[2], tree.StatementExpression)  # setMessage

    def test_record_as_lone_expression_statement(self):
        # `record.foo();` -- first token is the identifier, follower is `.`
        body = _method_body_statements(
            'class T { void m(Helper record) { record.foo(); } }')
        self.assertEqual(len(body), 1)
        self.assertIsInstance(body[0], tree.StatementExpression)

    def test_record_type_declaration_at_class_level_unchanged(self):
        unit = _parse('public record Point(int x, int y) { }')
        self.assertIsInstance(unit.types[0], tree.RecordDeclaration)
        nested = _parse('class T { record Inner(int a) { } }')
        self.assertIsInstance(nested.types[0].body[0], tree.RecordDeclaration)


if __name__ == '__main__':
    unittest.main()
