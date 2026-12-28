import unittest


class TestSkeleton(unittest.TestCase):
    def test_skeleton_imports(self):
        for mod in ("src.cpu", "src.boot", "src.decoder", "src.rt11", "src.monitor"):
            __import__(mod)


if __name__ == "__main__":
    unittest.main()