'''Fix 65: token positions after a Java 15+ text block.

A text block (``"""`` ... ``"""``) is one token that spans several physical
lines.  ``read_text_block`` only advanced ``i``/``j``; ``current_line`` and
``start_of_line`` were never updated for the newlines INSIDE the token, so
every later token in the file was reported ``inner_newlines`` lines too
early (the block comment reader ``read_comment`` always did this bookkeeping).

Real-world shape (Apache Fineract 1.15.0 ``SearchApiResource.java`` and
``SearchReadServiceImpl.java``, CVE-2026-64618 campaign)::

    @POST
    @Path("/advance")
    @Operation(summary = "Adhoc query search", description = \"\"\"
            AdHocQuery search has more search options, it is a POST request,
            it uses request body to send search parameters
            \"\"\")
    public List<AdHocSearchQueryData> advancedSearch(final AdHocQuerySearchRequest request) {

reported ``advancedSearch`` on line 84 instead of 109 (three text blocks,
4 + 9 + 12 inner newlines) -- the sink ``namedParameterJdbcTemplate.query``
249 -> 187.
'''
import os
import unittest

import javalang
from javalang import tokenizer, tree


SRC_TEXTBLOCKS = '''package p;

class C {
    @GET
    @Path("/template")
    @Operation(summary = "Retrive Adhoc Search query template", description = """
            Mandatory Fields

            search?query=000000001
            """)
    public Data template() {
        return null;
    }

    @POST
    @Path("/advance")
    @Consumes({ MediaType.APPLICATION_JSON })
    @Operation(summary = "Adhoc query search", description = """
            AdHocQuery search has more search options, it is a POST request, \\
            it uses request body to send search parameters


            Mandatory fields: entities
            """)
    @RequestBody(required = true)
    public java.util.List<Data> advancedSearch(final AdHocQuerySearchRequest request) {
        final String sql = """
                select a.name as officeName, a.Product as productName
                from m_loan ml
                """;
        return service.search(request, sql);
    }
}
'''


def _lines_of_method(unit, name):
    cls = unit.types[0]
    for decl in cls.body:
        if isinstance(decl, tree.MethodDeclaration) and decl.name == name:
            return decl
    raise AssertionError('method %s not found' % name)


