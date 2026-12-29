from __future__ import annotations

from pathlib import Path

import pytest

from trpii.eval.speed import make_texts, percentile
from trpii.model.infer import DEFAULT_LABELS, TAGS, OnnxDetector, load_model


def test_make_texts() -> None:
    texts = make_texts(["çok kısa", "bir metin"], 100, 3)
    assert len(texts) == 3
    assert all(98 <= len(t.encode()) <= 100 for t in texts)


def test_percentile() -> None:
    assert percentile([3, 1, 2], 0.5) == 2
    assert percentile(list(map(float, range(1, 101))), 0.95) == 95


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A tiny ONNX model that tags every token whose id is 5 as B-KISI."""
    onnx = pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    tokenizers = pytest.importorskip("tokenizers")
    from onnx import TensorProto, helper, numpy_helper

    np = pytest.importorskip("numpy")
    vocabulary = {"[PAD]": 0, "[UNK]": 1, "[CLS]": 2, "[SEP]": 3, "ben": 4, "Ayşe": 5}
    tok = tokenizers.Tokenizer(tokenizers.models.WordPiece(vocabulary, unk_token="[UNK]"))
    tok.pre_tokenizer = tokenizers.pre_tokenizers.BertPreTokenizer()
    tok.post_processor = tokenizers.processors.BertProcessing(("[SEP]", 3), ("[CLS]", 2))
    tok.save(str(tmp_path / "tokenizer.json"))

    table = np.zeros((len(vocabulary), len(TAGS)), dtype=np.float32)
    table[:, TAGS.index("O")] = 5
    table[5, TAGS.index("B-KISI")] = 9
    ids = helper.make_tensor_value_info("input_ids", TensorProto.INT64, ["w", "t"])
    logits = helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["w", "t", len(TAGS)])
    graph = helper.make_graph(
        [helper.make_node("Gather", ["table", "input_ids"], ["logits"])],
        "tiny",
        [ids],
        [logits],
        [numpy_helper.from_array(table, "table")],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8)
    onnx.save(model, str(tmp_path / "model.onnx"))
    return tmp_path


def test_onnx_detector(folder: Path) -> None:
    detector = load_model(str(folder))
    assert isinstance(detector, OnnxDetector)
    text = "ben Ayşe " * 300  # several windows
    spans = detector.detect(text)
    assert [text[s.start : s.end] for s in spans] == ["Ayşe"] * 300
    assert spans[0].label in DEFAULT_LABELS
    assert 0.9 < spans[0].score < 1
    assert detector.detect("") == []


def test_folder_without_model(tmp_path: Path) -> None:
    pytest.importorskip("onnxruntime")
    pytest.importorskip("tokenizers")
    with pytest.raises(FileNotFoundError):
        OnnxDetector(str(tmp_path))
