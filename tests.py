import unittest
from main import *

class CheckerTests(unittest.TestCase):
    def test_checker_builds_one_assignment(self):
        formula = Formula(
            variables=("x", "y", "z"),
            clauses=(("x", "y", "z"),),
        )

        self.assertEqual(checker(formula), (0, 0, 1))

    def test_checker_detects_simple_contradiction(self):
        formula = Formula(
            variables=("x",),
            clauses=(
                ("x", "x", "x"),
                ("~x", "~x", "~x"),
            ),
        )

        self.assertEqual(checker(formula), "UNSAT")

    def test_restriction_can_use_more_than_five_variables(self):
        formula = Formula(
            variables=("a", "b", "c", "d", "e", "f", "g"),
            clauses=(("a", "b", "c"),),
        )

        self.assertFalse(
            formula.has_empty_relation_vars(
                ("a", "b", "c", "d", "e", "f"),
                (1, 0, 0, 0, 0, 0),
            )
        )

    def test_a_falsified_clause_becomes_empty(self):
        formula = Formula(
            variables=("x", "y", "z"),
            clauses=(("x", "~y", "z"),),
        )

        self.assertTrue(
            formula.has_empty_relation_vars(("x", "y", "z"), (0, 1, 0))
        )


if __name__ == "__main__":
    unittest.main()