class TestTextBlockPosition(unittest.TestCase):

    def test_method_line_after_text_blocks(self):
        unit = javalang.parse.parse(SRC_TEXTBLOCKS)
        src_lines = SRC_TEXTBLOCKS.splitlines()
        expected = next(i + 1 for i, l in enumerate(src_lines)
                        if 'advancedSearch(' in l)
        decl = _lines_of_method(unit, 'advancedSearch')
        self.assertEqual(decl.position.line, expected)
        # the parameter and the annotations sit on known lines too
        self.assertEqual(decl.parameters[0].position.line, expected)
        # @POST / @Path / @Consumes / @Operation(opening the 2nd text block)
        # / @RequestBody -- the last annotation follows the block's closing line
        self.assertEqual([a.position.line for a in decl.annotations],
                         [15, 16, 17, 18, 25])
        self.assertEqual(decl.annotations[0].name, 'POST')
        self.assertEqual(decl.annotations[-1].name, 'RequestBody')

    def test_method_right_after_first_text_block(self):
        unit = javalang.parse.parse(SRC_TEXTBLOCKS)
        src_lines = SRC_TEXTBLOCKS.splitlines()
        expected = next(i + 1 for i, l in enumerate(src_lines) if 'Data template()' in l)
        decl = _lines_of_method(unit, 'template')
        self.assertEqual(decl.position.line, expected)

    def test_text_block_token_keeps_opening_line_and_column(self):
        tokens = [t for t in tokenizer.tokenize(SRC_TEXTBLOCKS)
                  if isinstance(t, tokenizer.String) and t.value.startswith('"""')]
        # 3 text blocks; each reports the line/column of its opening \"\"\"
        src_lines = SRC_TEXTBLOCKS.splitlines()
        opening = [6, 18, 27]  # physical lines of the three opening """
        # javalang columns are 1-based (i - newline index)
        expected = [(n, src_lines[n - 1].rindex('"""') + 1) for n in opening]
        self.assertEqual([(t.position.line, t.position.column) for t in tokens], expected)

    def test_statements_inside_method_after_inner_text_block(self):
        unit = javalang.parse.parse(SRC_TEXTBLOCKS)
        src_lines = SRC_TEXTBLOCKS.splitlines()
        decl = _lines_of_method(unit, 'advancedSearch')
        ret = decl.body[-1]
        expected = next(i + 1 for i, l in enumerate(src_lines) if 'return service.search' in l)
        self.assertIsInstance(ret, tree.ReturnStatement)
        self.assertEqual(ret.position.line, expected)
        expected_sql = next(i + 1 for i, l in enumerate(src_lines) if 'final String sql' in l)
        self.assertEqual(decl.body[0].position.line, expected_sql)

    def test_single_line_tokens_unchanged(self):
        src = 'class A {\n    int x = "a\\nb"; /* c */ int y = 1; // c\n    int z = 2;\n}\n'
        tokens = [t for t in tokenizer.tokenize(src) if t.value in ('x', 'y', 'z')]
        self.assertEqual([t.position.line for t in tokens], [2, 2, 3])
        lines = src.splitlines()
        self.assertEqual([t.position.column for t in tokens],
                         [lines[1].index(' x ') + 2, lines[1].index(' y ') + 2,
                          lines[2].index(' z ') + 2])

    def test_real_world_fineract_resource_lines(self):
        """Byte-faithful excerpt of Fineract 1.15.0 SearchApiResource.java
        (license header + three swagger text blocks)."""
        src = '''/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.
 */
package org.apache.fineract.portfolio.search.api;

import jakarta.ws.rs.POST;

@Path("/v1/search")
@Component
public class SearchApiResource {

    private final SearchReadService searchReadService;

    @GET
    @Path("/template")
    @Operation(summary = "Retrive Adhoc Search query template", description = """
            Mandatory Fields

            search?query=000000001
            """)
    public AdHocSearchQueryData retrieveAdHocSearchQueryTemplate() {

        return searchReadService.retrieveAdHocQueryTemplate();
    }

    @GET
    @Operation(summary = "Search Resources", description = """
            Example Requests:

            search?query=000000001


            search?query=Petra&resource=clients,groups

            """)
    public List<SearchData> searchData(@QueryParam("query") final String query) {
        return null;
    }

    @POST
    @Path("/advance")
    @Operation(summary = "Adhoc query search", description = """
            AdHocQuery search has more search options, it is a POST request, \\
            it uses request body to send search parameters


            Mandatory fields: entities

            Optional fields:
            """)
    public List<AdHocSearchQueryData> advancedSearch(final AdHocQuerySearchRequest request) {

        return searchReadService.retrieveAdHocQueryMatchingData(request);
    }
}
'''
        unit = javalang.parse.parse(src)
        lines = src.splitlines()
        adv = _lines_of_method(unit, 'advancedSearch')
        expected_adv = next(i + 1 for i, l in enumerate(lines) if 'advancedSearch(' in l)
        self.assertEqual(adv.position.line, expected_adv)
        self.assertEqual(adv.body[0].position.line, expected_adv + 2)
        sd = _lines_of_method(unit, 'searchData')
        expected_sd = next(i + 1 for i, l in enumerate(lines) if 'searchData(' in l)
        self.assertEqual(sd.position.line, expected_sd)
        self.assertEqual(sd.parameters[0].annotations[0].position.line, expected_sd)
        tpl = _lines_of_method(unit, 'retrieveAdHocSearchQueryTemplate')
        expected_tpl = next(i + 1 for i, l in enumerate(lines) if 'retrieveAdHocSearchQueryTemplate()' in l)
        self.assertEqual(tpl.position.line, expected_tpl)


if __name__ == '__main__':
    unittest.main()


CORPUS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'corpus', 'java')


class TestFrozenCorpusPositions(unittest.TestCase):
    """Every method/interface declaration in the frozen Fineract files must
    sit on a physical source line that contains its name (byte-faithful
    1.15.0 files, three swagger text blocks in SearchApiResource and six SQL
    text blocks in SearchReadServiceImpl)."""

    def _check(self, fname):
        path = os.path.join(CORPUS_DIR, fname)
        self.assertTrue(os.path.isfile(path), path)
        with open(path, encoding='utf-8') as fh:
            src = fh.read()
        lines = src.splitlines()
        unit = javalang.parse.parse(src)
        checked = 0
        for _, node in unit.filter(tree.MethodDeclaration):
            text = lines[node.position.line - 1]
            self.assertIn(node.name, text,
                          '%s: %s reported on line %d: %r' % (
                              fname, node.name, node.position.line, text))
            checked += 1
        self.assertGreaterEqual(checked, 3)

    def test_fineract_search_api_resource(self):
        self._check('fineract__SearchApiResource.java')

    def test_fineract_search_read_service_impl(self):
        self._check('fineract__SearchReadServiceImpl.java')
