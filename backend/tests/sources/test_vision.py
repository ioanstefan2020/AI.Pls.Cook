"""R-042 Field photos classified by a vision model into attribute observations."""

from gridtrust.sources.models import Observation
from gridtrust.sources.vision.classifier import FieldPhotoClassifier


def test_r042_field_photo_classification_replay_mode(tmp_path):
    classifier = FieldPhotoClassifier(cache_dir=tmp_path / "cache", mode="replay")

    # Create dummy photo file
    photo_file = tmp_path / "stalp_teren_01.jpg"
    photo_file.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIFdummy_photo_data")

    obs = classifier.classify_photo(photo_file, target_asset_id="N-P-0205")

    assert isinstance(obs, Observation)
    assert obs.source_id == "field_photo"
    assert obs.target_asset_id == "N-P-0205"
    assert obs.claim == "attribute"
    assert obs.value["material"] == "concrete"
    assert obs.value["subtype"] == "SE-4"
    assert obs.extractor_confidence >= 0.90
    assert "stalp_teren_01.jpg" in obs.raw_ref.photo
    assert "Clasificare vizuală foto" in obs.raw_ref.snippet
