import json

import pytest

from may_cinema.core import engines, storage


def test_storage_pointer_routes_models_and_supports_bom(tmp_path, monkeypatch):
    legacy = tmp_path / 'MayCinema'
    legacy.mkdir()
    destination = tmp_path / 'other-drive'
    (legacy / 'storage.json').write_text(json.dumps({'root': str(destination)}), encoding='utf-8-sig')
    monkeypatch.delenv('MAY_DATA_DIR', raising=False)
    monkeypatch.setattr(engines, 'bootstrap_dir', lambda: legacy)
    assert engines.data_dir() == destination
    assert engines.model_dir() == destination / 'models'


def test_move_models_checks_files_then_updates_pointer(tmp_path, monkeypatch):
    root = tmp_path / 'appdata'
    source = root / 'models'
    (source / 'translation').mkdir(parents=True)
    (source / 'translation/weights.bin').write_bytes(b'complete weights')
    monkeypatch.setattr(storage, 'model_dir', lambda: source)
    monkeypatch.setattr(storage, 'data_dir', lambda: root)
    target = storage.relocate_models(tmp_path / 'another-drive', lambda *_: None)
    assert (target / 'translation/weights.bin').read_bytes() == b'complete weights'
    assert not source.exists()
    assert json.loads((root / 'model-storage.json').read_text())['root'] == str(target)


def test_move_refuses_nested_or_nonempty_destination(tmp_path, monkeypatch):
    source = tmp_path / 'old/models'
    source.mkdir(parents=True)
    (source / 'weights').write_bytes(b'keep')
    monkeypatch.setattr(storage, 'model_dir', lambda: source)
    with pytest.raises(ValueError):
        storage.relocate_models(source / 'inside', lambda *_: None)
    other = tmp_path / 'other/models'
    other.mkdir(parents=True)
    (other / 'existing').write_bytes(b'do not overwrite')
    with pytest.raises(ValueError):
        storage.relocate_models(other.parent, lambda *_: None)
    assert (source / 'weights').read_bytes() == b'keep'


def test_cancel_before_switch_keeps_original_models(tmp_path, monkeypatch):
    from may_cinema.core.media import Cancelled

    source = tmp_path / 'old/models'
    source.mkdir(parents=True)
    (source / 'weights').write_bytes(b'keep')
    monkeypatch.setattr(storage, 'model_dir', lambda: source)

    def cancel(*_):
        raise Cancelled()

    with pytest.raises(Cancelled):
        storage.relocate_models(tmp_path / 'other', cancel)
    assert (source / 'weights').read_bytes() == b'keep'
