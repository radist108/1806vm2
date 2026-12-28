def test_skeleton_imports():
    for mod in ('src.cpu', 'src.boot', 'src.decoder', 'src.rt11', 'src.monitor'):
        __import__(mod)
