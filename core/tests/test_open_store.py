"""core.io: a file is opened (a root:// URL downloaded) once per loader call."""
import pandas as pd

from cafpybara.core import io


def frame_file(tmp_path):
    path = str(tmp_path / "a.df")
    pd.DataFrame({"n_split": [2]}).to_hdf(path, key="split")
    for i in range(2):
        pd.DataFrame({"x": [i]}).to_hdf(path, key=f"rec_{i}")
    return path


def count_opens(monkeypatch):
    opened = []
    real = io._new_store
    monkeypatch.setattr(io, "_new_store", lambda file, mode: opened.append(file) or real(file, mode))
    return opened


def test_calls_inside_one_block_share_the_store(tmp_path, monkeypatch):
    path, opened = frame_file(tmp_path), count_opens(monkeypatch)
    with io.open_store(path):
        assert io.get_n_split(path) == 2
        assert io.load_dfs(path, ["rec"])["rec"].x.tolist() == [0, 1]
    assert opened == [path] and not io._OPEN


def test_a_decorated_loader_opens_once_and_closes_on_error(tmp_path, monkeypatch):
    path, opened = frame_file(tmp_path), count_opens(monkeypatch)

    @io.single_open
    def loader(file):
        return io.get_n_split(file), io.load_dfs(file, ["rec"])["rec"].x.sum()

    assert loader(path) == (2, 1)
    assert opened == [path] and not io._OPEN

    @io.single_open
    def broken(file):
        raise KeyError("x")

    try:
        broken(path)
    except KeyError:
        pass
    assert not io._OPEN
