"""형식 검증만 검사한다. 실제 임베딩 모델은 호출하지 않는다."""
import unittest
from scripts.check_embeddings import validate_vectors


class EmbeddingShapeTests(unittest.TestCase):
    def test_valid_dimension_is_observed(self):
        self.assertEqual(validate_vectors({'embeddings': [[1.0, 0.0, 0.1], [0.0, 0.2, 0.1]]},2),3)

    def test_count_mismatch(self):
        with self.assertRaises(ValueError):
            validate_vectors({'embeddings': [[1]]},2)

    def test_bad_dimensions(self):
        for vectors in [[[], []], [[1], [1, 2]]]:
            with self.assertRaises(ValueError):
                validate_vectors({'embeddings': vectors},2)

    def test_non_numeric_or_non_finite(self):
        for value in [True, '1', float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                validate_vectors({'embeddings': [[value]]},1)

    def test_all_zero(self):
        with self.assertRaises(ValueError):
            validate_vectors({'embeddings': [[0.0, 0.0]]},1)

    def test_missing_field(self):
        with self.assertRaises(ValueError):
            validate_vectors({},1)


if __name__ == '__main__':
    unittest.main()
